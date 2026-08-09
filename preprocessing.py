"""
preprocessing.py
-----------------
Manual text preprocessing: cleaning, tokenization, stop-word removal,
and word frequency counting. Pure Python standard library (re, string).
"""

import re
import string

STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an",
    "and", "any", "are", "as", "at", "be", "because", "been", "before",
    "being", "below", "between", "both", "but", "by", "can", "did", "do",
    "does", "doing", "down", "during", "each", "few", "for", "from",
    "further", "had", "has", "have", "having", "he", "her", "here", "hers",
    "herself", "him", "himself", "his", "how", "i", "if", "in", "into",
    "is", "it", "its", "itself", "just", "me", "more", "most", "my",
    "myself", "no", "nor", "not", "now", "of", "off", "on", "once", "only",
    "or", "other", "our", "ours", "ourselves", "out", "over", "own",
    "same", "she", "should", "so", "some", "such", "than", "that", "the",
    "their", "theirs", "them", "themselves", "then", "there", "these",
    "they", "this", "those", "through", "to", "too", "under", "until",
    "up", "very", "was", "we", "were", "what", "when", "where", "which",
    "while", "who", "whom", "why", "will", "with", "you", "your", "yours",
    "yourself", "yourselves", "etc",
}


def clean_text(text, remove_numbers=False):
    """Lowercase, strip punctuation/symbols, optionally strip digits."""
    text = text.lower()
    translator = str.maketrans(string.punctuation, " " * len(string.punctuation))
    text = text.translate(translator)
    if remove_numbers:
        text = re.sub(r"\d+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def tokenize(text):
    return text.split() if text else []


def remove_stopwords(tokens):
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def word_frequency(tokens):
    freq = {}
    for w in tokens:
        freq[w] = freq.get(w, 0) + 1
    return freq


def preprocess(raw_text, remove_numbers=False):
    """Full pipeline: clean -> tokenize -> remove stopwords -> frequency."""
    cleaned = clean_text(raw_text, remove_numbers=remove_numbers)
    tokens = tokenize(cleaned)
    filtered = remove_stopwords(tokens)
    freq = word_frequency(filtered)
    return {"cleaned_text": cleaned, "tokens": filtered, "frequency": freq}
