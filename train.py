"""Re-train the champion propensity model and write it to artifacts/.

Mirrors notebook 7: LightGBM on the 8 selected features, evaluated with grouped, stratified folds
(rows sharing a customer id never straddle train and validation).

    python train.py                       # writes artifacts/*.pkl|json and data/oof_predictions.csv
    python train.py --out /tmp/art --oof /tmp/oof.csv     # try it without touching the shipped model
"""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

BASE = Path(__file__).resolve().parent
PARAMS = dict(colsample_bytree=0.6, learning_rate=0.02, min_child_samples=100, n_estimators=300, num_leaves=16,
              reg_lambda=0, subsample=1.0, subsample_freq=1, random_state=0, n_jobs=1, verbose=-1)


def build(num, cat):
    pre = ColumnTransformer([("num", "passthrough", num),
                             ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat)])
    return Pipeline([("pre", pre), ("model", LGBMClassifier(**PARAMS))])


def metrics(y, p):
    fpr, tpr, _ = roc_curve(y, p)
    order = np.argsort(-p, kind="stable")
    ys = np.asarray(y)[order]
    k10, k20 = int(len(ys) * 0.10), int(len(ys) * 0.20)
    return {"ROC-AUC": roc_auc_score(y, p), "PR-AUC": average_precision_score(y, p), "KS": float((tpr - fpr).max()),
            "Lift@10%": float(ys[:k10].mean() / ys.mean()), "Gain@20%": float(ys[:k20].sum() / ys.sum()),
            "LogLoss": log_loss(y, p), "Brier": brier_score_loss(y, p)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=BASE / "data", type=Path)
    ap.add_argument("--out", default=BASE / "artifacts", type=Path)
    ap.add_argument("--oof", default=BASE / "data" / "oof_predictions.csv", type=Path)
    a = ap.parse_args()

    sel = json.loads((a.data / "selected_features.json").read_text())
    num, cat, target, group = sel["numeric"], sel["categorical"], sel["target"], sel["group"]
    features = num + cat
    df = pd.read_csv(a.data / "smartwatch_post_feature_selection.csv")
    X, y, g = df[features], df[target], df[group]

    # 1) 20% hold-out (locked away), used once for the reported metrics
    dev, test = next(StratifiedGroupKFold(5, shuffle=True, random_state=42).split(X, y, g))
    hold = build(num, cat).fit(X.iloc[dev], y.iloc[dev])
    m = metrics(y.iloc[test], hold.predict_proba(X.iloc[test])[:, 1])
    print("hold-out:", {k: round(v, 4) for k, v in m.items()})

    # 2) out-of-fold scores for every customer (feed the ROI analysis)
    oof = np.zeros(len(df))
    for tr, va in StratifiedGroupKFold(5, shuffle=True, random_state=42).split(X, y, g):
        oof[va] = build(num, cat).fit(X.iloc[tr], y.iloc[tr]).predict_proba(X.iloc[va])[:, 1]
    print("out-of-fold ROC-AUC: %.4f" % roc_auc_score(y, oof))

    # 3) final model refit on all data
    final = build(num, cat).fit(X, y)
    a.out.mkdir(parents=True, exist_ok=True)
    joblib.dump(final, a.out / "champion_pipeline.pkl")
    meta = {"champion": "LightGBM", "features": features, "holdout_metrics": m,
            "params": {f"model__{k}": str(v) for k, v in PARAMS.items() if k not in ("random_state", "n_jobs", "verbose", "subsample_freq")}}
    (a.out / "model_meta.json").write_text(json.dumps(meta, indent=2))
    a.oof.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"id": df[group], target: y, "propensity": oof}).to_csv(a.oof, index=False)
    print("saved ->", a.out, "and", a.oof)


if __name__ == "__main__":
    main()
