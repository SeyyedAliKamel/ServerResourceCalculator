# پیش‌بینی مصرف منابع پردازشی در محیط‌های ابری با استفاده از یادگیری ماشین
# Cloud Resource Consumption Prediction Using Machine Learning

[English Documentation](#-english-documentation) | [مستندات فارسی](#-مستندات-فارسی)

---

## 🇮🇷 مستندات فارسی

یک برنامه وب سبک پایتونی برای **پیش‌بینی مصرف منابع پردازشی در محیط‌های ابری** (`CPU %`, `RAM %`, `Disk I/O MB/s`, `Network Mbps`) با استفاده از **یادگیری ماشین (Machine Learning)**، مهندسی ویژگی‌های سری زمانی، مقایسه مدل‌ها، تحلیل پیش‌دستانه مقیاس‌دهی ابری (Proactive Auto-Scaling) و مشاور هوشمند مبتنی بر **RAG محلی + Gemini API**.

### ۱. ابزارها و کتابخانه‌های استفاده‌شده (What We Use & Why)

| لایه | ابزار / کتابخانه | محل استفاده | نقش در پروژه |
|---|---|---|---|
| **سرور وب و API** | `FastAPI` + `Uvicorn` | [main.py](main.py), [server/app.py](server/app.py) | سرو رابط وب استاتیک، ارائه APIهای REST برای آپلود دیتاست، آموزش مدل، پیش‌بینی و خروجی گزارش |
| **رابط کاربری (Web UI)** | `HTML5` + `CSS3` + `Vanilla JS` + `Canvas` | [server/static/](server/static) | رابط کاربری بدون نیاز به Node.js با پشتیبانی دو‌زبانه (فارسی RTL با فونت `Vazirmatn` و انگلیسی با `Inter`)، تم تیره/روشن و رسم نمودارهای سری زمانی روی `<canvas>` |
| **پردازش داده و CSV** | `Pandas` + `NumPy` | [core/dataset.py](core/dataset.py), [core/features.py](core/features.py) | خواندن CSVهای ویرگولی/نقطه‌ویرگولی، نرمال‌سازی واحدهای Bitbrains/Kaggle، درون‌یابی مقادیر گمشده و ساخت ویژگی‌های سری زمانی |
| **یادگیری ماشین (ML)** | `scikit-learn` | [core/ml_pipeline.py](core/ml_pipeline.py), [core/rag.py](core/rag.py) | آموزش و مقایسه `Ridge`، `RandomForestRegressor` و `HistGradientBoostingRegressor`، محاسبه اهمیت ویژگی‌ها و بردارسازی TF-IDF برای RAG |
| **اعتبارسنجی داده‌ها** | `Pydantic` | [core/models.py](core/models.py) | تعریف و اعتبارسنجی مدل‌های ورودی/خروجی بین هسته ML و رابط وب |
| **هوش مصنوعی و RAG** | `Requests` + `python-dotenv` | [core/config.py](core/config.py), [core/rag.py](core/rag.py) | جستجوی محلی اسناد دانش در `data/knowledge/` و ارسال زمینه آزمایش به Gemini API (`gemini-3.5-flash-lite`) با چرخش چند کلید |
| **تست خودکار** | `pytest` | [tests/](tests) | تست واحد مهندسی ویژگی، آموزش مدل‌ها، RAG و تست یکپارچه HTTP سرور واقعی |

---

### ۲. دیتاست‌های استفاده‌شده و نحوه نرمال‌سازی (Datasets & Normalization)

پروژه از چند دیتاست واقعی **Kaggle** (ذخیره‌شده در [data/kaggle/](data/kaggle)) همراه با یک دیتاست شبیه‌سازی‌شده پشتیبانی می‌کند و امکان **آپلود هر فایل CSV دلخواه** (Bitbrains، Alibaba، Google Cluster، Azure VM) را نیز دارد:

- **[bitbrains_vm_1.csv](data/kaggle/bitbrains_vm_1.csv)** *(پیش‌فرض)* — ۸٬۶۳۴ رکورد واقعی از دیتاسنتر Bitbrains (`gauravdhamane/gwa-bitbrains`, `fastStorage/2013-8/1.csv`)
- **[bitbrains_vm_3.csv](data/kaggle/bitbrains_vm_3.csv)** — ۳٬۷۹۹ رکورد واقعی (`fastStorage/2013-8/3.csv`)
- **[bitbrains_vm_10.csv](data/kaggle/bitbrains_vm_10.csv)** — ۱۶٬۱۴۰ رکورد واقعی (`fastStorage/2013-8/10.csv`)
- **[cloud_workload_dataset.csv](data/kaggle/cloud_workload_dataset.csv)** — داده‌های بار کاری و زمان‌بندی ابری از Kaggle (`zoya77/cloud-workload-dataset-for-scheduling-analysis`)
- **[sample_cloud_trace.csv](data/sample_cloud_trace.csv)** — ۱٬۴۴۰ رکورد شبیه‌سازی‌شده در بازه‌های ۵ دقیقه‌ای (۵ روز با چرخه شبانه‌روزی و جهش‌های بار کاری)

#### نحوه استانداردسازی داده‌ها در [core/dataset.py](core/dataset.py)
1. **تشخیص خودکار جداکننده:** فایل‌های Bitbrains با `;` (یا `;\t`) و فایل‌های استاندارد با `,` خوانده می‌شوند.
2. **نگاشت خودکار ستون‌ها (`COLUMN_ALIASES`):** ستون‌های ورودی به‌صورت خودکار به ۵ متغیر استاندارد نگاشت می‌شوند: `timestamp`، `cpu_usage_pct`، `ram_usage_pct`، `disk_io_mbps`، `network_mbps` و `active_requests`.
3. **تبدیل واحدهای Bitbrains:**
   - **رم (%):** `Memory usage [KB] / Memory capacity provisioned [KB] * 100`
   - **دیسک (MB/s):** `(Disk read throughput [KB/s] + Disk write throughput [KB/s]) / 1024`
   - **شبکه (Mbps):** `(Network received [KB/s] + Network transmitted [KB/s]) * 8 / 1024`
   - **زمان:** تبدیل Timestamp عددی Unix Epoch به فرمت خوانای `YYYY-MM-DD HH:MM`.

---

### ۳. نحوه کار پایپ‌لاین یادگیری ماشین (How It Works)

#### الف) مهندسی ویژگی سری زمانی ([core/features.py](core/features.py))
برای تبدیل سری زمانی خام به مسئله یادگیری نظارت‌شده `(X, y)` با افق پیش‌بینی `h` گام جلوتر (`1` تا `12` گام):
- **ویژگی‌های تأخیری (Lag Features):** مقادیر گذشته در گام‌های `lag_1`، `lag_2`، `lag_3` و `lag_6` برای تمام متغیرهای تله‌متری.
- **پنجره متحرک (Rolling Window):** میانگین متحرک (`rolling_mean_5`) و انحراف معیار متحرک (`rolling_std_5`) در ۵ گام اخیر.
- **نرخ تغییر (Trend / Delta):** تفاضل گام فعلی نسبت به گام قبلی (`delta_1`).
- **ویژگی‌های چرخه‌ای زمان:** `hour_sin` و `hour_cos` برای ثبت الگوی مصرف ساعات اوج روز در برابر شب.

#### ب) آموزش و مقایسه مدل‌ها ([core/ml_pipeline.py](core/ml_pipeline.py))
- **تقسیم زمانی بدون نشت داده (Chronological Split):** داده‌ها به ترتیب زمان به بخش آموزش (پیش‌فرض ۸۰٪) و آزمون (۲۰٪) تقسیم می‌شوند (بدون Shuffle تصادفی).
- **سه مدل مقایسه‌شده:**
  1. **Ridge Regression** (با `StandardScaler` به‌عنوان مدل پایه خطی)
  2. **Random Forest Regressor** (`n_estimators=80, max_depth=12`)
  3. **HistGradientBoostingRegressor** (`max_iter=120, max_depth=6, learning_rate=0.08`)
- **معیارهای ارزیابی:** `MAE`، `RMSE`، `R² Score`، `MAPE (%)` و زمان آموزش (میلی‌ثانیه). بهترین مدل بر اساس کمترین `RMSE` انتخاب می‌شود و اهمیت ویژگی‌ها (`feature_importances_` برای Random Forest، قدر مطلق ضرایب برای Ridge و `permutation_importance` برای HistGB) استخراج می‌گردد.

#### ج) پیش‌بینی زنده و تصمیم‌گیری مقیاس‌دهی (`predict_all_resources`)
با دریافت وضعیت فعلی سرور (یا بارگذاری آخرین رکورد دیتاست)، مدل انتخابی برای هر ۴ منبع (`CPU`، `RAM`، `Disk I/O` و `Network`) مقدار گام آینده را پیش‌بینی کرده و وضعیت را طبقه‌بندی می‌کند:
- **`overload` (CPU ≥ 80% یا RAM ≥ 80%):** هشدار اشباع و پیشنهاد مقیاس‌دهی افقی پیش‌دستانه (Proactive Scale-Out).
- **`underutilized` (CPU ≤ 22% و RAM ≤ 30%):** پیشنهاد کوچک‌سازی VM یا تجمیع بار کاری برای کاهش هزینه.
- **`healthy`:** مصرف در محدوده پایدار و بهینه.

#### د) مشاور هوشمند RAG محلی + Gemini ([core/rag.py](core/rag.py))
- اسناد فنی پوشه [data/knowledge/](data/knowledge) با الگوریتم ترکیبی TF-IDF (کلمه‌ای و کاراکتری `char_wb` برای پشتیبانی از سوالات فارسی و انگلیسی) نمایه‌سازی می‌شوند.
- هنگام سوال کاربر یا کلیک روی **«تحلیل پیش‌بینی فعلی با هوش مصنوعی»**، قطعات مرتبط دانش به همراه نتایج واقعی آزمایش ML (`MAE/RMSE/R²` و ویژگی‌های برتر) و پیش‌بینی زنده به Gemini API ارسال شده و پاسخ ساختاریافته JSON تولید می‌شود (در صورت نبود کلید API، جستجوی محلی RAG به‌عنوان Fallback عمل می‌کند).

---

### ۴. ساختار پروژه و راه‌اندازی سریع

```text
ServerResourceCalculator/
├── main.py                      # نقطه شروع برنامه (یافتن پورت آزاد و اجرای Uvicorn + باز کردن مرورگر)
├── server/
│   ├── app.py                   # مسیرهای FastAPI (/api/meta, /api/dataset/*, /api/train, /api/predict, /api/ai/advise, /api/export/*)
│   └── static/                  # رابط کاربری تک‌صفحه‌ای (index.html, style.css, app.js)
├── core/
│   ├── config.py                # تنظیمات مسیرها و بارگذاری کلیدهای Gemini از .env
│   ├── dataset.py               # لودر دیتاست‌های Kaggle/Bitbrains و نرمال‌سازی ستون‌ها
│   ├── features.py              # ساخت ویژگی‌های تاخیری، میانگین متحرک، شیب و زمان چرخه‌ای
│   ├── ml_pipeline.py           # آموزش Ridge / RandomForest / HistGB و پیش‌بینی چندمنبعی
│   ├── models.py                # اسکیماهای Pydantic
│   ├── i18n.py                  # ترجمه کامل رابط کاربری (فارسی و انگلیسی)
│   ├── rag.py                   # شاخص محلی TF-IDF + کلاینت Gemini API
│   └── exporter.py              # تولید گزارش‌های Markdown (.md) و JSON (.json)
├── data/
│   ├── kaggle/                  # دیتاست‌های واقعی دانلودشده از Kaggle (Bitbrains و Cloud Workload)
│   ├── knowledge/               # پایگاه دانش Markdown برای سیستم RAG
│   └── sample_cloud_trace.csv   # دیتاست نمونه شبیه‌سازی‌شده
└── tests/                       # تست‌های ML، RAG و سرور HTTP
```

```powershell
# ۱. نصب پیش‌نیازها
python -m pip install -r requirements.txt

# ۲. تنظیم اختیاری کلید Gemini API برای بخش مشاور هوشمند
Copy-Item .env.example .env
# مقدار GEMINI_API_KEY را در فایل .env وارد کنید

# ۳. اجرای برنامه وب
python main.py

# ۴. اجرای تست‌ها
python -m pytest -v
```

---

## 🇬🇧 English Documentation

A lightweight Python web application for **predicting cloud compute resource consumption** (`CPU %`, `RAM %`, `Disk I/O MB/s`, `Network Mbps`) using **Machine Learning**, time-series feature engineering, model benchmarking, proactive auto-scaling classification, and a **Local TF-IDF RAG + Gemini** advisor.

### 1. Tech Stack & How Each Component Is Used

| Layer | Technology | Files | How It Is Used |
|---|---|---|---|
| **Web Server & API** | `FastAPI` + `Uvicorn` | [main.py](main.py), [server/app.py](server/app.py) | `main.py` finds an open local port (`8000` fallback list), launches `uvicorn`, and opens the browser. `server/app.py` serves static assets and REST endpoints for dataset loading, training, live prediction, exports, and AI advice. |
| **Frontend UI** | `HTML5` + `CSS3` + `Vanilla JS` + `Canvas` | [server/static/](server/static) | Zero-build single-page UI with Dark/Light mode, English / Persian (`Vazirmatn` RTL) language switching, and crisp high-DPI HTML5 `<canvas>` line charts (telemetry preview & Actual vs. Predicted). |
| **Data Processing** | `Pandas` + `NumPy` | [core/dataset.py](core/dataset.py), [core/features.py](core/features.py) | Handles `,` and `;` CSV delimiters, normalizes Bitbrains/Kaggle units, interpolates gaps, and constructs supervised lag/rolling/time features. |
| **Machine Learning** | `scikit-learn` | [core/ml_pipeline.py](core/ml_pipeline.py), [core/rag.py](core/rag.py) | Trains & compares `Ridge` (with `StandardScaler`), `RandomForestRegressor`, and `HistGradientBoostingRegressor`; computes `MAE`, `RMSE`, `R²`, `MAPE`, and feature importances; runs TF-IDF similarity for local RAG. |
| **Schemas** | `Pydantic` | [core/models.py](core/models.py) | Strictly validates dataset summaries, training configs, evaluation results, forecast requests, and structured LLM outputs. |
| **AI & Config** | `Requests` + `python-dotenv` | [core/config.py](core/config.py), [core/rag.py](core/rag.py) | Loads `GEMINI_API_KEY` / `GEMINI_API_KEYS` from `.env` and calls `gemini-3.5-flash-lite` REST API with key rotation and offline RAG fallback. |
| **Testing** | `pytest` | [tests/](tests) | Tests feature engineering, Bitbrains CSV parsing, model training, RAG retrieval/fallback, and live `uvicorn` HTTP endpoints. |

---

### 2. Datasets & Normalization Pipeline

The repository includes four real datasets fetched from **Kaggle** in [data/kaggle/](data/kaggle), one synthetic 5-minute trace, and arbitrary CSV upload support:

- **[bitbrains_vm_1.csv](data/kaggle/bitbrains_vm_1.csv)** *(default)* — `8,634` rows from Kaggle `gauravdhamane/gwa-bitbrains` (`fastStorage/2013-8/1.csv`)
- **[bitbrains_vm_3.csv](data/kaggle/bitbrains_vm_3.csv)** — `3,799` rows (`fastStorage/2013-8/3.csv`)
- **[bitbrains_vm_10.csv](data/kaggle/bitbrains_vm_10.csv)** — `16,140` rows (`fastStorage/2013-8/10.csv`)
- **[cloud_workload_dataset.csv](data/kaggle/cloud_workload_dataset.csv)** — Scheduling & resource usage trace from Kaggle `zoya77/cloud-workload-dataset-for-scheduling-analysis`
- **[sample_cloud_trace.csv](data/sample_cloud_trace.csv)** — `1,440` synthetic 5-minute interval rows (diurnal traffic + batch spikes)

Inside [core/dataset.py](core/dataset.py):
- Column aliases auto-map headers from **Bitbrains**, **Alibaba**, **Google Cluster**, and **Azure VM** traces into `timestamp`, `cpu_usage_pct`, `ram_usage_pct`, `disk_io_mbps`, `network_mbps`, and `active_requests`.
- For Bitbrains traces, RAM utilization % is derived from `Memory usage [KB] / Memory capacity provisioned [KB] * 100`, Disk read + write `KB/s` are summed and converted to `MB/s`, Network Rx + Tx `KB/s` are converted to `Mbps`, and Unix epoch timestamps are formatted to `YYYY-MM-DD HH:MM`.

---

### 3. ML Pipeline & API Endpoints

1. **Feature Engineering ([core/features.py](core/features.py)):**
   Builds lag features (`lag_1`, `lag_2`, `lag_3`, `lag_6`), 5-step rolling mean & std (`rolling_mean_5`, `rolling_std_5`), 1-step delta (`delta_1`), and cyclical hour-of-day (`hour_sin`, `hour_cos`), shifting the chosen target by `-horizon` steps.
2. **Chronological Training & Evaluation ([core/ml_pipeline.py](core/ml_pipeline.py)):**
   Splits strictly in chronological order (default `80%` train / `20%` test, no random shuffling) to prevent future leakage, evaluates `Ridge`, `RandomForestRegressor`, and `HistGradientBoostingRegressor`, selects the lowest-`RMSE` winner, and extracts normalized feature importances.
3. **Live Multi-Resource Forecasting & Scaling Status:**
   Forecasts upcoming `CPU %`, `RAM %`, `Disk I/O`, and `Network` simultaneously and classifies the state as `overload` (`>= 80%` CPU/RAM), `underutilized` (`<= 22%` CPU and `<= 30%` RAM), or `healthy`.
4. **REST Endpoints ([server/app.py](server/app.py)):**
   - `GET /api/meta` — UI translations, built-in dataset registry, active dataset summary, and latest telemetry row
   - `POST /api/dataset/select/{dataset_id}` & `POST /api/dataset/upload` — Switch or upload CSV traces
   - `POST /api/train` — Train and compare all 3 ML models
   - `POST /api/predict` — Live multi-resource forecast + scaling advice
   - `POST /api/ai/advise` — Local TF-IDF RAG + Gemini analysis grounded on active experiment metrics
   - `GET /api/export/markdown` & `GET /api/export/json` — Download experiment & forecast reports

### 4. Quick Start

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env   # optional: add GEMINI_API_KEY
python main.py
```

Run tests:
```powershell
python -m pytest -v
```
