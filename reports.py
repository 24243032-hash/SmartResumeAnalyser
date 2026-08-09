"""
reports.py
----------
Builds downloadable .txt / .html report content from already-computed
analysis dictionaries. Pure string formatting — Python standard library
only, no PDF libraries.
"""

from datetime import datetime
from html import escape


def _timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ranking_report_txt(ranked_candidates, stats):
    lines = [
        "CANDIDATE RANKING REPORT",
        f"Generated: {_timestamp()}",
        "=" * 60,
        f"Total Resumes Analyzed : {stats['total_resumes']}",
        f"Top Candidate          : {stats['top_candidate']}",
        f"Highest Score          : {stats['highest_score']}",
        f"Average Score          : {stats['average_score']}",
        f"Highly Recommended     : {stats['highly_recommended']}",
        f"Strong Candidate       : {stats['strong_candidate']}",
        f"Consider               : {stats['consider']}",
        f"Needs Improvement      : {stats['needs_improvement']}",
        "=" * 60, "",
    ]
    for c in ranked_candidates:
        lines += [
            f"Rank            : {c['rank']}",
            f"Name            : {c['name']}",
            f"Source File     : {c.get('source_file', '-')}",
            f"Final Score     : {c['final_score']} / 100",
            f"Recommendation  : {c['recommendation']}",
            f"Skill Match     : {c['skill_match_pct']}%",
            f"Experience      : {c['experience_score']}%",
            f"Education       : {c['education_score']}%",
            f"Project Match   : {c['project_score']}%",
            f"Missing Skills  : {', '.join(c['missing_skills']) or 'None'}",
            "-" * 60,
        ]
    return "\n".join(lines)


def skill_gap_report_txt(ranked_candidates):
    lines = ["SKILL GAP REPORT", f"Generated: {_timestamp()}", "=" * 60, ""]
    for c in ranked_candidates:
        lines += [
            f"Candidate: {c['name']} (Rank {c['rank']})",
            f"  Matched Skills : {', '.join(c['matched_skills']) or 'None'}",
            f"  Missing Skills : {', '.join(c['missing_skills']) or 'None'}",
            f"  Extra Skills   : {', '.join(c['extra_skills']) or 'None'}",
            f"  Skill Coverage : {c['skill_coverage_pct']}%",
            "",
        ]
    return "\n".join(lines)


def candidate_report_txt(candidate):
    c = candidate
    lines = [
        f"CANDIDATE REPORT — {c['name']}",
        f"Generated: {_timestamp()}",
        "=" * 60,
        f"Final Score        : {c['final_score']} / 100 ({c['recommendation']})",
        f"ATS Score           : {c['ats_score']} / 100 ({c['ats_label']})",
        f"Skill Match         : {c['skill_match_pct']}%",
        f"Keyword Match       : {c['keyword_match_pct']}%",
        f"Experience Match    : {c['experience_score']}% ({c['experience_years']} yrs)",
        f"Education Match     : {c['education_score']}%",
        f"Project Match       : {c['project_score']}%",
        f"Certification Score : {c['certification_score']}%",
        f"Resume Completeness : {c['resume_completeness']}%",
        f"Heat Score          : {c['heat_score']} ({c['heat_label']})",
        f"Hiring Confidence   : {c['hiring_confidence']}% ({c['hiring_confidence_label']})",
        "",
        f"Matched Skills : {', '.join(c['matched_skills']) or 'None'}",
        f"Missing Skills : {', '.join(c['missing_skills']) or 'None'}",
    ]
    return "\n".join(lines)


def individual_analysis_report_txt(r):
    lines = [
        f"RESUME ANALYSIS REPORT — {r['name']}",
        f"Generated: {_timestamp()}",
        "=" * 60,
        f"Email: {r['email'] or '-'}   Phone: {r['phone'] or '-'}",
        "",
        f"Overall Score       : {r['final_score']} / 100 ({r['recommendation']})",
        f"ATS Compatibility   : {r['ats_score']} / 100 ({r['ats_label']})",
        f"Skill Match         : {r['skill_match_pct']}%",
        f"Keyword Match       : {r['keyword_match_pct']}%",
        f"Experience Match    : {r['experience_score']}% ({r['experience_years']} yrs)",
        f"Education Match     : {r['education_score']}%",
        f"Project Relevance   : {r['project_score']}%",
        f"Resume Completeness : {r['resume_completeness']}%",
        f"Hiring Confidence   : {r['hiring_confidence']}% ({r['hiring_confidence_label']})",
        f"Interview Readiness : {r['interview_readiness']}% ({r['interview_readiness_label']})",
        "",
        "RESUME COMPLETENESS CHECKLIST",
        "-" * 60,
    ]
    for field, present in r["completeness_fields"].items():
        lines.append(f"  {'✓' if present else '✗'} {field}")

    lines += [
        "", "SKILL GAP", "-" * 60,
        f"  Matched : {', '.join(r['matched_skills']) or 'None'}",
        f"  Missing : {', '.join(r['missing_skills']) or 'None'}",
        f"  Extra   : {', '.join(r['extra_skills']) or 'None'}",
        "", "PROJECT RELEVANCE", "-" * 60,
        f"  {r['project_relevance_explanation']}",
    ]
    return "\n".join(lines)


def improvement_report_txt(r):
    lines = [
        f"RESUME IMPROVEMENT REPORT — {r['name']}",
        f"Generated: {_timestamp()}",
        "=" * 60,
        "IMPROVEMENT SUGGESTIONS", "-" * 60,
    ]
    lines += [f"  - {s}" for s in r["improvement_suggestions"]]

    roadmap = r["learning_roadmap"]
    lines += ["", "LEARNING ROADMAP", "-" * 60]
    lines += ["HIGH PRIORITY"] + [f"  - {s}" for s in roadmap["high_priority"]] if roadmap["high_priority"] else []
    lines += ["MEDIUM PRIORITY"] + [f"  - {s}" for s in roadmap["medium_priority"]] if roadmap["medium_priority"] else []
    lines += ["OPTIONAL"] + [f"  - {s}" for s in roadmap["optional"]] if roadmap["optional"] else []

    lines += ["", "INTERVIEW PREP TOPICS", "-" * 60]
    lines += [f"  - {t}" for t in r["interview_topics"]]

    return "\n".join(lines)


def wrap_as_html(title, text_content):
    """Wrap plain-text report content in a minimal styled HTML page."""
    body = escape(text_content)
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{escape(title)}</title>
<style>
body{{font-family:'Courier New',monospace;background:#111;color:#eee;padding:32px;white-space:pre-wrap;line-height:1.5;}}
h1{{color:#4fd1a5;font-family:sans-serif;}}
</style></head>
<body><h1>{escape(title)}</h1>{body}</body></html>"""
