# V2 Changelog

## Added

- Reproducible workload profiles and workload generation API.
- Common V2 recommendation API for baseline, machine-learning, and evidence strategies.
- Controlled benchmark API with count, concurrency, repetition, and SLO settings.
- Protected V2 benchmark execution using `BENCHMARK_API_KEY`.
- Per-request result capture and aggregate benchmark summaries.
- JSON experiment history and JSON/CSV exports.
- Model artifact metadata and feature-importance endpoint.
- Responsive `/dashboard` interface.
- V2 audit, architecture, benchmarking, and test documentation.

## Preserved

- Existing V1 FastAPI endpoints.
- Existing Iris prediction and Modal integration.
- Existing rule-based and Random Forest policy behavior.
- Existing Phase 7 and Phase 7F policies.
- Existing in-process metrics.
- Existing Docker deployment path.

## Known limitations

- Modal benchmark calls require credentials and a reachable deployed function.
- No live CPU or memory stress is generated.
- No React source was available in the repository.
- The Random Forest artifact uses synthetic proxy labels and is not evidence of cloud-runtime optimality.
