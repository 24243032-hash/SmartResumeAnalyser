"""
scoring.py
----------
All scoring formulas: final weighted score, ATS compatibility, resume
heat score, hiring confidence, interview readiness. Weights and label
thresholds are pulled from config.py so they're tunable in one place.
"""

from config import (
    SCORE_WEIGHTS, RECOMMENDATION_THRESHOLDS, HEAT_THRESHOLDS,
    HIRING_CONFIDENCE_THRESHOLDS, ATS_THRESHOLDS,
    INTERVIEW_READINESS_THRESHOLDS, get_label,
)


def _clamp(x, lo=0, hi=100):
    return max(lo, min(hi, x))


def experience_score(years, required_years=2):
    required_years = required_years if required_years > 0 else 1
    return round(_clamp((years / required_years) * 100), 2)


def education_score(has_education):
    return 100.0 if has_education else 30.0


def project_score(project_count, expected=3):
    expected = expected or 1
    return round(_clamp((project_count / expected) * 100), 2)


def certification_score(cert_count, expected=2):
    expected = expected or 1
    return round(_clamp((cert_count / expected) * 100), 2)


def final_weighted_score(skill_pct, keyword_pct, exp_score, edu_score,
                          proj_score, cert_score, weights=None):
    w = weights or SCORE_WEIGHTS
    score = (
        skill_pct * w["skill"] + keyword_pct * w["keyword"] +
        exp_score * w["experience"] + edu_score * w["education"] +
        proj_score * w["project"] + cert_score * w["certification"]
    )
    return round(_clamp(score), 2)


def recommendation_label(score):
    return get_label(score, RECOMMENDATION_THRESHOLDS)


def ats_compatibility_score(has_headings, keyword_pct, has_required_sections,
                             formatting_ok, skill_pct, has_contact_info):
    score = 0
    score += 15 if has_headings else 0
    score += (keyword_pct / 100) * 25
    score += 20 if has_required_sections else 0
    score += 10 if formatting_ok else 0
    score += (skill_pct / 100) * 20
    score += 10 if has_contact_info else 0
    return round(_clamp(score), 2)


def ats_label(score):
    return get_label(score, ATS_THRESHOLDS)


def resume_completeness(fields_present, total_fields):
    if total_fields == 0:
        return 0.0
    return round((fields_present / total_fields) * 100, 2)


def resume_heat_score(skill_pct, keyword_pct, exp_score, proj_score,
                       completeness, ats_score):
    heat = (skill_pct + keyword_pct + exp_score + proj_score + completeness + ats_score) / 6
    return round(heat, 2)


def heat_label(score):
    return get_label(score, HEAT_THRESHOLDS)


def hiring_confidence_score(skill_pct, exp_score, proj_score, edu_score,
                             keyword_pct, completeness):
    confidence = (
        skill_pct * 0.30 + exp_score * 0.20 + proj_score * 0.20 +
        edu_score * 0.10 + keyword_pct * 0.10 + completeness * 0.10
    )
    return round(_clamp(confidence), 2)


def hiring_confidence_label(score):
    return get_label(score, HIRING_CONFIDENCE_THRESHOLDS)


def interview_readiness_score(skill_pct, proj_score, exp_score, edu_score,
                               completeness, cert_score):
    readiness = (
        skill_pct * 0.30 + proj_score * 0.20 + exp_score * 0.20 +
        edu_score * 0.10 + completeness * 0.10 + cert_score * 0.10
    )
    return round(_clamp(readiness), 2)


def interview_readiness_label(score):
    return get_label(score, INTERVIEW_READINESS_THRESHOLDS)
