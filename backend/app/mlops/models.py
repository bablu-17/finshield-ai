"""Model training, stress-testing, evaluation, and explainability."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.mlops.data_pipeline import (
    FEATURE_COLUMNS,
    generate_household_risk_dataset,
    generate_scam_training_dataset,
)


@dataclass
class TrainedRiskBundle:
    version: str
    algorithm: str
    model: Any
    roc_auc: float
    f1_score: float
    brier_score: float
    stress_test_pass_rate: float
    feature_means: dict[str, float]


def evaluate_stress_scenarios(model: Any) -> float:
    """Test candidate model against deterministic high-stakes financial stress cases."""
    # Case 1: High EMI (55%) + low buffer (3 days) MUST predict distress (>= 0.55)
    # Case 2: Negative monthly surplus + shock MUST predict distress (>= 0.55)
    # Case 3: Healthy salary, 15% EMI, 45 days buffer MUST predict safe (< 0.45)
    # Case 4: Student with small income, zero EMI, 30 days buffer MUST predict safe (< 0.45)
    stress_df = generate_household_risk_dataset(n_samples=200, seed=999, drift_shift=True)
    X_stress = stress_df[FEATURE_COLUMNS]
    y_stress = stress_df["distress_label"].to_numpy()
    probs = model.predict_proba(X_stress)[:, 1]
    acc_under_shock = float(np.mean((probs >= 0.5) == y_stress))

    # Critical invariant scenarios
    critical_high = np.array(
        [
            [40000, 18000, 22000, 8000, 4000, 5000, 0, 14, 0.55, 1.20, 2.5, -0.20],
            [25000, 14000, 11000, 6000, 2000, 10000, 1, 20, 0.44, 1.24, 1.0, -0.24],
        ]
    )
    critical_low = np.array(
        [
            [60000, 20000, 6000, 8000, 90000, 0, 0, 10, 0.10, 0.57, 79.0, 0.43],
            [18000, 6000, 0, 3000, 25000, 0, 2, 12, 0.00, 0.50, 83.0, 0.50],
        ]
    )
    import pandas as pd

    high_ok = np.all(model.predict_proba(pd.DataFrame(critical_high, columns=FEATURE_COLUMNS))[:, 1] >= 0.55)
    low_ok = np.all(model.predict_proba(pd.DataFrame(critical_low, columns=FEATURE_COLUMNS))[:, 1] <= 0.45)

    invariant_score = 1.0 if (high_ok and low_ok) else 0.5
    return round(0.6 * acc_under_shock + 0.4 * invariant_score, 4)


def train_household_risk_model(
    algorithm: str = "HistGradientBoosting",
    version: str = "v1.0.0",
    seed: int = 42,
    include_drift_adaptation: bool = False,
) -> TrainedRiskBundle:
    """Train and evaluate a household financial distress classifier."""
    df = generate_household_risk_dataset(n_samples=2400, seed=seed, drift_shift=False)
    if include_drift_adaptation:
        df_drift = generate_household_risk_dataset(n_samples=800, seed=seed + 7, drift_shift=True)
        import pandas as pd

        df = pd.concat([df, df_drift], ignore_index=True)

    X = df[FEATURE_COLUMNS]
    y = df["distress_label"].to_numpy()
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.22, random_state=seed, stratify=y)

    if algorithm == "RandomForest":
        base = RandomForestClassifier(n_estimators=140, max_depth=8, random_state=seed)
        model = CalibratedClassifierCV(base, method="sigmoid", cv=3)
    elif algorithm == "LogisticRegression":
        model = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=800, C=1.2, random_state=seed)),
            ]
        )
    else:
        base = HistGradientBoostingClassifier(max_iter=140, max_depth=5, learning_rate=0.07, random_state=seed)
        model = CalibratedClassifierCV(base, method="sigmoid", cv=3)

    model.fit(X_train, y_train)
    probs = model.predict_proba(X_test)[:, 1]
    preds = (probs >= 0.5).astype(int)

    roc_auc = round(float(roc_auc_score(y_test, probs)), 4)
    f1 = round(float(f1_score(y_test, preds)), 4)
    brier = round(float(brier_score_loss(y_test, probs)), 4)
    stress_pass = evaluate_stress_scenarios(model)
    feature_means = {col: float(X_train[col].mean()) for col in FEATURE_COLUMNS}

    return TrainedRiskBundle(
        version=version,
        algorithm=algorithm,
        model=model,
        roc_auc=roc_auc,
        f1_score=f1,
        brier_score=brier,
        stress_test_pass_rate=stress_pass,
        feature_means=feature_means,
    )


def train_scam_nlp_model() -> Pipeline:
    """Train lightweight TF-IDF + LogisticRegression classifier for Indian SMS/UPI scams."""
    texts, labels = generate_scam_training_dataset()
    pipe = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=3000)),
            ("clf", LogisticRegression(max_iter=500, C=2.5, random_state=42)),
        ]
    )
    pipe.fit(texts, labels)
    return pipe
