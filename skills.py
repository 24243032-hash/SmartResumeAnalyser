"""
skills.py
---------
Manually curated skill database used for skill extraction and matching.
No external NLP libraries — matching is done via careful substring/phrase
search over cleaned text.
"""

SKILL_DB = [
    "python", "java", "c", "c++", "sql", "machine learning",
    "deep learning", "artificial intelligence", "html", "css",
    "javascript", "git", "linux", "aws", "docker", "power bi", "excel",
    "communication", "leadership", "problem solving", "data structures",
    "algorithms", "cloud computing", "nlp", "computer vision",
    "data analysis", "kubernetes", "react", "node js", "django", "flask",
    "azure", "gcp", "tableau", "spark", "hadoop", "kafka", "figma",
    "rest api", "microservices", "agile", "scrum", "testing",
]

# Certifications that are recognizable as standalone phrases in resumes.
CERTIFICATION_KEYWORDS = [
    "certified", "certification", "certificate", "aws certified",
    "azure certified", "google certified", "pmp", "scrum master",
    "comptia", "cisco certified", "oracle certified", "microsoft certified",
]

EDUCATION_KEYWORDS = [
    "b.tech", "btech", "bachelor", "b.e", "m.tech", "mtech", "master",
    "msc", "bsc", "phd", "diploma", "12th", "10th", "engineering",
    "computer science", "information technology", "mba", "b.sc", "m.sc",
]


def extract_skills(text, skill_list=None):
    """Search cleaned text for every skill phrase in skill_list.
    Returns a set of matched canonical skill names."""
    if skill_list is None:
        skill_list = SKILL_DB
    from preprocessing import clean_text
    cleaned = clean_text(text)
    padded = f" {cleaned} "
    found = set()
    for skill in skill_list:
        if skill == "c++":
            import re
            if re.search(r"\bc\+\+\b", text.lower()):
                found.add(skill)
            continue
        needle = f" {clean_text(skill)} "
        if needle in padded:
            found.add(skill)
    return found
