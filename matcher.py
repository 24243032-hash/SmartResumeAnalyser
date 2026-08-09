"""
matcher.py
----------
Comparison logic between a resume and a job description: skills,
keywords, education, experience, projects, and certifications.
"""

import re
from utils import section_present
from skills import extract_skills, SKILL_DB, EDUCATION_KEYWORDS, CERTIFICATION_KEYWORDS

PROJECT_KEYWORDS = ["project", "projects"]
INTERNSHIP_KEYWORDS = ["internship", "intern"]
ACHIEVEMENT_KEYWORDS = ["achievement", "achievements", "award", "awards"]
OBJECTIVE_KEYWORDS = ["objective", "summary", "career objective", "profile summary"]


def match_skills(resume_text, jd_skill_list):
    """Extract resume skills using only the JD's own skill vocabulary
    (plus the full DB) so 'extra skills' beyond the JD can be detected."""
    resume_skills_all = extract_skills(resume_text, SKILL_DB)
    return resume_skills_all


def skill_gap(jd_skills, resume_skills):
    """Returns (matched, missing, extra) as sorted lists."""
    matched = sorted(jd_skills & resume_skills)
    missing = sorted(jd_skills - resume_skills)
    extra = sorted(resume_skills - jd_skills)
    return matched, missing, extra


def keyword_overlap_score(resume_tokens, jd_tokens):
    if not jd_tokens:
        return 0.0
    jd_unique, resume_unique = set(jd_tokens), set(resume_tokens)
    overlap = jd_unique & resume_unique
    return round((len(overlap) / len(jd_unique)) * 100, 2)


def match_education(resume_text):
    return section_present(resume_text, EDUCATION_KEYWORDS)


def match_certifications(resume_text):
    return section_present(resume_text, CERTIFICATION_KEYWORDS)


def count_certifications(resume_text):
    lines = resume_text.lower().split("\n")
    count, in_section = 0, False
    for line in lines:
        if any(k in line for k in ["certification", "certifications"]) and len(line.strip()) < 40:
            in_section = True
            continue
        if in_section:
            if line.strip() == "":
                continue
            if re.match(r"^[-*•]|^\d+[\.\)]", line.strip()):
                count += 1
            elif any(k in line for k in ["experience", "education", "skills", "project"]):
                in_section = False
    if count == 0 and match_certifications(resume_text):
        count = 1
    return count


def count_projects(resume_text):
    lines = resume_text.lower().split("\n")
    count, in_section = 0, False
    for line in lines:
        if any(k in line for k in PROJECT_KEYWORDS) and len(line.strip()) < 40:
            in_section = True
            continue
        if in_section:
            if line.strip() == "":
                continue
            if re.match(r"^[-*•]|^\d+[\.\)]", line.strip()):
                count += 1
            elif any(k in line for k in ["experience", "education", "skills", "certification"]):
                in_section = False
    return max(count, 1 if section_present(resume_text, PROJECT_KEYWORDS) else 0)


def extract_project_text(resume_text):
    """Pull out the raw text block under a 'Projects' heading, if any."""
    lines = resume_text.split("\n")
    block, in_section = [], False
    for line in lines:
        lowered = line.strip().lower()
        if any(k in lowered for k in PROJECT_KEYWORDS) and len(lowered) < 40:
            in_section = True
            continue
        if in_section:
            if any(k in lowered for k in ["experience", "education", "skills", "certification"]) and len(lowered) < 40:
                break
            block.append(line)
    return "\n".join(block)


def project_relevance_keywords(resume_text, jd_skills):
    """Which JD skills actually appear inside the resume's project text."""
    project_text = extract_project_text(resume_text)
    if not project_text.strip():
        return set()
    found = extract_skills(project_text, sorted(jd_skills)) if jd_skills else set()
    return found


def has_internship(resume_text):
    return section_present(resume_text, INTERNSHIP_KEYWORDS)


def has_achievements(resume_text):
    return section_present(resume_text, ACHIEVEMENT_KEYWORDS)


def has_objective(resume_text):
    return section_present(resume_text, OBJECTIVE_KEYWORDS)
