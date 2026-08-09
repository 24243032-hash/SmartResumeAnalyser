"""
resume_analysis.py
--------------------
Individual Resume Analysis (Candidate Module): deep single-resume report
with personalized suggestions, a priority learning roadmap, project
relevance explanation, and interview readiness topics — all derived
strictly from the actual uploaded resume and JD (nothing generic/canned
unless it is genuinely templated around the candidate's real gaps).
"""

from analyzer import analyze_resume_against_jd

# Specific, actionable suggestion text for common skills. Any missing
# skill not covered here still gets a templated-but-specific suggestion
# naming that exact skill (never a one-size-fits-all message).
SKILL_SUGGESTIONS = {
    "python": "Consider adding Python projects or Python-based work experience.",
    "sql": "Add SQL-based projects or database experience to your resume.",
    "machine learning": "Include a machine learning project with a clear problem, model, and result.",
    "deep learning": "Add a deep learning project (e.g. an image or text model) with measurable outcomes.",
    "aws": "Highlight any AWS usage — deployments, storage, or compute — even from personal projects.",
    "docker": "Mention any containerization work, or containerize an existing project with Docker.",
    "git": "Show Git usage explicitly — link a repository or describe your branching/commit workflow.",
    "cloud computing": "Add exposure to a cloud platform (AWS, Azure, or GCP), even a free-tier project.",
    "data analysis": "Include a data analysis project showing how you cleaned, analyzed, and presented data.",
    "power bi": "Add a Power BI (or similar dashboarding) project to demonstrate data visualization skills.",
    "excel": "Mention Excel-based reporting or analysis work you've done.",
    "nlp": "Add an NLP project such as text classification or sentiment analysis.",
    "computer vision": "Add a computer vision project such as image classification or object detection.",
    "data structures": "Reinforce your resume with evidence of strong data structures fundamentals (coursework, problems solved).",
    "algorithms": "Reinforce your resume with algorithm-focused coursework or competitive programming results.",
    "communication": "Highlight communication skills through team projects, presentations, or leadership roles.",
    "leadership": "Mention any team lead, mentoring, or project ownership experience.",
    "problem solving": "Describe a specific problem you solved and the approach you took.",
}

# Certification-only prompt (kept separate since the requirement gives a
# dedicated example for it).
CERTIFICATION_SUGGESTION = "Consider adding relevant certifications related to the job description's required skills."
PROJECT_SUGGESTION = "Add 2-3 relevant projects that directly demonstrate the job description's key skills."


def analyze_individual(resume_text, jd_text, required_years=2):
    """Runs the full individual candidate workflow. Returns a report dict."""
    result = analyze_resume_against_jd(resume_text, jd_text, required_years)

    result["improvement_suggestions"] = build_suggestions(result)
    result["learning_roadmap"] = build_learning_roadmap(result, jd_text)
    result["project_relevance_explanation"] = build_project_relevance_explanation(result)
    result["interview_topics"] = build_interview_topics(result)

    return result


def build_suggestions(result):
    """Personalized suggestions strictly from this candidate's actual gaps."""
    suggestions = []

    for skill in result["missing_skills"]:
        suggestions.append(SKILL_SUGGESTIONS.get(skill, f"Consider gaining experience with {skill} through a project or coursework."))

    if result["project_count"] < 2:
        suggestions.append(PROJECT_SUGGESTION)

    if result["certification_count"] == 0:
        suggestions.append(CERTIFICATION_SUGGESTION)

    fields = result["completeness_fields"]
    for field, present in fields.items():
        if not present:
            suggestions.append(f"Add a clear '{field}' section — it's currently missing from your resume.")

    if result["experience_years"] == 0:
        suggestions.append("Add any internship, freelance, or part-time work to show practical experience.")

    if not suggestions:
        suggestions.append("Your resume strongly matches this job description — no major gaps detected.")

    return suggestions


def build_learning_roadmap(result, jd_text):
    """
    Rule-based priority roadmap: a missing skill's priority is driven by
    how often it appears in the JD (a proxy for how important the
    employer considers it).
    """
    missing = result["missing_skills"]
    if not missing:
        return {"high_priority": [], "medium_priority": [], "optional": []}

    jd_lower = jd_text.lower()
    counts = {skill: jd_lower.count(skill) for skill in missing}
    ranked = sorted(missing, key=lambda s: counts[s], reverse=True)

    n = len(ranked)
    high_cut = max(1, round(n / 3))
    med_cut = max(high_cut, round(2 * n / 3))

    return {
        "high_priority": ranked[:high_cut],
        "medium_priority": ranked[high_cut:med_cut],
        "optional": ranked[med_cut:],
    }


def build_project_relevance_explanation(result):
    keywords = result["project_matched_keywords"]
    if not keywords:
        return ("Your project section does not clearly demonstrate the job description's key skills. "
                "Consider rewriting project descriptions to explicitly mention relevant tools and techniques.")
    joined = ", ".join(keywords)
    return f"Your project experience matches the JD because it demonstrates: {joined}."


def build_interview_topics(result):
    """5-10 interview prep topics based on missing (and a few matched) JD skills."""
    topics = []
    for skill in result["missing_skills"][:6]:
        topics.append(f"Be ready to discuss how you'd approach {skill}, even without direct hands-on experience.")
    for skill in result["matched_skills"][:4]:
        topics.append(f"Prepare a concrete example demonstrating your {skill} experience.")
    return topics[:10] if topics else ["Review the job description closely and prepare examples for each required skill."]
