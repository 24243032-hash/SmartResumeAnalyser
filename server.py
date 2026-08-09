"""
server.py
---------
Smart Resume Analyzer — local web server built entirely on Python's
standard library (http.server / BaseHTTPRequestHandler). No Flask,
Django, or any other framework. Implements:

  - Static file serving for the web/ frontend
  - Manual multipart/form-data parsing for file uploads
  - POST /analyze-bulk        (streams progress, then a final result)
  - POST /analyze-individual  (single-shot JSON result)
  - POST /report              (returns a downloadable .txt/.html report)

Run with:  python server.py
"""

import json
import os
import re
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from config import SERVER_HOST, SERVER_PORT, MAX_FILE_SIZE_BYTES
from utils import extract_text_from_upload, sanitize_filename
from analyzer import analyze_resume_against_jd
from recruiter_analysis import analyze_bulk, compare_candidates
from resume_analysis import analyze_individual
import reports as report_builder

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/script.js": ("script.js", "application/javascript; charset=utf-8"),
}


# ---------------------------------------------------------------------------
# Manual multipart/form-data parser (standard library only)
# ---------------------------------------------------------------------------

def parse_multipart(content_type, body):
    """
    Parse a multipart/form-data request body.
    Returns (fields, files):
      fields: dict[name] -> str value
      files:  dict[name] -> list of (filename, bytes) tuples
    """
    match = re.search(r'boundary="?([^";]+)"?', content_type)
    if not match:
        raise ValueError("No multipart boundary found in Content-Type header.")
    boundary = match.group(1).encode()
    delimiter = b"--" + boundary

    fields, files = {}, {}
    parts = body.split(delimiter)

    for raw_part in parts[1:-1]:
        part = raw_part
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        if not part:
            continue

        header_block, sep, content = part.partition(b"\r\n\r\n")
        if not sep:
            continue
        header_text = header_block.decode("utf-8", errors="ignore")

        name, filename = None, None
        for header_line in header_text.split("\r\n"):
            lower = header_line.lower()
            if lower.startswith("content-disposition"):
                name_match = re.search(r'name="([^"]*)"', header_line)
                file_match = re.search(r'filename="([^"]*)"', header_line)
                if name_match:
                    name = name_match.group(1)
                if file_match:
                    filename = file_match.group(1)

        if name is None:
            continue

        if filename is not None:
            files.setdefault(name, [])
            if filename:  # skip empty file inputs (no file chosen)
                files[name].append((filename, content))
        else:
            fields[name] = content.decode("utf-8", errors="ignore")

    return fields, files


# ---------------------------------------------------------------------------
# Request handler
# ---------------------------------------------------------------------------

