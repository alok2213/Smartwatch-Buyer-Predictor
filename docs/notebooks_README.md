# Smartwatch Buying Propensity – Analysis Notebooks

Run the notebooks in order (each reads the previous one's output from `Datasets/`).

| # | Notebook | Output |
|---|---|---|
| 1 | Data Cleaning and Preprocessing | `smartwatch_cleaned_v1.csv` |
| 2 | Feature Engineering | `smartwatch_features_v2.csv` |
| 3 | EDA (univariate + bivariate) | – |
| 4 | Outlier Detection and Treatment | `smartwatch_outlier_treated.csv` |
| 5 | Missing Value Imputation | `smartwatch_imputed.csv` |
| 6 | Feature Selection | `smartwatch_post_feature_selection.csv`, `selected_features.json` |
| 7 | Model Selection | `models/champion_pipeline.pkl`, `oof_predictions.csv` |
| 8 | Customer Segmentation | `customer_segments.csv` |
| 9 | Campaign ROI and Insights | – |

Requirements: pandas, numpy, scikit-learn, scipy, matplotlib, seaborn, xgboost, lightgbm, openpyxl, joblib.
