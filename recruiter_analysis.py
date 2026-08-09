"""
recruiter_analysis.py
----------------------
Bulk Resume Analysis (Recruiter Module): ranks many resumes against one
JD, computes dashboard stats, and supports side-by-side comparison.
Resumes are processed sequentially, one at a time, so memory use stays
proportional to a single resume rather than the whole batch.
"""

from analyzer import analyze_resume_against_jd


def analyze_bulk(jd_text, resume_items, required_years=2, progress_cb=None):
    """
    resume_items: list of (filename, resume_text) tuples, already
    extracted to plain text by the caller.
    progress_cb: optional callable(index, total, filename) for progress
    reporting (used by the server to stream "Analyzing X of N").

    Returns (ranked_candidates, dashboard_stats).
    """
    total = len(resume_items)
    candidates = []

    for i, (filename, resume_text) in enumerate(resume_items, start=1):
        if progress_cb:
            progress_cb(i, total, filename)
        result = analyze_resume_against_jd(resume_text, jd_text, required_years)
        result["source_file"] = filename
        candidates.append(result)

    ranked = sorted(candidates, key=lambda c: c["final_score"], reverse=True)
    for i, c in enumerate(ranked, start=1):
        c["rank"] = i

    stats = build_dashboard_stats(ranked)
    return ranked, stats


def build_dashboard_stats(ranked_candidates):
    if not ranked_candidates:
        return {
            "total_resumes": 0, "top_candidate": None, "highest_score": 0,
            "average_score": 0, "highly_recommended": 0, "strong_candidate": 0,
            "consider": 0, "needs_improvement": 0,
        }

    scores = [c["final_score"] for c in ranked_candidates]
    counts = {"Highly Recommended": 0, "Strong Candidate": 0, "Consider": 0, "Needs Improvement": 0}
    for c in ranked_candidates:
        counts[c["recommendation"]] = counts.get(c["recommendation"], 0) + 1

    return {
        "total_resumes": len(ranked_candidates),
        "top_candidate": ranked_candidates[0]["name"],
        "highest_score": max(scores),
        "average_score": round(sum(scores) / len(scores), 2),
        "highly_recommended": counts["Highly Recommended"],
        "strong_candidate": counts["Strong Candidate"],
        "consider": counts["Consider"],
        "needs_improvement": counts["Needs Improvement"],
    }


def compare_candidates(ranked_candidates, ranks_to_compare):
    """
    ranks_to_compare: list of integer ranks (as assigned in analyze_bulk).
    Returns a list of candidate dicts in the requested order, each
    annotated with is_best flags per metric for UI highlighting.
    """
    selected = [c for c in ranked_candidates if c["rank"] in ranks_to_compare]
    if not selected:
        return []

    metrics = ["skill_match_pct", "experience_score", "education_score",
               "project_score", "ats_score", "final_score"]
    best = {}
    for m in metrics:
        best[m] = max(c[m] for c in selected)

    for c in selected:
        c["is_best"] = {m: (c[m] == best[m]) for m in metrics}

    return selected
