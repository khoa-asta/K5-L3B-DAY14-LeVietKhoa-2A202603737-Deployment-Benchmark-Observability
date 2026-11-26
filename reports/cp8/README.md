# CP8 evidence

- `verification.json`: final 71 checks, including report numbers, source copies, traces/logs, protected files and screenshots.
- `scale_1_command.json`, `scale_3_command.json`, matching logs and `*_replica_verification.json`: valid 100-user, 2-minute runs with exactly 1/3 replicas and `--no-deps`.
- Root `benchmark-results/` contains exact copies of the original production CSV files.
- `dashboard_baseline.json`: instant PromQL snapshot with 30 Locust users and two agents; the Grafana screenshot uses the corresponding historical five-minute window.
- `fault_experiments.json`: five-second polls and measured alert transition times for A/B; `two_alerts_firing.json`, `alerts_at_screenshot.json` and `rules_evaluated.json` preserve Prometheus evidence.
- `jaeger_*_trace.json`: real Jaeger API v3 OTLP responses. `jaeger_*_matching_logs.jsonl`: the actual selected log lines with matching trace IDs. `trace_analysis.json`: exact durations and calculations.
- `screenshot_*_metadata.json`: actual local UI URLs and capture times. Images are in root `screenshots/`.
- `promtool_tests.log`: SUCCESS from the supplied rule test fixture. `cleanup.log`: cleanup command output.
- `invalid_attempt_replicas2/`: interrupted, excluded measurements after Compose unexpectedly restored two replicas; never used in the report.

All measurements used mock LLMs. Provider secrets were unnecessary. CP7/CP8 work is complete locally. The user-provided Railway PNG from Downloads is now saved as `screenshots/dashboard.png`; all seven required screenshots are present. No GitHub push or LMS submission was performed.
