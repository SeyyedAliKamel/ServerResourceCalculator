# Machine Learning Models for Cloud Workload Forecasting

## Model Comparison
- **Ridge Regression (Linear Baseline):** Fast, interpretable linear model with L2 regularization. Performs well when utilization follows smooth diurnal/autoregressive trends, but struggles with sudden non-linear spikes or cross-metric saturation effects.
- **Random Forest Regressor:** Ensemble of decision trees trained with bootstrap aggregation. Captures non-linear interactions (e.g., high request rates + high disk I/O driving CPU saturation) and is robust to noisy telemetry outliers.
- **HistGradientBoostingRegressor:** Histogram-based gradient boosted trees (similar in spirit to LightGBM). Typically achieves the lowest MAE and RMSE on tabular time-series lag features with fast training speed.

## Evaluation Metrics
- **MAE (Mean Absolute Error):** Average magnitude of prediction error in original units (e.g., percentage points of CPU %).
- **RMSE (Root Mean Squared Error):** Penalizes large spike mispredictions more heavily than MAE.
- **R² (Coefficient of Determination):** Fraction of variance explained by the model (closer to `1.0` indicates stronger predictive fit).
- **MAPE (%):** Percentage error relative to actual consumption; useful when comparing across different scales (e.g. Disk MB/s vs. Network Mbps).
