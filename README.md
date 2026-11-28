# Smartwatch Propensity Intelligence

Flask app for the smartwatch buying-propensity project. Score a customer, score an uploaded list,
simulate campaign ROI, explore segments and review the model.

## Layout

```
Smartwatch-Propensity-Intelligence/
├── app.py              # Flask app: pages and JSON API
├── services.py         # model loading, scoring, explanations, ROI maths
├── train.py            # re-train the champion model -> artifacts/
├── requirements.txt
├── artifacts/          # champion_pipeline.pkl, model_meta.json
├── data/               # raw + processed datasets, OOF scores, segments
├── docs/               # case study, notebook notes
├── notebooks/          # 1-9 analysis notebooks (read data/ and write artifacts/)
├── static/             # css/, js/, vendor/chart.umd.js
├── templates/          # base.html + one template per page
└── tests/
```

## Run

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                      # http://127.0.0.1:5000
```

Production: `gunicorn -w 2 "app:create_app()"` (Linux/macOS) or `waitress-serve --call app:create_app` (Windows).

## Re-train

```bash
python train.py                    # overwrites artifacts/ and data/oof_predictions.csv
python train.py --out /tmp/art --oof /tmp/oof.csv     # dry run, leaves the shipped model untouched
```

Use the same scikit-learn and lightgbm versions for training and serving; the pickle is version sensitive.

## Pages

Overview, Score a customer (live dial, what-if, explanation), Batch scoring (CSV/XLSX), Campaign ROI,
Segments, Customer explorer, Model report, Insights.

Batch columns: `CustomerGender, CustAge, CustAfflGrade, Last3MVisit, LoyalClass` (optional `Last6MVisit`);
example at `/template.csv`.

## Tests

`pytest -q`
