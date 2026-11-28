"""Service layer for the Smartwatch Propensity Studio.

Everything here is derived from the project's own artefacts:
  artifacts/champion_pipeline.pkl   -> LightGBM propensity model
  data/oof_predictions.csv          -> out-of-fold scores for the pilot customers
  data/customer_segments.csv          -> K-means segment + decision-tree leaf
  data/smartwatch_post_feature_selection.csv / smartwatch_imputed.csv

The ROI maths and the data-preparation rules mirror notebooks 8 and 9.
"""
from __future__ import annotations

import io
import json
import os
import threading
import uuid
import warnings
from collections import OrderedDict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=UserWarning)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("SMARTWATCH_DATA_DIR", BASE_DIR / "data"))
MODEL_DIR = Path(os.environ.get("SMARTWATCH_MODEL_DIR", BASE_DIR / "artifacts"))

# ---- business defaults (case study) --------------------------------------------------
COST, PROFIT, CAP = 1.8, 112.0, 200_000
# medians of the raw pilot file, used by notebook 9 to fill missing values at deployment
AGE_FILL, AFFL_FILL, VISIT_FILL, LOYALTY_FILL = 39.0, 8.0, 7.0, 1
LOYALTY = {"Tin": 0, "Silver": 1, "Gold": 2, "Platinum": 3}

SEGMENT_NAMES = {
    0: "Gender not filled in",
    1: "Frequent-visit men",
    2: "Women",
    3: "Occasional-visit men",
    4: "Senior loyalists",
}
SEGMENT_NOTES = {
    0: "Blank or unknown gender. Lowest interest; capture gender at the kiosk.",
    1: "Men who visit about 21 times a year. Highest buy rate of the K-means groups.",
    2: "Women of all ages. Buy about half as often as the average customer.",
    3: "Men with about 12 visits a year. Still well above average.",
    4: "Older (avg 53), 21-year loyalty tenure, higher spend. Below-average interest.",
}

# decision-tree leaves from notebook 8 (depth 3, min 150 per leaf)
RULES = {
    7: ("Men aged 29 or under, affluence 12+", "Prioritise"),
    6: ("Men aged 29 or under, affluence up to 11", "Prioritise"),
    4: ("Women or unknown gender, 29 or under, affluence 11+", "Next wave"),
    14: ("Men over 29, affluence 11+", "Next wave"),
    11: ("Women or unknown gender, over 29, affluence 13+", "By score"),
    3: ("Women or unknown gender, 29 or under, affluence up to 10", "By score"),
    13: ("Men over 29, affluence up to 10", "By score"),
    10: ("Women or unknown gender, over 29, affluence up to 12", "Drop"),
}

TIER_ORDER = ["Prime", "Strong", "Moderate", "Low"]
TIER_DESC = {"Prime": "Top 10% of scores", "Strong": "Next 10%", "Moderate": "Next 30%", "Low": "Bottom 50%"}

FEATURE_LABELS = {
    "CustAge": "Age",
    "CustAfflGrade": "Affluence grade",
    "is_young": "Aged 24 or under",
    "Last3MVisit": "Store visits, last 3 months",
    "gender_missing": "Gender not recorded",
    "loyalty_ord": "Loyalty tier",
    "age_missing": "Age not recorded",
    "CustomerGender": "Gender",
}

# hold-out permutation importance (AUC drop), notebook 7 section 8
PERM_IMPORTANCE = [("Gender", 0.114), ("Age", 0.100), ("Affluence grade", 0.054), ("Visits, last 3 months", 0.022)]
# 5-fold grouped CV ROC-AUC of the tuned / default models, notebook 7
CV_AUC = [("LightGBM", 0.869), ("Random Forest", 0.867), ("XGBoost", 0.866), ("Gradient Boosting", 0.866),
          ("Logistic Regression", 0.840)]


