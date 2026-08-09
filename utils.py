"""
utils.py
--------
Generic helpers: safe filename handling, text extraction from supported
formats (.txt/.md/.html/.pdf/.docx), and contact-info regex extraction.
Standard library only (re, os, html.parser, zipfile, xml.etree, zlib, io).

PDF and DOCX are parsed with hand-written extractors — no PyPDF2,
pdfminer, or python-docx — per the project's no-third-party-library rule.
"""

import re
import os
import zlib
import zipfile
import io
import base64
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from config import (
    SUPPORTED_TEXT_EXTENSIONS, SUPPORTED_DOCUMENT_EXTENSIONS,
    UNSUPPORTED_BINARY_EXTENSIONS,
)


class _HTMLStripper(HTMLParser):
    """Minimal HTML-to-text converter using only html.parser (stdlib)."""

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts)


def strip_html(raw_html):
    stripper = _HTMLStripper()
    stripper.feed(raw_html)
    return stripper.get_text()


def sanitize_filename(filename):
    """Prevent path traversal and strip unsafe characters from a filename."""
    filename = os.path.basename(filename)  # drop any directory components
    filename = filename.replace("..", "")
    filename = re.sub(r"[^A-Za-z0-9_.\-\s]", "_", filename)
    filename = filename.strip() or "unnamed_file"
    return filename


def get_extension(filename):
    return os.path.splitext(filename)[1].lower()


# ---------------------------------------------------------------------------
# .docx extraction — a .docx is a zip archive containing word/document.xml.
# We unzip it (zipfile, stdlib) and pull text out of the WordprocessingML
# XML (xml.etree.ElementTree, stdlib). No python-docx involved.
# ---------------------------------------------------------------------------

