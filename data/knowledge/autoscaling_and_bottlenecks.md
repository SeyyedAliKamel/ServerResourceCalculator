# Proactive Cloud Auto-Scaling & Bottleneck Interpretation

## Proactive vs. Reactive Scaling
- Reactive auto-scaling waits until CPU or RAM crosses a threshold (e.g., 80%), causing cold-start latency during container/VM spin-up.
- **ML-based proactive forecasting** predicts resource usage several steps ahead (e.g., 5–60 minutes) so orchestrators (Kubernetes HPA, cloud ASGs) can pre-warm instances before SLA degradation occurs.

## Bottleneck Threshold Guidelines
- **Overload / Scale-Up Risk (`>= 80%` CPU or RAM):** Risk of CPU throttling, request queuing, or OOMKills. Recommend horizontal scale-out or vertical tier upgrade.
- **Moderate / Healthy Zone (`30% - 75%`):** Balanced utilization with sufficient burst headroom.
- **Underutilized / Scale-Down Opportunity (`<= 20%` sustained):** Candidate for instance rightsizing or consolidating workloads to reduce cloud cost and energy waste.
- **I/O & Network Saturation:** High Disk I/O (`> 300 MB/s` on standard SSD) or Network spikes (`> 600 Mbps`) often precede CPU wait-time (`iowait`) bottlenecks.
