# Cloud Telemetry Datasets & Time-Series Feature Engineering

## Standard Public Cloud Traces
- **Bitbrains (GWA-T-12):** Enterprise datacenter VM traces sampled every 5 minutes (`CPU usage [%]`, `Memory usage [KB]`, `Disk read/write throughput [KB/s]`, `Network received/transmitted [KB/s]`).
- **Alibaba Cluster Trace:** Large-scale production container and batch job telemetry (`cpu_util_percent`, `mem_util_percent`, `disk_io_percent`, `net_in`, `net_out`).
- **Google Cluster Trace:** Borg task-level CPU, canonical memory usage, assigned memory, and disk I/O time-series.
- **Azure VM Workload Trace:** Periodic CPU utilization percentages (`avg cpu`, `max cpu`, `min cpu`) across cloud VMs over 30-day windows.

## Feature Engineering for Resource Forecasting
- **Lag Features (`lag_1`, `lag_2`, `lag_3`, `lag_6`):** Past utilization values capture autocorrelation and short-term momentum.
- **Rolling Window Statistics (`rolling_mean`, `rolling_std`, `rolling_max`):** Smooth out transient noise while preserving burst volatility.
- **Rate of Change (`delta_1`):** Sudden positive spikes signal incoming traffic surges or batch jobs.
- **Cyclical Time Features (`hour_sin`, `hour_cos`):** Capture daily diurnal patterns (business-hour peaks vs. night-time troughs).
- **Chronological Splitting:** Always split train/test sets strictly by time order (never random shuffle) to prevent future data leakage.