class ResumeAnalyzerHandler(BaseHTTPRequestHandler):
    server_version = "SmartResumeAnalyzer/1.0"
    protocol_version = "HTTP/1.1"

    # ---- helpers -----------------------------------------------------

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, status, message):
        self._send_json(status, {"error": message})

    def _send_file(self, filepath, content_type):
        if not os.path.isfile(filepath):
            self._send_error_json(404, "Not found")
            return
        with open(filepath, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return b""
        if length > MAX_FILE_SIZE_BYTES * 50:  # hard safety ceiling for whole request
            raise ValueError("Request too large.")
        return self.rfile.read(length)

    def _extract_jd_text(self, fields, files):
        """JD can arrive as an uploaded file (preferred) or pasted text."""
        if "jd_file" in files and files["jd_file"]:
            filename, raw = files["jd_file"][0]
            text, err = extract_text_from_upload(filename, raw)
            if err:
                return None, err
            return text, None
        pasted = fields.get("jd_text", "").strip()
        if pasted:
            return pasted, None
        return None, "Please upload a Job Description before analysis."

    def _extract_resume_items(self, files):
        """Returns (items, warnings) where items = [(filename, text), ...]."""
        items, warnings, seen_names = [], [], set()
        raw_files = files.get("resumes", [])
        for filename, raw in raw_files:
            safe_name = sanitize_filename(filename)
            if len(raw) > MAX_FILE_SIZE_BYTES:
                warnings.append(f"'{safe_name}' skipped: file exceeds the 5MB size limit.")
                continue
            if safe_name in seen_names:
                base, ext = os.path.splitext(safe_name)
                safe_name = f"{base}_dup{len(items)}{ext}"
            seen_names.add(safe_name)
            text, err = extract_text_from_upload(filename, raw)
            if err:
                warnings.append(f"'{safe_name}' skipped: {err}")
                continue
            items.append((safe_name, text))
        return items, warnings

    # ---- GET -----------------------------------------------------------

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            self._send_file(os.path.join(WEB_DIR, filename), content_type)
        else:
            self._send_error_json(404, "Not found")

    # ---- POST ------------------------------------------------------------

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/analyze-bulk":
                self._handle_analyze_bulk()
            elif path == "/analyze-individual":
                self._handle_analyze_individual()
            elif path == "/report":
                self._handle_report()
            else:
                self._send_error_json(404, "Unknown endpoint.")
        except ValueError as e:
            self._send_error_json(400, str(e))
        except Exception as e:  # never crash the server on a bad request
            self._send_error_json(500, f"Analysis failed: {e}")

    # ---- /analyze-bulk : streams NDJSON progress then a final result -----

    def _handle_analyze_bulk(self):
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            self._send_error_json(400, "Expected multipart/form-data upload.")
            return

        body = self._read_body()
        fields, files = parse_multipart(content_type, body)

        jd_text, jd_error = self._extract_jd_text(fields, files)
        if jd_error:
            self._send_error_json(400, jd_error)
            return

        resume_items, warnings = self._extract_resume_items(files)
        if not resume_items:
            self._send_error_json(400, "No resumes uploaded yet. Please upload at least one resume.")
            return

        try:
            required_years = int(fields.get("required_years", "2"))
        except ValueError:
            required_years = 2

        # ---- streamed response: newline-delimited JSON events ----
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def progress_cb(i, total, filename):
            event = json.dumps({"type": "progress", "current": i, "total": total, "filename": filename})
            try:
                self.wfile.write((event + "\n").encode("utf-8"))
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass

        ranked, stats = analyze_bulk(jd_text, resume_items, required_years, progress_cb)

        final_event = json.dumps({"type": "result", "candidates": ranked, "stats": stats, "warnings": warnings})
        try:
            self.wfile.write((final_event + "\n").encode("utf-8"))
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    # ---- /analyze-individual : normal single JSON response ---------------

    def _handle_analyze_individual(self):
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            self._send_error_json(400, "Expected multipart/form-data upload.")
            return

        body = self._read_body()
        fields, files = parse_multipart(content_type, body)

        jd_text, jd_error = self._extract_jd_text(fields, files)
        if jd_error:
            self._send_error_json(400, jd_error)
            return

        resume_files = files.get("resume", [])
        if not resume_files:
            self._send_error_json(400, "No resume uploaded yet. Please upload your resume.")
            return

        filename, raw = resume_files[0]
        if len(raw) > MAX_FILE_SIZE_BYTES:
            self._send_error_json(400, f"'{filename}' exceeds the 5MB size limit.")
            return

        resume_text, err = extract_text_from_upload(filename, raw)
        if err:
            self._send_error_json(400, err)
            return

        try:
            required_years = int(fields.get("required_years", "2"))
        except ValueError:
            required_years = 2

        result = analyze_individual(resume_text, jd_text, required_years)
        self._send_json(200, {"result": result})

    # ---- /report : returns a downloadable report file --------------------

    def _handle_report(self):
        content_type = self.headers.get("Content-Type", "")
        if "application/json" not in content_type:
            self._send_error_json(400, "Expected application/json body.")
            return

        body = self._read_body()
        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_error_json(400, "Invalid JSON body.")
            return

        report_type = payload.get("report_type")
        fmt = payload.get("format", "txt")
        data = payload.get("data", {})

        try:
            if report_type == "ranking":
                content = report_builder.ranking_report_txt(data["candidates"], data["stats"])
                filename = "candidate_ranking_report"
            elif report_type == "skill_gap":
                content = report_builder.skill_gap_report_txt(data["candidates"])
                filename = "skill_gap_report"
            elif report_type == "candidate":
                content = report_builder.candidate_report_txt(data["candidate"])
                filename = f"candidate_report_{data['candidate'].get('name', 'candidate')}"
            elif report_type == "individual":
                content = report_builder.individual_analysis_report_txt(data["result"])
                filename = f"resume_analysis_{data['result'].get('name', 'candidate')}"
            elif report_type == "improvement":
                content = report_builder.improvement_report_txt(data["result"])
                filename = f"improvement_report_{data['result'].get('name', 'candidate')}"
            else:
                self._send_error_json(400, "Unknown report_type.")
                return
        except KeyError as e:
            self._send_error_json(400, f"Missing report data field: {e}")
            return

        safe_filename = sanitize_filename(filename.replace(" ", "_"))

        if fmt == "html":
            content = report_builder.wrap_as_html(safe_filename, content)
            content_type_out = "text/html; charset=utf-8"
            ext = "html"
        else:
            content_type_out = "text/plain; charset=utf-8"
            ext = "txt"

        body_out = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", content_type_out)
        self.send_header("Content-Disposition", f'attachment; filename="{safe_filename}.{ext}"')
        self.send_header("Content-Length", str(len(body_out)))
        self.end_headers()
        self.wfile.write(body_out)

    # ---- quiet default logging ----
    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def run_server(host=SERVER_HOST, port=SERVER_PORT, open_browser=True):
    server = ThreadingHTTPServer((host, port), ResumeAnalyzerHandler)
    url = f"http://{host}:{port}"
    print("=" * 50)
    print("      SMART RESUME ANALYZER")
    print("=" * 50)
    print(f"Running at: {url}")
    print("100% Offline | No External APIs | Privacy Focused")
    print("Press Ctrl+C to stop the server.")
    print("=" * 50)

    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Smart Resume Analyzer...")
        server.shutdown()


if __name__ == "__main__":
    run_server()
