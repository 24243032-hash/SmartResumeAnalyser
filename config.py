"""
config.py
---------
Single source of truth for all configurable weights and thresholds used
across Smart Resume Analyzer. Change values here to tune scoring behavior
without touching any analysis logic.
"""

# ---------------------------------------------------------------------------
# Final weighted score components (must sum to 1.0)
# ---------------------------------------------------------------------------
SCORE_WEIGHTS = {
    "skill": 0.40,
    "keyword": 0.20,
    "experience": 0.15,
    "education": 0.10,
    "project": 0.10,
    "certification": 0.05,
}

# ---------------------------------------------------------------------------
# Recommendation thresholds (final score out of 100)
# ---------------------------------------------------------------------------
RECOMMENDATION_THRESHOLDS = [
    (90, "Highly Recommended"),
    (75, "Strong Candidate"),
    (60, "Consider"),
    (0,  "Needs Improvement"),
]

# ---------------------------------------------------------------------------
# Resume Heat Score labels
# ---------------------------------------------------------------------------
HEAT_THRESHOLDS = [
    (90, "🔥 Excellent"),
    (75, "🟢 Strong"),
    (60, "🟡 Average"),
    (0,  "🔴 Needs Improvement"),
]

# ---------------------------------------------------------------------------
# Hiring Confidence labels
# ---------------------------------------------------------------------------
HIRING_CONFIDENCE_THRESHOLDS = [
    (80, "High Confidence"),
    (55, "Medium Confidence"),
    (0,  "Low Confidence"),
]

# ---------------------------------------------------------------------------
# ATS Compatibility labels
# ---------------------------------------------------------------------------
ATS_THRESHOLDS = [
    (80, "Excellent"),
    (55, "Good"),
    (0,  "Needs Improvement"),
]

# ---------------------------------------------------------------------------
# Interview Readiness labels
# ---------------------------------------------------------------------------
INTERVIEW_READINESS_THRESHOLDS = [
    (80, "Ready"),
    (55, "Almost Ready"),
    (0,  "Needs Preparation"),
]

# ---------------------------------------------------------------------------
# Resume completeness: sections checked and their display order
# ---------------------------------------------------------------------------
RESUME_SECTIONS = [
    "Name", "Email", "Phone", "Career Objective / Summary", "Education",
    "Skills", "Projects", "Experience", "Internship", "Certifications",
    "Achievements",
]

# ---------------------------------------------------------------------------
# Server / upload settings
# ---------------------------------------------------------------------------
SERVER_HOST = "localhost"
SERVER_PORT = 8000

# Files larger than this are rejected with a friendly error (bytes).
# This is a safety guard against pathological uploads, NOT an artificial
# "max resume count" limit — any number of resumes is still accepted.
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB per file

SUPPORTED_TEXT_EXTENSIONS = {".txt", ".md", ".html", ".htm"}

# Parsed with hand-written, standard-library-only extractors (zipfile +
# xml.etree.ElementTree for .docx; a manual zlib-based content-stream
# reader for .pdf). See utils.py for the implementations.
SUPPORTED_DOCUMENT_EXTENSIONS = {".pdf", ".docx"}

# Formats with no reliable standard-library extraction path (legacy binary
# .doc is OLE-based; .rtf control-word parsing is out of scope). These are
# rejected with a clear message rather than silently producing bad output.
UNSUPPORTED_BINARY_EXTENSIONS = {".doc", ".rtf"}


def get_label(score, thresholds):
    """Given a numeric score and a list of (min_score, label) tuples
    sorted descending by min_score, return the matching label."""
    for min_score, label in thresholds:
        if score >= min_score:
            return label
    return thresholds[-1][1]
