"""
analyzer.py
-----------
Core shared analysis: given raw resume text and raw JD text, compute every
metric needed by both Bulk (recruiter) and Individual (candidate) modes.
This keeps the two workflow modules thin and avoids duplicating logic.
"""

from preprocessing import preprocess
from skills import extract_skills, SKILL_DB
from matcher import (
    skill_gap, keyword_overlap_score, match_education, match_certifications,
    count_certifications, count_projects, project_relevance_keywords,
    has_internship, has_achievements, has_objective,
)
from scoring import (
    experience_score, education_score, project_score, certification_score,
    final_weighted_score, recommendation_label, ats_compatibility_score,
    ats_label, resume_completeness, resume_heat_score, heat_label,
    hiring_confidence_score, hiring_confidence_label,
    interview_readiness_score, interview_readiness_label,
)
from utils import extract_email, extract_phone, extract_name, extract_years_experience
from config import RESUME_SECTIONS

HEADING_KEYWORDS = ["objective", "summary", "education", "skills", "experience",
                     "projects", "certifications", "achievements"]


def analyze_resume_against_jd(resume_text, jd_text, required_years=2):
    """
    Full single-resume analysis. Returns one flat dict containing every
    metric used across bulk ranking, individual reports, and dashboards.
    """
    jd_processed = preprocess(jd_text)
    resume_processed = preprocess(resume_text)

    jd_skills = extract_skills(jd_text, SKILL_DB)
    if not jd_skills:
        jd_skills = set(SKILL_DB)  # fall back to full DB if JD has no recognizable skills
    resume_skills = extract_skills(resume_text, SKILL_DB)

    matched, missing, extra = skill_gap(jd_skills, resume_skills)
    skill_pct = round((len(matched) / len(jd_skills)) * 100, 2) if jd_skills else 0.0
    skill_coverage_pct = skill_pct  # alias used in Skill Gap Analysis section

    keyword_pct = keyword_overlap_score(resume_processed["tokens"], jd_processed["tokens"])

    years = extract_years_experience(resume_text)
    exp_score = experience_score(years, required_years)

    edu_flag = match_education(resume_text)
    edu_score = education_score(edu_flag)

    proj_count = count_projects(resume_text)
    proj_score = project_score(proj_count)
    project_matched_keywords = sorted(project_relevance_keywords(resume_text, jd_skills))

    cert_count = count_certifications(resume_text)
    cert_score = certification_score(cert_count)

    final_score = final_weighted_score(skill_pct, keyword_pct, exp_score, edu_score, proj_score, cert_score)
    recommendation = recommendation_label(final_score)

    # ---- contact & identity ----
    name = extract_name(resume_text)
    email = extract_email(resume_text)
    phone = extract_phone(resume_text)

    # ---- completeness ----
    fields = {
        "Name": name != "Unknown Candidate",
        "Email": bool(email),
        "Phone": bool(phone),
        "Career Objective / Summary": has_objective(resume_text),
        "Education": edu_flag,
        "Skills": len(resume_skills) > 0,
        "Projects": proj_count > 0,
        "Experience": years > 0,
        "Internship": has_internship(resume_text),
        "Certifications": cert_count > 0,
        "Achievements": has_achievements(resume_text),
    }
    fields = {k: fields[k] for k in RESUME_SECTIONS if k in fields}
    completeness = resume_completeness(sum(fields.values()), len(fields))

    # ---- ATS ----
    has_headings = any(k in resume_text.lower() for k in HEADING_KEYWORDS)
    has_required_sections = fields["Education"] and fields["Skills"] and fields["Experience"]
    formatting_ok = len(resume_text.splitlines()) > 5
    has_contact = bool(email) and bool(phone)
    ats_score = ats_compatibility_score(has_headings, keyword_pct, has_required_sections,
                                         formatting_ok, skill_pct, has_contact)

    # ---- heat / confidence / readiness ----
    heat = resume_heat_score(skill_pct, keyword_pct, exp_score, proj_score, completeness, ats_score)
    confidence = hiring_confidence_score(skill_pct, exp_score, proj_score, edu_score, keyword_pct, completeness)
    readiness = interview_readiness_score(skill_pct, proj_score, exp_score, edu_score, completeness, cert_score)

    return {
        "name": name, "email": email, "phone": phone,
        "final_score": final_score, "recommendation": recommendation,
        "skill_match_pct": skill_pct, "keyword_match_pct": keyword_pct,
        "experience_score": exp_score, "experience_years": years,
        "education_score": edu_score, "education_present": edu_flag,
        "project_score": proj_score, "project_count": proj_count,
        "project_matched_keywords": project_matched_keywords,
        "certification_score": cert_score, "certification_count": cert_count,
        "matched_skills": matched, "missing_skills": missing, "extra_skills": extra,
        "skill_coverage_pct": skill_coverage_pct,
        "resume_completeness": completeness, "completeness_fields": fields,
        "ats_score": ats_score, "ats_label": ats_label(ats_score),
        "heat_score": heat, "heat_label": heat_label(heat),
        "hiring_confidence": confidence, "hiring_confidence_label": hiring_confidence_label(confidence),
        "interview_readiness": readiness, "interview_readiness_label": interview_readiness_label(readiness),
        "jd_skills": sorted(jd_skills),
    }
