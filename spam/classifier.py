"""Run the exported TF-IDF logistic classifier without runtime ML dependencies."""

import json
import math
import re
from collections import Counter
from functools import cache
from pathlib import Path


@cache
def weights() -> dict:
    return json.loads(Path(__file__).with_name("model.json").read_text(encoding="utf-8"))


def predicts_spam(text: str) -> bool:
    model = weights()
    counts = Counter(re.findall(r"(?u)\b\w\w+\b", text.lower()))
    features = [
        (count * model["words"][word][0], model["words"][word][1])
        for word, count in counts.items()
        if word in model["words"]
    ]
    norm = math.sqrt(sum(value**2 for value, _ in features))
    score = model["intercept"]
    if norm:
        score += sum(value * coef for value, coef in features) / norm
    return score > 0
