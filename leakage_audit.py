"""Standalone, deterministic leakage demonstration using the repository CSV."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent
SEED = 42


def preprocessor(frame):
    numeric = frame.select_dtypes(include="number").columns.tolist()
    categorical = [c for c in frame.columns if c not in numeric]
    return ColumnTransformer([
        ("numeric", StandardScaler(), numeric),
        ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical),
    ])


def interpolate_minority(features, labels, seed=SEED):
    """SMOTE-style 5-neighbor interpolation to balance a binary training array.

    Fractional one-hot values are intentional in this teaching experiment.
    This is a small transparent implementation, not the imbalanced-learn API.
    """
    features, labels = np.asarray(features), np.asarray(labels)
    classes, counts = np.unique(labels, return_counts=True)
    if len(classes) != 2:
        raise ValueError("Expected two classes")
    minority = classes[np.argmin(counts)]
    samples = features[labels == minority]
    needed = int(counts.max() - counts.min())
    if not needed:
        return features.copy(), labels.copy()
    if len(samples) < 2:
        raise ValueError("At least two minority records required")
    k = min(5, len(samples) - 1)
    neighbors = NearestNeighbors(n_neighbors=k + 1).fit(samples).kneighbors(samples, return_distance=False)
    # Explicitly exclude each sample itself (including if duplicate points tie).
    neighbors = np.array([row[row != i][:k] for i, row in enumerate(neighbors)])
    rng = np.random.default_rng(seed)
    rows = rng.integers(len(samples), size=needed)
    near = neighbors[rows, rng.integers(k, size=needed)]
    synthetic = samples[rows] + rng.random((needed, 1)) * (samples[near] - samples[rows])
    return np.concatenate([features, synthetic]), np.concatenate([labels, np.full(needed, minority)])


def forest(seed):
    return RandomForestClassifier(n_estimators=120, random_state=seed, n_jobs=1)


def policy_cost(prevalence, contact_rate, missed_cost, wasted_cost):
    """Expected classification cost per user under random targeting."""
    if not 0 <= prevalence <= 1 or not 0 <= contact_rate <= 1:
        raise ValueError("Prevalence and contact rate must be in [0, 1]")
    if min(missed_cost, wasted_cost) < 0:
        raise ValueError("Costs must be nonnegative")
    return missed_cost * prevalence * (1 - contact_rate) + wasted_cost * (1 - prevalence) * contact_rate


def audit(data_path=ROOT / "spotify_churn_dataset.csv"):
    df = pd.read_csv(data_path)
    X = df.drop(columns=["user_id", "is_churned"])
    y = df["is_churned"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=.2, stratify=y, random_state=SEED)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    scores = {"no_resampling": [], "in_fold": [], "before_cv": []}
    for fold, (train_idx, val_idx) in enumerate(cv.split(X_train, y_train)):
        X_fit, X_val = X_train.iloc[train_idx], X_train.iloc[val_idx]
        y_fit, y_val = y_train.iloc[train_idx], y_train.iloc[val_idx]
        prep = preprocessor(X_fit).fit(X_fit)
        train, val = prep.transform(X_fit), prep.transform(X_val)
        scores["no_resampling"].append(roc_auc_score(y_val, forest(SEED + fold).fit(train, y_fit).predict_proba(val)[:, 1]))
        balanced, balanced_y = interpolate_minority(train, y_fit, SEED + fold)
        scores["in_fold"].append(roc_auc_score(y_val, forest(SEED + fold).fit(balanced, balanced_y).predict_proba(val)[:, 1]))

    # Deliberately invalid: fit preprocessing and oversample the entire development
    # partition before creating CV folds. The independent test set stays untouched.
    whole = preprocessor(X_train).fit_transform(X_train)
    leaked_X, leaked_y = interpolate_minority(whole, y_train)
    for fold, (tr, va) in enumerate(cv.split(leaked_X, leaked_y)):
        model = forest(SEED + fold).fit(leaked_X[tr], leaked_y[tr])
        scores["before_cv"].append(roc_auc_score(leaked_y[va], model.predict_proba(leaked_X[va])[:, 1]))

    # Independent verification of the documented logistic regression configuration.
    lr = make_pipeline(preprocessor(X_train), LogisticRegression(C=10.0, solver="liblinear", max_iter=2000, random_state=SEED))
    lr.fit(X_train, y_train)
    prob = lr.predict_proba(X_test)[:, 1]
    actual = y_test.to_numpy()
    rng = np.random.default_rng(SEED)
    boot = []
    for _ in range(1000):
        idx = rng.integers(len(actual), size=len(actual))
        if len(np.unique(actual[idx])) == 2:
            boot.append(roc_auc_score(actual[idx], prob[idx]))
    return {
        "dataset_sha256": hashlib.sha256(Path(data_path).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        "versions": {"numpy": np.__version__, "pandas": pd.__version__, "scikit_learn": sklearn.__version__},
        "seed": SEED,
        "rows": len(df), "development_rows": len(X_train), "test_rows": len(X_test),
        "test_positive": int(y_test.sum()), "test_prevalence": float(y_test.mean()),
        "forest_trees": 120,
        "development_cv": {name: {"folds": list(map(float, values)), "mean": float(np.mean(values)), "std": float(np.std(values))} for name, values in scores.items()},
        "holdout": {"roc_auc": float(roc_auc_score(y_test, prob)), "average_precision": float(average_precision_score(y_test, prob)),
                    "brier": float(brier_score_loss(y_test, prob)), "prior_brier": float(brier_score_loss(y_test, np.full(len(y_test), y_train.mean()))),
                    "auc_ci": list(map(float, np.percentile(boot, [2.5, 97.5])))},
    }


if __name__ == "__main__":
    result = audit()
    path = ROOT / "audit_results.json"
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(path.read_text(encoding="utf-8"))
