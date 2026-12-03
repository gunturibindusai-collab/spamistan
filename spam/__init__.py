"""Explainable spam scoring for channel messages."""

import os
import re

from .classifier import predicts_spam


def reasons(content: str, recent: list[str]) -> list[str]:
    words = content.split()
    letters = [c for c in content if c.isalpha()]
    flags = []
    if content.casefold().strip() in [s.casefold().strip() for s in recent]:
        flags.append("duplicate")
    if len(recent) >= 5:
        flags.append("flood")
    if sum(word.startswith(("http://", "https://")) for word in words) >= max(2, len(words) / 2):
        flags.append("link density")
    if len(letters) >= 12 and sum(c.isupper() for c in letters) / len(letters) >= 0.85:
        flags.append("all caps")
    if re.search(r"(\b\w+\b)(?:\s+\1){3,}", content, re.I):
        flags.append("repetition")
    if os.getenv("SPAMISTAN_CLASSIFIER") == "1" and predicts_spam(content):
        flags.append("SMS classifier")
    return flags
