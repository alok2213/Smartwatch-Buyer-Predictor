"""Smartwatch Propensity Intelligence: Flask app for the buying-propensity project.

Run:  python app.py            (http://127.0.0.1:5000)
Prod: gunicorn -w 2 -b 0.0.0.0:8000 "app:create_app()"      (Linux/macOS)
      waitress-serve --call app:create_app                  (Windows)
"""
from __future__ import annotations

import io
import logging
import os

import numpy as np
from flask import Flask, Response, abort, jsonify, render_template, request, send_file
from flask.json.provider import DefaultJSONProvider

import services as svc


class NumpyJSON(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        return super().default(o)


class ApiError(ValueError):
    """Raised for invalid user input; becomes a 400 JSON response."""


def num(data, key, lo, hi, default=None, integer=False, required=False):
    raw = data.get(key)
    if raw in (None, ""):
        if required:
            raise ApiError(f"{key} is required.")
        return default
    try:
        v = float(raw)
    except (TypeError, ValueError):
        raise ApiError(f"{key} must be a number.")
    if not np.isfinite(v) or v < lo or v > hi:
        raise ApiError(f"{key} must be between {lo:g} and {hi:g}.")
    return int(round(v)) if integer else v


NAV = [
    ("dashboard", "Overview", "/"),
    ("predict", "Score a customer", "/predict"),
    ("batch", "Batch scoring", "/batch"),
    ("campaign", "Campaign ROI", "/campaign"),
    ("segments", "Segments", "/segments"),
    ("customers", "Customer explorer", "/customers"),
    ("model", "Model report", "/model"),
    ("insights", "Insights", "/insights"),
]

INSIGHTS = [
    ("Youth is the strongest driver", "Buy rate is about 60% below age 25, 27% at 25-34 and 11% from 35 on.", "Notebook 3"),
    ("Men buy about three times as often as women", "33% of men bought against 11% of women.", "Notebook 3"),
    ("Young men are the core market", "Men aged 29 or under are 13% of customers but hold 48% of all buyers, with a 77-90% buy rate.", "Notebook 8"),
    ("Affluence lifts the odds in every group", "Older men go from 13% to 33% when affluence is above 10.", "Notebooks 3, 8"),
    ("Unknown gender means low interest", "Blank or unknown gender buys at 4-6% against 21% overall. Collect gender at the kiosk.", "Notebooks 3, 5"),
    ("More promotions did not mean more purchases", "Buy rate is flat across the number of promotions received.", "Notebook 3"),
    ("Most survey and store variables do not matter", "Survey scores, store feedback, region, distance, marital status, payment mode and past categories showed no effect.", "Notebooks 3, 6"),
    ("A simple model is enough", "Eight inputs, LightGBM hold-out AUC 0.86, top-decile lift 3.7x, top 20% captures 64% of buyers.", "Notebook 7"),
    ("Targeting beats mass mailing when volume is capped or response is low", "Break-even response is 1.6%. At a 2% database response, random contact of 2,00,000 earns $88,000; model selection earns $0.8-2.8 million.", "Notebook 9"),
]
RECOMMENDATIONS = [
    "Contact in this order: young men (29 or under), then young women with high affluence and affluent men over 29, then the rest by model score.",
    "Drop older women with average affluence and customers with unknown gender from the offer.",
    "Run a test mailing first (20-30k customers, model-selected plus a random holdout) to learn the database's real response rate, then re-calibrate the cut-off.",
    "Do not fill the 2,00,000 cap blindly. It is an upper limit; stop at the break-even score.",
    "Do not raise promotion volume expecting more sales. Invest in choosing the right recipients.",
    "Monitor and re-train the score after the campaign, because the age and gender mix will drift.",
]
DATA_ISSUES = [
    ("Customer ids repeat", "9,831 rows carry only 6,239 distinct ids. The explorer therefore uses a row number as the key, and the model was validated with grouped folds on id."),
    ("Suspicious household income", "A block of rows with very high DemHouseholdIncome are all buyers. The model leaves this column out; it added no accuracy."),
    ("Placeholder values", "Spend of 0.01 and fractional visit counts look like placeholders. Fix them at source before the national roll-out."),
    ("Missing demographics", "About 12% of gender and 7% of age are blank. The blank itself is predictive, so the model gets a 'not recorded' flag."),
    ("Pilot is not the population", "Pilot customers walked up to a kiosk. Their 21% buy rate will be much higher than the response to a mailed offer."),
]


def create_app() -> Flask:
    app = Flask(__name__)
    app.json = NumpyJSON(app)
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log = app.logger
    store = svc.get_store()  # load model + data once at start-up
    log.info("Loaded %d pilot customers", len(store.df))

    @app.context_processor
    def inject():
        return {"nav": NAV, "active": request.endpoint, "champion": store.meta["champion"],
                "defaults": {"cost": svc.COST, "profit": svc.PROFIT, "cap": svc.CAP}}

    @app.after_request
    def headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # ---- pages -------------------------------------------------------------------------
    @app.get("/")
    def dashboard():
        return render_template("dashboard.html", title="Overview")

    @app.get("/predict")
    def predict():
        cuts = {"Moderate": store.cut[0.5], "Strong": store.cut[0.8], "Prime": store.cut[0.9]}
        return render_template("predict.html", title="Score a customer", cuts=cuts, tiers=store.tier_table())

    @app.get("/batch")
    def batch():
        return render_template("batch.html", title="Batch scoring")

    @app.get("/campaign")
    def campaign():
        return render_template("campaign.html", title="Campaign ROI")

    @app.get("/segments")
    def segments():
        return render_template("segments.html", title="Segments")

    @app.get("/customers")
    def customers():
        return render_template("customers.html", title="Customer explorer",
                               seg_names=svc.SEGMENT_NAMES, rules=svc.RULES, tiers=svc.TIER_ORDER)

    @app.get("/model")
    def model():
        return render_template("model.html", title="Model report")

    @app.get("/insights")
    def insights():
        return render_template("insights.html", title="Insights", insights=INSIGHTS,
                               recs=RECOMMENDATIONS, issues=DATA_ISSUES)

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", customers=len(store.df), champion=store.meta["champion"])

    # ---- JSON API ----------------------------------------------------------------------
    @app.get("/api/overview")
    def api_overview():
        return jsonify(store.overview())

    @app.get("/api/segments")
    def api_segments():
        return jsonify(store.segments())

    @app.get("/api/model")
    def api_model():
        return jsonify(store.model_report())

    @app.post("/api/predict")
    def api_predict():
        d = request.get_json(silent=True) or {}
        gender = d.get("gender", "Not recorded")
        if gender not in ("Male", "Female", "Unknown", "Not recorded"):
            raise ApiError("gender must be Male, Female, Unknown or Not recorded.")
        loyalty = d.get("loyalty", "Silver")
        if loyalty not in svc.LOYALTY:
            raise ApiError("loyalty must be Tin, Silver, Gold or Platinum.")
        inp = {
            "gender": None if gender == "Not recorded" else gender,
            "age": num(d, "age", 1, 100),
            "affluence": num(d, "affluence", 0, 30, required=True),
            "visits3m": num(d, "visits3m", 0, 30, required=True),
            "loyalty": loyalty,
        }
        return jsonify(store.predict_one(inp))

    @app.post("/api/batch")
    def api_batch():
        f = request.files.get("file")
        if not f or not f.filename:
            raise ApiError("Choose a .csv or .xlsx file to upload.")
        form = request.form
        cost = num(form, "cost", 0.01, 1000, svc.COST)
        profit = num(form, "profit", 0.01, 100000, svc.PROFIT)
        cap = num(form, "cap", 1, 100_000_000, svc.CAP, integer=True)
        rate = num(form, "rate", 0.1, 90, None)
        try:
            df = store.read_upload(f.filename, f.read())
        except ApiError:
            raise
        except ValueError as e:
            raise ApiError(str(e))
        except Exception as e:  # unreadable / corrupt file
            log.warning("upload failed: %s", e)
            raise ApiError("The file could not be read. Check that it is a valid CSV or Excel file.")
        return jsonify(store.batch_score(df, cost, profit, cap, rate / 100 if rate else None))

    @app.post("/api/roi")
    def api_roi():
        d = request.get_json(silent=True) or {}
        cost = num(d, "cost", 0.01, 1000, svc.COST)
        profit = num(d, "profit", 0.01, 100000, svc.PROFIT)
        if cost >= profit:
            raise ApiError("Profit per sale must be higher than the cost of contact.")
        cap = num(d, "cap", 1, 100_000_000, svc.CAP, integer=True)
        db = num(d, "db_size", 1000, 1_000_000_000, 1_000_000, integer=True)
        rate = num(d, "rate", 0.1, 60, 5) / 100
        return jsonify(store.roi(cost, profit, cap, db, rate))

    @app.get("/api/customers")
    def api_customers():
        d = store.filtered(request.args)
        size = min(max(int(request.args.get("size", 25) or 25), 5), 100)
        pages = max(1, -(-len(d) // size))
        page = min(max(int(request.args.get("page", 1) or 1), 1), pages)
        chunk = d.iloc[(page - 1) * size: page * size]
        cols = ["rid", "id", "gender", "age", "age_missing", "affluence", "visits3m", "loyalty", "segment_name",
                "rule", "propensity", "tier", "bought"]
        return jsonify({"total": int(len(d)), "page": page, "pages": pages, "size": size,
                        "buy_rate": float(d.bought.mean()) if len(d) else 0.0,
                        "rows": chunk[cols].round({"age": 0, "propensity": 4}).to_dict(orient="records")})

    @app.get("/export/customers.csv")
    def export_customers():
        d = store.filtered(request.args).head(100_000)
        cols = ["rid", "id", "gender", "age", "affluence", "visits3m", "loyalty", "segment_name", "rule",
                "propensity", "tier", "bought"]
        buf = io.StringIO()
        d[cols].round({"age": 0, "propensity": 4}).to_csv(buf, index=False)
        return Response(buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=pilot_customers.csv"})

    @app.get("/download/<token>")
    def download(token):
        item = store.get_batch(token)
        if not item:
            abort(404)
        data, name = item
        return send_file(io.BytesIO(data), mimetype="text/csv", as_attachment=True, download_name=name)

    @app.get("/template.csv")
    def template():
        csv = ("id,CustomerGender,CustAge,CustAfflGrade,Last3MVisit,Last6MVisit,LoyalClass\n"
               "5001,Male,23,12,8,13,Silver\n5002,Female,41,7,4,9,Gold\n5003,,,9,6,10,Tin\n5004,Male,34,14,11,18,Platinum\n")
        return Response(csv, mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=batch_template.csv"})

    # ---- errors ------------------------------------------------------------------------
    @app.errorhandler(ApiError)
    def bad_input(e):
        return jsonify(error=str(e)), 400

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="The file is larger than 30 MB. Split it and upload in parts."), 413

    @app.errorhandler(404)
    def not_found(_):
        if request.path.startswith(("/api/", "/download/")):
            return jsonify(error="Not found. Batch downloads expire when the server restarts."), 404
        return render_template("error.html", title="Page not found", code=404,
                               msg="That page does not exist."), 404

    @app.errorhandler(500)
    def server_error(e):
        log.exception("server error: %s", e)
        if request.path.startswith("/api/"):
            return jsonify(error="Something went wrong on the server. Check the terminal log."), 500
        return render_template("error.html", title="Server error", code=500,
                               msg="Something went wrong. Check the terminal log."), 500

    return app


if __name__ == "__main__":
    create_app().run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)), debug=False)
