# Measured results (generated from actual evidence)

Generated only from on-disk k6 summaries and Kubernetes telemetry. No values are simulated.

| Scenario | Transaction rate/s | HTTP request rate/s | HTTP avg latency ms | HTTP p95 latency ms | Transaction failures % |
|---|---:|---:|---:|---:|---:|
| low | 0.43 | 1.69 | 90.84 | 245.18 | 1.30% |
| increasing | 8.30 | 33.20 | 614.29 | 2691.53 | 0.00% |
| decreasing | 0.43 | 1.71 | 85.19 | 229.25 | 0.56% |

## HPA observations

- low: replicas min=1, max=2, final=2; HPA CPU utilization mean=40.85%.
- increasing: replicas min=2, max=5, final=5; HPA CPU utilization mean=476.17%.
- decreasing: replicas min=2, max=5, final=2; HPA CPU utilization mean=73.26%.

Observed replica range: 1 to 5.
Actual scaling must be checked against the time series and test logs.

## Evidence files

- hpa-timeseries.csv: actual Kubernetes HPA samples.
- *-summary.json: raw k6 summaries.
- *-k6-console.log: k6 test logs.
- hpa-replicas.png, hpa-cpu.png, throughput.png, response-time.png, errors.png: plots of measured values or explicit missing-data notices.

## Discussion checklist

1. Did Auth scale above one replica under increasing traffic, then scale down? Cite timestamps.
2. Compare observed throughput, p95 latency, failures and CPU across the three scenarios.
3. Discuss bottlenecks only when supported by observations.
4. HTTP request rate and end-to-end transaction rate measure different things.
