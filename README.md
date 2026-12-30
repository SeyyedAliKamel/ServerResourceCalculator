# پیش‌بینی مصرف منابع پردازشی در محیط‌های ابری با استفاده از یادگیری ماشین
### Cloud Resource Consumption Prediction Using Machine Learning

A lightweight Python Web Application (**FastAPI + HTML/CSS/JS Canvas Charts**) for **predicting cloud compute resource consumption** (`CPU %`, `RAM %`, `Disk I/O`, `Network`) using **Machine Learning**, time-series feature engineering, and **Gemini + Local RAG** interpretation.

## Features
- **Cloud Trace Ingestion:** Built-in realistic 5-minute cloud VM trace (`data/sample_cloud_trace.csv`, 1,440 steps) plus CSV upload with auto-detection for **Bitbrains**, **Alibaba Cluster**, **Google Cluster**, and **Azure VM** traces.
- **Time-Series Feature Engineering:** Lag features (`lag_1`, `lag_2`, `lag_3`, `lag_6`), rolling mean & std windows, rate-of-change deltas, and cyclical hour-of-day encodings with chronological (leakage-free) train/test splitting.
- **ML Model Training & Comparison:** Trains and evaluates **Ridge Regression**, **Random Forest Regressor**, and **HistGradientBoostingRegressor** across `MAE`, `RMSE`, `R²`, `MAPE (%)`, and training time, with **Actual vs. Predicted** Canvas charts and **Feature Importance** bars.
- **Live Forecasting & Proactive Auto-Scaling:** Forecasts upcoming CPU, RAM, Disk I/O, and Network usage and classifies scaling status (`overload`, `healthy`, `underutilized`).
- **Bilingual UI (فارسی / English) & Gemini RAG Advisor:** Full RTL Persian (`Vazirmatn`) and English support, Dark/Light themes, AI explanation of model metrics and forecasts, and Markdown/JSON report downloads.

## Quick Start

1. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```

2. (Optional) Configure your Gemini API key in `.env`:
   ```powershell
   Copy-Item .env.example .env
   # Set GEMINI_API_KEY=...
   ```

3. Run the Web UI:
   ```powershell
   python main.py
   ```

4. Run unit & API integration tests:
   ```powershell
   python -m pytest -v
   ```