_DOCX_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def extract_text_from_docx(raw_bytes):
    """Returns extracted text, or None if the file isn't a readable .docx."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as archive:
            xml_bytes = archive.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        return None

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return None

    paragraphs = []
    for paragraph in root.iter(f"{_DOCX_NS}p"):
        runs = [node.text or "" for node in paragraph.iter(f"{_DOCX_NS}t")]
        line = "".join(runs)
        if line.strip():
            paragraphs.append(line)

    return "\n".join(paragraphs)


# ---------------------------------------------------------------------------
# .pdf extraction — a hand-written, best-effort reader. It locates each
# `<< ...dict... >> stream ... endstream` object, decodes the stream
# according to whatever /Filter its own dictionary declares (FlateDecode
# and/or ASCII85Decode, both handled with stdlib zlib/base64), and pulls
# text out of Tj / TJ text-showing operators. This handles the vast
# majority of PDFs produced by Word, Google Docs, LibreOffice, browser
# "Print to PDF", and ReportLab — but it is not a full PDF parser:
# scanned/image-only PDFs and some exotic embedded font encodings won't
# extract cleanly. That trade-off is documented in the README rather than
# silently guessed at.
# ---------------------------------------------------------------------------

_PDF_OBJ_STREAM_RE = re.compile(rb"<<(.*?)>>\s*stream\r?\n(.*?)endstream", re.DOTALL)
_PDF_TEXT_OBJECT_RE = re.compile(rb"BT(.*?)ET", re.DOTALL)
_PDF_LINE_BREAK_OP_RE = re.compile(rb"T\*|Td|TD")
_PDF_SHOW_OP_RE = re.compile(rb"((?:\((?:[^()\\]|\\.)*\)|<[0-9A-Fa-f\s]*>|\s)+)\s*(?:Tj|TJ)")
_PDF_LITERAL_RE = re.compile(rb"\((?:[^()\\]|\\.)*\)")
_PDF_HEX_RE = re.compile(rb"<([0-9A-Fa-f\s]*)>")

_PDF_ESCAPES = {
    ord("n"): "\n", ord("r"): "\r", ord("t"): "\t",
    ord("b"): "\b", ord("f"): "\f", ord("("): "(",
    ord(")"): ")", ord("\\"): "\\",
}


def _pdf_unescape_literal(raw):
    """Decode a PDF literal-string body (already stripped of outer parens)."""
    out, i, n = [], 0, len(raw)
    while i < n:
        byte = raw[i]
        if byte == 0x5C and i + 1 < n:  # backslash
            nxt = raw[i + 1]
            if nxt in _PDF_ESCAPES:
                out.append(_PDF_ESCAPES[nxt])
                i += 2
                continue
            if 0x30 <= nxt <= 0x37:  # octal escape, up to 3 digits
                j, digits = i + 1, b""
                while j < n and len(digits) < 3 and 0x30 <= raw[j] <= 0x37:
                    digits += bytes([raw[j]])
                    j += 1
                out.append(chr(int(digits, 8) & 0xFF))
                i = j
                continue
            if nxt in (0x0A, 0x0D):  # backslash-newline = line continuation
                i += 2
                continue
        out.append(chr(byte) if byte < 256 else "")
        i += 1
    return "".join(out)


def _decode_pdf_stream(dict_text, raw_stream):
    """Decode a stream's bytes according to the /Filter(s) named in its
    own object dictionary. Handles ASCII85Decode -> FlateDecode chains
    (as produced by e.g. ReportLab) as well as plain FlateDecode
    (as produced by Word/Google Docs/LibreOffice/browser PDF export)."""
    data = raw_stream

    if b"ASCII85Decode" in dict_text:
        cleaned = data.strip()
        if cleaned.endswith(b"~>"):
            cleaned = cleaned[:-2]
        try:
            data = base64.a85decode(cleaned)
        except Exception:
            pass  # leave data as-is; FlateDecode attempt below may still fail gracefully

    if b"FlateDecode" in dict_text:
        try:
            data = zlib.decompress(data)
        except zlib.error:
            pass  # not actually compressed, or corrupt — proceed with what we have

    return data


def _extract_show_ops_text(segment):
    """Extract and join all Tj/TJ string content within a content-stream
    segment (a single space-joined fragment, no embedded line breaks)."""
    parts, found_any = [], False
    for op_match in _PDF_SHOW_OP_RE.finditer(segment):
        block = op_match.group(1)
        for literal in _PDF_LITERAL_RE.findall(block):
            parts.append(_pdf_unescape_literal(literal[1:-1]))
            found_any = True
        for hex_body in _PDF_HEX_RE.findall(block):
            cleaned = re.sub(rb"\s+", b"", hex_body)
            if len(cleaned) % 2 != 0:
                cleaned = cleaned[:-1]
            if cleaned:
                try:
                    parts.append(bytes.fromhex(cleaned.decode("ascii")).decode("latin-1", errors="ignore"))
                    found_any = True
                except ValueError:
                    pass
    return "".join(parts), found_any


def extract_text_from_pdf(raw_bytes):
    """
    Returns best-effort extracted text (may be empty string).
    Line structure is approximated by treating each BT...ET text object as
    one line, and further splitting on Td/TD/T* (line-positioning
    operators) within a text object — this keeps names/section headings
    on their own line for the completeness/heading heuristics elsewhere.
    """
    lines = []

    for obj_match in _PDF_OBJ_STREAM_RE.finditer(raw_bytes):
        dict_text, raw_stream = obj_match.group(1), obj_match.group(2)
        data = _decode_pdf_stream(dict_text, raw_stream)

        for text_obj_match in _PDF_TEXT_OBJECT_RE.finditer(data):
            block = text_obj_match.group(1)
            segments = _PDF_LINE_BREAK_OP_RE.split(block)
            for segment in segments:
                text, found_any = _extract_show_ops_text(segment)
                if found_any and text.strip():
                    lines.append(text)

    joined = "\n".join(lines)
    joined = re.sub(r"[ \t]+", " ", joined)
    joined = re.sub(r"\n{2,}", "\n", joined)
    return joined.strip()


def extract_text_from_upload(filename, raw_bytes):
    """
    Decode raw uploaded bytes into plain text for supported formats.
    Returns (text, error_message). If error_message is not None, the
    caller must not attempt to analyze the file.
    """
    ext = get_extension(filename)

    if ext == ".pdf":
        text = extract_text_from_pdf(raw_bytes)
        if not text:
            return None, (
                "Could not extract readable text from this PDF. It may be a scanned/"
                "image-based PDF (no OCR is available offline) or use an unsupported "
                "font encoding. Please upload a text-based PDF, or use .docx/.txt instead."
            )
        return text, None

    if ext == ".docx":
        text = extract_text_from_docx(raw_bytes)
        if text is None:
            return None, (
                "Could not read this .docx file — it may be corrupted, password-protected, "
                "or not a real Word document. Please try re-saving it and uploading again."
            )
        if not text.strip():
            return None, "The uploaded .docx file appears to contain no readable text."
        return text.strip(), None

    if ext in UNSUPPORTED_BINARY_EXTENSIONS:
        return None, (
            f"'{ext}' files require a parser this project doesn't include (only .txt, .md, "
            ".html, .pdf, and .docx are supported). Please re-save the resume in one of "
            "those formats and upload again."
        )

    if ext not in SUPPORTED_TEXT_EXTENSIONS:
        return None, f"Unsupported file type '{ext}'. Please upload .txt, .md, .html, .pdf, or .docx."

    try:
        text = raw_bytes.decode("utf-8", errors="ignore")
    except Exception:
        return None, "Could not decode file as text. Please upload a plain text file."

    if ext in (".html", ".htm"):
        text = strip_html(text)

    if not text.strip():
        return None, "The uploaded file appears to be empty."

    return text.strip(), None


# ---------------------------------------------------------------------------
# Contact info extraction
# ---------------------------------------------------------------------------

def extract_email(text):
    m = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    return m.group(0) if m else None


def extract_phone(text):
    m = re.search(r"(\+?\d{1,3}[-\s]?)?\d{10}", text)
    return m.group(0) if m else None


def extract_name(text):
    """Heuristic: first short line without '@' or digits is the name."""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if "@" in line or any(ch.isdigit() for ch in line):
            continue
        if len(line.split()) <= 5:
            return line.title()
    return "Unknown Candidate"


def extract_years_experience(text):
    matches = re.findall(r"(\d+)\+?\s*(?:years|year|yrs|yr)", text.lower())
    years = [int(m) for m in matches]
    return max(years) if years else 0


def section_present(text, keywords):
    lowered = text.lower()
    return any(kw in lowered for kw in keywords)
