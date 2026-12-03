"""Train from a local UCI SMS Spam Collection ZIP and export portable weights."""

import argparse
import json
import zipfile
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import train_test_split


def train(archive: Path) -> None:
    with zipfile.ZipFile(archive) as source:
        samples = source.read("SMSSpamCollection").decode().splitlines()
    examples = {}
    for line in samples:
        label, text = line.split("\t", 1)
        examples[text.strip().lower()] = int(label == "spam")
    x, test, y, truth = train_test_split(
        list(examples),
        list(examples.values()),
        test_size=0.2,
        stratify=list(examples.values()),
        random_state=42,
    )
    vector = TfidfVectorizer(max_features=1500)
    model = LogisticRegression(class_weight="balanced", random_state=42).fit(
        vector.fit_transform(x), y
    )
    predicted = model.predict(vector.transform(test))
    precision, recall, f1, _ = precision_recall_fscore_support(truth, predicted, average="binary")
    words = {
        word: [round(float(vector.idf_[i]), 8), round(float(model.coef_[0, i]), 8)]
        for word, i in vector.vocabulary_.items()
    }
    root = Path(__file__).parent
    (root / "model.json").write_text(
        json.dumps({"intercept": float(model.intercept_[0]), "words": words}, sort_keys=True),
        encoding="utf-8",
    )
    (root / "EVALUATION.md").write_text(
        f"# SMS spam classifier\n\nSource: [UCI SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection), Almeida and Hidalgo. Lowercased duplicate messages removed before a stratified 80/20 split (seed 42).\n\nTraining examples: {len(x)}. Held-out examples: {len(test)}. Spam precision {precision:.3f}, recall {recall:.3f}, F1 {f1:.3f}. Confusion matrix (rows actual, columns predicted, ham then spam): {confusion_matrix(truth, predicted).tolist()}. These metrics describe English SMS, not deployment chat traffic.\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    train(parser.parse_args().archive)
