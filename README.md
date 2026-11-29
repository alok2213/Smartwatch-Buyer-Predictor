<div align="center">

# ⌚ Smartwatch Propensity Intelligence

**Live Demo:** [https://smartwatch-buyer-predictor.onrender.com](https://smartwatch-buyer-predictor.onrender.com)

**An end-to-end machine learning project that predicts which customers are most likely to buy a smartwatch, and turns those scores into campaign decisions.**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![LightGBM](https://img.shields.io/badge/Model-LightGBM-2E8B57)
![scikit-learn](https://img.shields.io/badge/scikit--learn-Pipeline-F7931E?logo=scikitlearn&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-pytest-0A9EDC?logo=pytest&logoColor=white)

![Dashboard](docs/screenshots/Dashboard.png)

</div>

---

## 📌 Table of Contents

- [Overview](#-overview)
- [Business Problem](#-business-problem)
- [Key Results](#-key-results)
- [Features](#-features)
- [Screenshots](#-screenshots)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Usage](#-usage)
- [Methodology](#-methodology)
- [Key Insights](#-key-insights)
- [API Reference](#-api-reference)
- [Testing](#-testing)
- [Troubleshooting](#-troubleshooting)
- [Future Work](#-future-work)

---

## 🔎 Overview

**Smartwatch Propensity Intelligence** is a complete data science project: from raw pilot data to a production-style web application.

It takes data from a pilot campaign (**9,831 customer records**, about **21% buyers**) and builds a propensity model that gives every customer a probability of buying a smartwatch. A Flask web app then lets marketing teams use that model without writing any code:

- score a single customer and see *why* the score is what it is,
- upload a full customer list and get a contact recommendation,
- simulate campaign profit before spending any money,
- explore customer segments and review the model quality.

## 🎯 Business Problem

A retailer wants to launch a national smartwatch offer, but mailing every customer is expensive and most customers will never respond. The questions this project answers:

1. **Who** should receive the offer?
2. **How many** customers should be contacted before the extra contact stops making money?
3. **How much better** is model-based targeting than random mailing?

Economics used in the ROI simulator (all editable in the app):

| Parameter | Default |
|---|---|
| Cost per contact | **$1.8** |
| Profit per buyer | **$112** |
| Break-even response rate | **1.6%** (cost ÷ profit) |
| Contact cap | **2,00,000** customers |

## 🏆 Key Results

Champion model: **LightGBM**, evaluated on a locked 20% hold-out set using grouped folds (no customer appears in both train and validation).

| Metric | Value |
|---|---|
| ROC-AUC | **0.860** |
| PR-AUC | **0.693** |
| KS statistic | **0.599** |
| Lift @ top 10% | **3.74x** |
| Gain @ top 20% | **64.1%** of all buyers captured |
| Log loss | 0.348 |
| Brier score | 0.104 |

> **In plain words:** contacting only the top 20% of customers by score reaches about 64% of all buyers. The model needs just **8 input features**.

## ✨ Features

| Page | What it does |
|---|---|
| **Overview** | Pilot KPIs, score distribution and tier summary at a glance |
| **Score a customer** | Live probability dial, tier, rank among pilot customers, expected profit per contact, the matching business rule, "what would change the score" what-if analysis and a per-feature explanation |
| **Batch scoring** | Upload a CSV or XLSX list, get scores and contact recommendations, download the result |
| **Campaign ROI** | Choose cost, profit, cap, database size and response rate; compare model targeting against random mailing with profit curves |
| **Segments** | 5 K-means customer segments plus decision-tree business rules with action labels |
| **Customer explorer** | Search and filter the pilot customers, export to CSV |
| **Model report** | Hold-out metrics, parameters, feature importance and model comparison |
| **Insights** | What the pilot taught us, recommendations and data-quality issues to fix before launch |

**Score tiers**

| Tier | Meaning |
|---|---|
| Prime | Top 10% of scores |
| Strong | Next 10% |
| Moderate | Next 30% |
| Low | Bottom 50% |

## 🖼 Screenshots

<table>
  <tr>
    <td align="center"><b>Overview dashboard</b><br><img src="docs/screenshots/Dashboard.png" alt="Overview dashboard"></td>
    <td align="center"><b>Score a customer</b><br><img src="docs/screenshots/Predict.png" alt="Score a customer"></td>
  </tr>
  <tr>
    <td align="center"><b>Batch scoring</b><br><img src="docs/screenshots/Batch.png" alt="Batch scoring"></td>
    <td align="center"><b>Campaign ROI simulator</b><br><img src="docs/screenshots/Campaign.png" alt="Campaign ROI"></td>
  </tr>
  <tr>
    <td align="center"><b>Customer segments</b><br><img src="docs/screenshots/Segments.png" alt="Segments"></td>
    <td align="center"><b>Customer explorer</b><br><img src="docs/screenshots/Customers.png" alt="Customer explorer"></td>
  </tr>
  <tr>
    <td align="center"><b>Model report</b><br><img src="docs/screenshots/Model.png" alt="Model report"></td>
    <td align="center"><b>Insights</b><br><img src="docs/screenshots/insights.png" alt="Insights"></td>
  </tr>
</table>

## 🧰 Tech Stack

| Layer | Tools |
|---|---|
| Language | Python 3.11 |
| Web app | Flask, Jinja2 templates, vanilla JavaScript, Chart.js (bundled locally) |
| Modelling | LightGBM, XGBoost, scikit-learn (`Pipeline`, `ColumnTransformer`) |
| Data | pandas, NumPy, openpyxl |
| Serving | Waitress (Windows), Gunicorn (Linux/macOS) |
| Testing | pytest |
| Analysis | Jupyter notebooks (9 stages) |

## 📁 Project Structure

```
Smartwatch-Propensity-Intelligence/
├── app.py              # Flask app: pages and JSON API
├── services.py         # model loading, scoring, explanations, ROI maths
├── train.py            # re-train the champion model -> artifacts/
├── requirements.txt
├── artifacts/          # champion_pipeline.pkl, model_meta.json
├── data/               # raw + processed datasets, OOF scores, segments
├── docs/               # case study, notebook notes, screenshots
├── notebooks/          # 1-9 analysis notebooks (read data/, write artifacts/)
├── static/             # css/, js/, vendor/chart.umd.js
├── templates/          # base.html + one template per page
└── tests/              # pytest suite
```

## 🚀 Getting Started

### Prerequisites

- Python **3.10+** (developed on 3.11)
- `pip`

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/alok2213/Smartwatch-Buyer-Predictor.git
cd Smartwatch-Buyer-Predictor

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the app
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

### Production

```bash
# Linux / macOS
gunicorn -w 2 "app:create_app()"

# Windows
waitress-serve --call app:create_app
```

## 💡 Usage

### Score a single customer

Open **Score a customer**, enter gender, age, affluence grade, store visits in the last 3 months and loyalty tier. Leave age blank or choose *Not recorded* for gender if the value is missing. The model treats a missing value as a signal of its own.

### Batch scoring

Upload a `.csv` or `.xlsx` file with these columns:

| Column | Required | Example |
|---|---|---|
| `CustomerGender` | Yes | `Male` / `Female` / `Unknown` |
| `CustAge` | Yes | `26` |
| `CustAfflGrade` | Yes | `10` |
| `Last3MVisit` | Yes | `7` |
| `LoyalClass` | Yes | `Tin` / `Silver` / `Gold` / `Platinum` |
| `Last6MVisit` | Optional | `11` |

A ready-made example is available at `/template.csv`. Maximum upload size is 30 MB.

### Re-train the model

```bash
python train.py                                        # overwrites artifacts/ and data/oof_predictions.csv
python train.py --out /tmp/art --oof /tmp/oof.csv      # dry run, shipped model stays untouched
```

> ⚠️ The pickled pipeline is **version sensitive**. Train and serve with the same `scikit-learn` and `lightgbm` versions (see [Troubleshooting](#-troubleshooting)).

## 🧪 Methodology

The analysis is split into nine notebooks. Run them in order; each one reads the previous one's output.

| # | Notebook | Output |
|---|---|---|
| 1 | Data Cleaning and Preprocessing | `smartwatch_cleaned_v1.csv` |
| 2 | Feature Engineering | `smartwatch_features_v2.csv` |
| 3 | EDA (univariate + bivariate) | Insights |
| 4 | Outlier Detection and Treatment | `smartwatch_outlier_treated.csv` |
| 5 | Missing Value Imputation | `smartwatch_imputed.csv` |
| 6 | Feature Selection | `smartwatch_post_feature_selection.csv`, `selected_features.json` |
| 7 | Model Selection | `champion_pipeline.pkl`, `oof_predictions.csv` |
| 8 | Customer Segmentation | `customer_segments.csv` |
| 9 | Campaign ROI and Insights | ROI analysis |

**Selected features (8):** `CustAge`, `CustAfflGrade`, `is_young`, `Last3MVisit`, `loyalty_ord`, `age_missing`, `gender_missing`, `CustomerGender`.

**Modelling choices**

- **Grouped, stratified cross-validation.** Customer ids repeat in the data (9,831 rows, 6,239 unique ids), so rows of the same customer never appear in both training and validation.
- **Locked hold-out.** 20% of the data is kept aside and used once for the reported metrics.
- **Out-of-fold scores** for every customer feed the ROI analysis, so profit estimates are not inflated by training data.
- **Missing values are features.** Blank gender and age are predictive, so explicit `gender_missing` and `age_missing` flags are passed to the model.
- **Suspicious column excluded.** `DemHouseholdIncome` is kept for audit only because a block of very high values were all buyers.

**Customer segments**

| Segment | Description |
|---|---|
| Frequent-visit men | About 21 visits a year, highest buy rate |
| Occasional-visit men | About 12 visits a year, still above average |
| Women | Buy about half as often as the average customer |
| Senior loyalists | Average age 53, 21-year tenure, below-average interest |
| Gender not filled in | Lowest interest; capture gender at the kiosk |

## 📊 Key Insights

- **Youth is the strongest driver.** Buy rate is about 60% below age 25, 27% at 25-34 and 11% from 35 on.
- **Men buy about 3x as often as women** (33% vs 11%).
- **Young men are the core market.** Men aged 29 or under are 13% of customers but hold 48% of all buyers.
- **Affluence lifts the odds in every group.**
- **Unknown gender means low interest** (4-6% vs 21% overall).
- **More promotions did not mean more purchases.** Buy rate is flat across promotion counts.
- **Targeting beats mass mailing.** At a 2% database response, random contact of 2,00,000 customers earns about $88,000, while model-based selection earns **$0.8 to 2.8 million**.

**Recommended contact order:** young men → affluent young women and affluent older men → the rest by score. Stop contacting at the break-even score instead of filling the cap blindly.

## 🔌 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/healthz` | Health check |
| `GET` | `/api/overview` | Dashboard KPIs |
| `GET` | `/api/segments` | Segment summary |
| `GET` | `/api/model` | Model metrics and metadata |
| `POST` | `/api/predict` | Score one customer |
| `POST` | `/api/batch` | Score an uploaded file |
| `POST` | `/api/roi` | Run the campaign ROI simulation |
| `GET` | `/api/customers` | Browse pilot customers |
| `GET` | `/export/customers.csv` | Export customers |
| `GET` | `/template.csv` | Batch upload template |

**Example**

```bash
curl -X POST http://127.0.0.1:5000/api/predict \
  -H "Content-Type: application/json" \
  -d '{"gender": "Male", "age": 23, "affluence": 14, "visits3m": 8, "loyalty": "Silver"}'
```

The response contains the probability `p`, the score `tier`, the expected profit per contact, and per-feature `contributions` (log-odds) that explain the score.

## ✅ Testing

```bash
pytest -q
```

The suite checks that every page and API endpoint responds, that scoring behaves sensibly (young affluent customers score higher than older ones), that explanation contributions add up to the final probability, and that blank or invalid inputs are handled.

## 🛠 Troubleshooting

### `AttributeError: 'ColumnTransformer' object has no attribute '_name_to_fitted_passthrough'`

The UI shows *"Something went wrong on the server"* and the score dial stays empty.

**Cause:** the model in `artifacts/champion_pipeline.pkl` was saved with a **different scikit-learn version** than the one installed on your machine. `requirements.txt` uses `>=`, so pip may keep an older version.

**Fix (recommended): re-train with your own versions**

```bash
python train.py
```

This rebuilds `artifacts/champion_pipeline.pkl` using the libraries installed on your machine.

**Alternative:** upgrade scikit-learn to match the version used for training.

```bash
pip install --upgrade scikit-learn
pip show scikit-learn
```

To avoid this in future, pin exact versions in `requirements.txt` (for example `scikit-learn==<version>`) and use a virtual environment.

### `WARNING: Ignoring invalid distribution ~andas`

A leftover folder named `~andas` exists in your `site-packages`. It is harmless, but you can delete it to remove the warning.

## 🔭 Future Work

- Run a **test mailing** (20-30k customers with a random hold-out) to measure the real response rate and re-calibrate the cut-off.
- **Monitor drift** in age and gender mix and re-train after the campaign.
- Fix data-quality issues at source: repeated customer ids, placeholder spend values, missing demographics.
- Add authentication and Docker support for deployment.

## 📄 Documentation

- Full business write-up: [`docs/Customer Case Study.docx`](docs/Customer%20Case%20Study.docx)
- Notebook guide: [`docs/notebooks_README.md`](docs/notebooks_README.md)

---

<div align="center">

Built with ❤️ using Python, Flask and LightGBM.

</div>