# ---- helpers --------------------------------------------------------------------------
def shift_scores(pr, target_rate: float):
    """Constant log-odds shift so the mean probability equals target_rate (notebook 9)."""
    pr = np.clip(np.asarray(pr, dtype=float), 1e-6, 1 - 1e-6)
    z = np.log(pr / (1 - pr))
    lo, hi = -15.0, 15.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if (1 / (1 + np.exp(-(z + mid)))).mean() > target_rate:
            hi = mid
        else:
            lo = mid
    return 1 / (1 + np.exp(-(z + (lo + hi) / 2)))


def rule_leaf(gender, age, affl):
    """Vectorised version of the notebook-8 decision tree."""
    g = np.asarray(gender) == "Male"
    age, affl = np.asarray(age, dtype=float), np.asarray(affl, dtype=float)
    young = age <= 29
    return np.where(
        young,
        np.where(g, np.where(affl > 11, 7, 6), np.where(affl > 10, 4, 3)),
        np.where(g, np.where(affl > 10, 14, 13), np.where(affl > 12, 11, 10)),
    )


def _to_num(s):
    return pd.to_numeric(s, errors="coerce")


class Store:
    def __init__(self):
        D = DATA_DIR
        self.pipe = joblib.load(MODEL_DIR / "champion_pipeline.pkl")
        self.meta = json.loads((MODEL_DIR / "model_meta.json").read_text())
        self.features = self.meta["features"]

        fs = pd.read_csv(D / "smartwatch_post_feature_selection.csv")
        oof = pd.read_csv(D / "oof_predictions.csv")
        seg = pd.read_csv(D / "customer_segments.csv")
        imp = pd.read_csv(D / "smartwatch_imputed.csv",
                          usecols=["id", "LoyalClass", "CustSpend", "LoyalTenure", "Last12MVisit"])
        n = len(fs)
        if not (len(oof) == len(seg) == len(imp) == n and (fs.id.values == oof.id.values).all()
                and (fs.id.values == seg.id.values).all() and (fs.id.values == imp.id.values).all()):
            raise ValueError("Dataset files are not row-aligned; re-run notebooks 6-8.")

        df = pd.DataFrame({
            "rid": np.arange(1, n + 1), "id": fs.id.values, "gender": fs.CustomerGender.astype(str).values,
            "age": fs.CustAge.values, "age_missing": fs.age_missing.values, "affluence": fs.CustAfflGrade.values,
            "visits3m": fs.Last3MVisit.values, "loyalty": imp.LoyalClass.astype(str).values,
            "spend": imp.CustSpend.values, "tenure": imp.LoyalTenure.values, "visits12m": imp.Last12MVisit.values,
            "bought": fs.WatchbuyInd.values, "propensity": oof.propensity.values,
            "segment": seg.segment.values, "leaf": seg.leaf.values,
        })
        self.cut = {q: float(np.quantile(df.propensity, q)) for q in (0.5, 0.8, 0.9)}
        df["tier"] = self.tier_of(df.propensity.values)
        df["segment_name"] = df.segment.map(SEGMENT_NAMES)
        df["rule"] = df.leaf.map(lambda k: RULES[k][0])
        self.df = df
        self.base = float(df.bought.mean())
        self.oof_scores = df.propensity.values
        self._batches: OrderedDict[str, tuple[bytes, str]] = OrderedDict()
        self._lock = threading.Lock()
        self._cache: dict = {}

    # ---- tiers ---------------------------------------------------------------------
    def tier_of(self, p):
        p = np.asarray(p, dtype=float)
        return np.select([p >= self.cut[0.9], p >= self.cut[0.8], p >= self.cut[0.5]],
                         ["Prime", "Strong", "Moderate"], "Low")

    def tier_table(self):
        out = []
        for t in TIER_ORDER:
            s = self.df[self.df.tier == t]
            out.append({"tier": t, "desc": TIER_DESC[t], "customers": int(len(s)),
                        "buy_rate": float(s.bought.mean()), "min_score": float(s.propensity.min()),
                        "max_score": float(s.propensity.max()), "lift": float(s.bought.mean() / self.base)})
        return out

    # ---- feature preparation (mirrors notebook 9 `prepare`) -------------------------
    def prepare(self, db: pd.DataFrame):
        d = db.copy()
        d.columns = [str(c).strip() for c in d.columns]
        d = d.rename(columns={"Last6MVsit": "Last6MVisit"})
        out, notes = pd.DataFrame(index=d.index), []

        if "CustomerGender" in d:
            gl = d["CustomerGender"].map(lambda v: None if pd.isna(v) else str(v).strip().lower())
        else:
            gl = pd.Series([None] * len(d), index=d.index)
            notes.append("No CustomerGender column: every row treated as gender not recorded.")
        gmap = {"male": "Male", "m": "Male", "female": "Female", "f": "Female", "unknown": "Unknown", "u": "Unknown"}
        cg = gl.map(lambda v: gmap.get(v))
        out["gender_missing"] = cg.isna().astype(int)
        out["CustomerGender"] = cg.fillna("Unknown")
        if "CustomerGender" in d and out.gender_missing.sum():
            notes.append(f"{int(out.gender_missing.sum()):,} rows with blank or unrecognised gender flagged as 'not recorded'.")

        age = _to_num(d["CustAge"]) if "CustAge" in d else pd.Series(np.nan, index=d.index)
        age = age.where((age >= 0) & (age <= 110))
        out["age_missing"] = age.isna().astype(int)
        if out.age_missing.sum():
            notes.append(f"{int(out.age_missing.sum()):,} rows without a usable age filled with the pilot median ({AGE_FILL:.0f}).")
        out["CustAge"] = age.fillna(AGE_FILL)
        out["is_young"] = (out.CustAge <= 24).astype(int)

        affl = _to_num(d["CustAfflGrade"]) if "CustAfflGrade" in d else pd.Series(np.nan, index=d.index)
        affl = affl.where((affl >= 0) & (affl <= 30))
        if affl.isna().sum():
            notes.append(f"{int(affl.isna().sum()):,} rows without a valid affluence grade (0-30) filled with the median ({AFFL_FILL:.0f}).")
        out["CustAfflGrade"] = affl.fillna(AFFL_FILL)

        l3 = _to_num(d["Last3MVisit"]) if "Last3MVisit" in d else pd.Series(np.nan, index=d.index)
        if l3.isna().sum():
            notes.append(f"{int(l3.isna().sum()):,} rows without Last3MVisit filled with the median ({VISIT_FILL:.0f}).")
        l3 = l3.fillna(VISIT_FILL).clip(lower=0).round()
        if "Last6MVisit" in d:
            l6 = _to_num(d["Last6MVisit"])
            l3 = pd.Series(np.where(l6.notna(), np.minimum(l3, l6), l3), index=d.index)
        out["Last3MVisit"] = l3

        if "LoyalClass" in d:
            lo = d["LoyalClass"].map(lambda v: None if pd.isna(v) else LOYALTY.get(str(v).strip().title()))
        else:
            lo = pd.Series([None] * len(d), index=d.index)
        if lo.isna().sum():
            notes.append(f"{int(lo.isna().sum()):,} rows without a recognised LoyalClass (Tin/Silver/Gold/Platinum) set to Silver.")
        out["loyalty_ord"] = lo.astype(float).fillna(LOYALTY_FILL)
        return out[self.features], notes

    def score(self, X: pd.DataFrame) -> np.ndarray:
        return self.pipe.predict_proba(X)[:, 1]

    # ---- explanation ----------------------------------------------------------------
    def contributions(self, X: pd.DataFrame):
        pre, mdl = self.pipe.named_steps["pre"], self.pipe.named_steps["model"]
        names = [n.split("__", 1)[1] for n in pre.get_feature_names_out()]
        c = mdl.booster_.predict(pre.transform(X), pred_contrib=True)[0]
        grouped: dict[str, float] = {}
        for nm, v in zip(names, c[:-1]):
            key = "CustomerGender" if nm.startswith("CustomerGender") else nm
            grouped[key] = grouped.get(key, 0.0) + float(v)
        return grouped, float(c[-1])

    # ---- single customer ------------------------------------------------------------
    def predict_one(self, inp: dict) -> dict:
        def run(i):
            row = pd.DataFrame([{
                "CustomerGender": i["gender"], "CustAge": i["age"], "CustAfflGrade": i["affluence"],
                "Last3MVisit": i["visits3m"], "LoyalClass": i["loyalty"]}])
            X, _ = self.prepare(row)
            return X, float(self.score(X)[0])

        X, p = run(inp)
        contrib, base = self.contributions(X)
        rowv = X.iloc[0]
        shown = {"CustAge": f"{rowv.CustAge:.0f}", "CustAfflGrade": f"{rowv.CustAfflGrade:.0f}",
                 "is_young": "Yes" if rowv.is_young else "No", "Last3MVisit": f"{rowv.Last3MVisit:.0f}",
                 "gender_missing": "Yes" if rowv.gender_missing else "No",
                 "loyalty_ord": ["Tin", "Silver", "Gold", "Platinum"][int(rowv.loyalty_ord)],
                 "age_missing": "Yes" if rowv.age_missing else "No", "CustomerGender": rowv.CustomerGender}
        contribs = sorted(
            [{"key": k, "label": FEATURE_LABELS[k], "value": shown[k], "logodds": v, "odds_x": float(np.exp(v))}
             for k, v in contrib.items()], key=lambda r: -abs(r["logodds"]))

        what_if = []
        def add(label, change):
            alt = {**inp, **change}
            _, q = run(alt)
            what_if.append({"label": label, "p": q, "delta": q - p})
        if rowv.CustomerGender != "Male":
            add("If the customer were male", {"gender": "Male"})
        if inp["age"] is not None and inp["age"] > 25:
            add("If the customer were 10 years younger", {"age": max(18, inp["age"] - 10)})
        if inp["affluence"] <= 26:
            add("If affluence grade were 4 points higher", {"affluence": inp["affluence"] + 4})
        add("If visits in the last 3 months were 3 higher", {"visits3m": inp["visits3m"] + 3})

        leaf = int(rule_leaf([rowv.CustomerGender], [rowv.CustAge], [rowv.CustAfflGrade])[0])
        leaf_df = self.df[self.df.leaf == leaf]
        tier = str(self.tier_of([p])[0])
        return {
            "p": p, "tier": tier, "tier_desc": TIER_DESC[tier],
            "tier_buy_rate": next(t["buy_rate"] for t in self.tier_table() if t["tier"] == tier),
            "percentile": float((self.oof_scores < p).mean()),
            "expected_profit": PROFIT * p - COST, "breakeven": COST / PROFIT,
            "rule": {"leaf": leaf, "label": RULES[leaf][0], "action": RULES[leaf][1],
                     "customers": int(len(leaf_df)), "buy_rate": float(leaf_df.bought.mean())},
            "contributions": contribs, "base_p": float(1 / (1 + np.exp(-base))),
            "what_if": what_if, "prepared": {k: (float(v) if not isinstance(v, str) else v) for k, v in rowv.items()},
        }

    # ---- batch ----------------------------------------------------------------------
    def read_upload(self, filename: str, raw: bytes) -> pd.DataFrame:
        ext = Path(filename).suffix.lower()
        if ext in (".csv", ".txt", ".tsv"):
            df = pd.read_csv(io.BytesIO(raw), sep=None, engine="python")
        elif ext in (".xlsx", ".xlsm"):
            df = pd.read_excel(io.BytesIO(raw), engine="openpyxl")
        else:
            raise ValueError("Upload a .csv or .xlsx file.")
        if df.empty:
            raise ValueError("The file has no rows.")
        if len(df) > 250_000:
            raise ValueError("Files are limited to 250,000 rows. Split the file and upload in parts.")
        return df

    def batch_score(self, df: pd.DataFrame, cost, profit, cap, response_rate=None) -> dict:
        X, notes = self.prepare(df)
        p = self.score(X)
        be = cost / profit
        res = df.copy().reset_index(drop=True)
        res["propensity"] = np.round(p, 4)
        res["tier"] = self.tier_of(p)
        res["rank"] = pd.Series(p).rank(method="first", ascending=False).astype(int).values
        used = p
        if response_rate:
            used = shift_scores(p, response_rate)
            res["propensity_adjusted"] = np.round(used, 4)
        res["expected_profit_per_contact"] = np.round(profit * used - cost, 2)
        order = np.argsort(-used, kind="stable")
        flag = np.zeros(len(res), dtype=bool)
        keep = order[: int(cap)]
        flag[keep] = used[keep] >= be
        res["contact_recommended"] = np.where(flag, "Yes", "No")
        res = res.sort_values("rank")

        n_contact = int(flag.sum())
        exp_buyers = float(used[flag].sum())
        tiers = [{"tier": t, "customers": int((res.tier == t).sum())} for t in TIER_ORDER]
        token = uuid.uuid4().hex
        buf = io.StringIO()
        res.to_csv(buf, index=False)
        with self._lock:
            self._batches[token] = (buf.getvalue().encode("utf-8"), "scored_customers.csv")
            while len(self._batches) > 8:
                self._batches.popitem(last=False)
        if not response_rate:
            notes.append("Scores are calibrated to the pilot (21% buy rate). Enter an expected response rate to get "
                         "database-calibrated break-even decisions.")
        show = [c for c in df.columns[:4]] + ["propensity", "tier", "contact_recommended"]
        return {
            "rows": int(len(res)), "notes": notes, "token": token, "mean_score": float(p.mean()),
            "tiers": tiers, "recommended": n_contact, "expected_buyers": exp_buyers,
            "cost": cost * n_contact, "profit": profit * exp_buyers - cost * n_contact,
            "calibrated": bool(response_rate), "breakeven": be,
            "preview_columns": list(dict.fromkeys(show)),
            "preview": json.loads(res.head(15)[list(dict.fromkeys(show))].to_json(orient="records")),
        }

    def get_batch(self, token):
        with self._lock:
            return self._batches.get(token)

    # ---- explorer -------------------------------------------------------------------
    def filtered(self, args) -> pd.DataFrame:
        d = self.df
        q = (args.get("q") or "").strip()
        if q:
            d = d[d.id.astype(str).str.contains(q, regex=False) | (d.rid.astype(str) == q)]
        for key, col in (("gender", "gender"), ("tier", "tier"), ("loyalty", "loyalty")):
            v = args.get(key)
            if v:
                d = d[d[col] == v]
        for key, col in (("segment", "segment"), ("leaf", "leaf")):
            v = args.get(key)
            if v not in (None, ""):
                d = d[d[col] == int(v)]
        v = args.get("bought")
        if v in ("0", "1"):
            d = d[d.bought == int(v)]
        for key, col, op in (("min_p", "propensity", "ge"), ("max_p", "propensity", "le"),
                             ("min_age", "age", "ge"), ("max_age", "age", "le")):
            v = args.get(key)
            if v not in (None, ""):
                f = float(v) / (100 if col == "propensity" else 1)
                d = d[d[col] >= f] if op == "ge" else d[d[col] <= f]
        sort = args.get("sort", "propensity")
        if sort not in {"propensity", "age", "affluence", "visits3m", "rid", "spend"}:
            sort = "propensity"
        return d.sort_values(sort, ascending=args.get("dir") == "asc", kind="stable")

    # ---- reports (cached) -----------------------------------------------------------
    def _cached(self, key, fn):
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    def overview(self):
        return self._cached("overview", self._overview)

    def _overview(self):
        d, m = self.df, self.meta["holdout_metrics"]

        def rate(col, bins=None, labels=None, order=None):
            key = pd.cut(d[col], bins=bins, labels=labels) if bins is not None else d[col]
            g = d.groupby(key, observed=True).bought.agg(["mean", "size"])
            if order:
                g = g.reindex(order)
            return {"labels": [str(i) for i in g.index], "rate": g["mean"].round(4).tolist(), "n": g["size"].tolist()}

        s = d.sort_values("propensity", ascending=False)
        gain_x = np.linspace(0, 1, 21)
        cum = s.bought.cumsum().values / s.bought.sum()
        gain = [0.0] + [float(cum[max(int(len(s) * x) - 1, 0)]) for x in gain_x[1:]]
        return {
            "kpis": {"customers": int(len(d)), "unique_ids": int(d.id.nunique()), "buyers": int(d.bought.sum()),
                     "buy_rate": self.base, "auc": m["ROC-AUC"], "lift10": m["Lift@10%"], "gain20": m["Gain@20%"],
                     "breakeven": COST / PROFIT, "champion": self.meta["champion"]},
            "age": rate("age", [-1, 24, 29, 34, 44, 54, 200], ["24 or under", "25-29", "30-34", "35-44", "45-54", "55+"]),
            "gender": rate("gender", order=["Male", "Female", "Unknown"]),
            "affluence": rate("affluence", [-1, 5, 8, 10, 12, 100], ["0-5", "6-8", "9-10", "11-12", "13+"]),
            "loyalty": rate("loyalty", order=["Tin", "Silver", "Gold", "Platinum"]),
            "visits": rate("visits3m", [-1, 3, 7, 11, 100], ["0-3", "4-7", "8-11", "12+"]),
            "tiers": self.tier_table(),
            "gain": {"x": gain_x.tolist(), "y": gain},
        }

    def segments(self):
        return self._cached("segments", self._segments)

    def _segments(self):
        d, base = self.df, self.base
        km = []
        for k, s in d.groupby("segment"):
            km.append({"segment": int(k), "name": SEGMENT_NAMES[int(k)], "note": SEGMENT_NOTES[int(k)],
                       "customers": int(len(s)), "share": float(len(s) / len(d)), "buy_rate": float(s.bought.mean()),
                       "lift": float(s.bought.mean() / base), "age": float(s.age.mean()),
                       "pct_male": float((s.gender == "Male").mean()), "pct_female": float((s.gender == "Female").mean()),
                       "pct_unknown": float((s.gender == "Unknown").mean()), "visits12m": float(s.visits12m.mean()),
                       "tenure": float(s.tenure.mean()), "spend": float(s.spend.median())})
        km.sort(key=lambda r: -r["buy_rate"])
        tree = []
        tb = d.bought.sum()
        for k, s in d.groupby("leaf"):
            tree.append({"leaf": int(k), "rule": RULES[int(k)][0], "action": RULES[int(k)][1],
                         "customers": int(len(s)), "share": float(len(s) / len(d)), "buyers": int(s.bought.sum()),
                         "buy_rate": float(s.bought.mean()), "lift": float(s.bought.mean() / base),
                         "share_of_buyers": float(s.bought.sum() / tb)})
        tree.sort(key=lambda r: -r["buy_rate"])
        return {"kmeans": km, "tree": tree, "base": base}

    def model_report(self):
        return self._cached("model", self._model_report)

    def _model_report(self):
        from sklearn.metrics import roc_curve, roc_auc_score
        d = self.df
        fpr, tpr, _ = roc_curve(d.bought, d.propensity)
        idx = np.unique(np.linspace(0, len(fpr) - 1, 80).astype(int))
        dec = pd.qcut(d.propensity.rank(method="first", ascending=False), 10, labels=range(1, 11))
        g = d.groupby(dec, observed=True).agg(pred=("propensity", "mean"), actual=("bought", "mean"),
                                              n=("bought", "size"), lo=("propensity", "min"), hi=("propensity", "max"))
        tot = d.bought.sum()
        g["captured"] = d.groupby(dec, observed=True).bought.sum() / tot
        return {
            "champion": self.meta["champion"], "metrics": self.meta["holdout_metrics"],
            "params": {k.replace("model__", ""): v for k, v in self.meta["params"].items()},
            "features": self.features, "oof_auc": float(roc_auc_score(d.bought, d.propensity)),
            "roc": {"fpr": fpr[idx].tolist(), "tpr": tpr[idx].tolist()},
            "deciles": [{"decile": int(i), "pred": float(r.pred), "actual": float(r.actual), "customers": int(r.n),
                         "lo": float(r.lo), "hi": float(r.hi), "captured": float(r.captured)} for i, r in g.iterrows()],
            "importance": [{"name": n, "value": v} for n, v in PERM_IMPORTANCE],
            "cv_auc": [{"name": n, "value": v} for n, v in CV_AUC],
        }

    # ---- campaign ROI ---------------------------------------------------------------
    def roi(self, cost, profit, cap, db_size, r) -> dict:
        be = cost / profit

        def scenario(rr):
            pr = np.sort(shift_scores(self.oof_scores, rr))[::-1]
            w = db_size / len(pr)
            worthwhile = int((pr >= be).sum())
            k = int(min(cap / w, worthwhile))
            contacts = k * w
            buyers = w * pr[:k].sum()
            prof = profit * buyers - cost * contacts
            rand_n = min(cap, db_size)
            rand_profit = rand_n * (profit * rr - cost)
            return pr, w, {"contacts": contacts, "buyers": buyers, "cost": cost * contacts, "profit": prof,
                           "response": buyers / contacts if contacts else 0.0,
                           "roi": prof / (cost * contacts) if contacts else 0.0,
                           "random_profit": rand_profit, "uplift": prof - rand_profit,
                           "worthwhile_contacts": worthwhile * w, "cap_binding": bool(cap / w < worthwhile)}

        pr, w, main = scenario(r)
        idx = np.unique(np.linspace(0, len(pr) - 1, 240).astype(int))
        contacts = w * (idx + 1)
        curve = {"contacts": contacts.tolist(),
                 "model": (profit * w * np.cumsum(pr)[idx] - cost * contacts).tolist(),
                 "random": (contacts * (profit * r - cost)).tolist()}
        sens = []
        for rr in sorted({0.01, 0.02, 0.05, 0.10, 0.20, round(float(r), 4)}):
            sens.append({"rate": rr, **scenario(rr)[2]})

        d = self.df.sort_values("propensity", ascending=False).reset_index(drop=True)
        cum = d.bought.cumsum().values
        n_all = len(d)
        pilot = []
        for q in (0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.75, 1.0):
            k = int(n_all * q)
            b = int(cum[k - 1])
            pilot.append({"share": q, "contacts": k, "buyers": b, "response": b / k, "captured": b / cum[-1],
                          "profit": profit * b - cost * k, "random": (profit * self.base - cost) * k,
                          "roi": (profit * b - cost * k) / (cost * k)})
        grid_p, grid_c = [60, 80, 112, 150, 200], [1.0, 1.8, 2.5, 3.5]
        return {"breakeven": be, "main": main, "curve": curve, "sensitivity": sens, "pilot": pilot,
                "grid": {"profits": grid_p, "costs": grid_c, "values": [[c / p for c in grid_c] for p in grid_p]},
                "inputs": {"cost": cost, "profit": profit, "cap": cap, "db_size": db_size, "rate": r}}


_store: Store | None = None
_store_lock = threading.Lock()


def get_store() -> Store:
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                _store = Store()
    return _store
