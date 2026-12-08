"""Train and evaluate the deterministic text classifier."""
import random
from pathlib import Path

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer

from smartcity.domain import CATEGORIES, CONFIDENCE_THRESHOLD

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "appeals.csv"
SEED = 2026
TEST_FAMILIES_PER_CATEGORY = 3


def split_data(frame):
    rng = random.Random(SEED)
    test_groups = set()
    for _, subset in frame.groupby("category", sort=True):
        groups = sorted(subset["template_group"].unique())
        test_groups.update(rng.sample(groups, TEST_FAMILIES_PER_CATEGORY))
    is_test = frame["template_group"].isin(test_groups)
    train, test = frame.loc[~is_test], frame.loc[is_test]
    assert set(train["template_group"]).isdisjoint(test["template_group"])
    assert set(train["text"]).isdisjoint(test["text"])
    return train, test


def fit_model(path=DATA_PATH):
    frame = pd.read_csv(path)
    train, test = split_data(frame)
    classifier = make_pipeline(
        TfidfVectorizer(analyzer="char", ngram_range=(2, 5), sublinear_tf=True),
        LogisticRegression(max_iter=1200, C=8.0, random_state=SEED),
    )
    classifier.fit(train["text"], train["category"])
    return classifier, train, test


def classify(classifier, text):
    probabilities = classifier.predict_proba([text])[0]
    winner = int(probabilities.argmax())
    return classifier.classes_[winner], float(probabilities[winner])


def evaluate(classifier, train, test):
    labels = list(CATEGORIES)
    expected = test["category"]
    predicted = classifier.predict(test["text"])
    confidence = classifier.predict_proba(test["text"]).max(axis=1)
    accepted = confidence >= CONFIDENCE_THRESHOLD
    correct = expected.to_numpy() == predicted
    return {
        "total": len(train) + len(test),
        "train": len(train),
        "test": len(test),
        "train_groups": train["template_group"].nunique(),
        "test_groups": test["template_group"].nunique(),
        "accuracy": float(accuracy_score(expected, predicted)),
        "macro_f1": float(f1_score(expected, predicted, labels=labels, average="macro")),
        "confusion_matrix": confusion_matrix(expected, predicted, labels=labels).tolist(),
        "labels": [CATEGORIES[label][0] for label in labels],
        "review_count": int((~accepted).sum()),
        "accepted_count": int(accepted.sum()),
        "accepted_correct": int((correct & accepted).sum()),
        "review_errors": int((~correct & ~accepted).sum()),
        "language_accuracy": {
            language: float(accuracy_score(expected[test["language"] == language], predicted[test["language"] == language]))
            for language in ("kk", "ru")
        },
    }
