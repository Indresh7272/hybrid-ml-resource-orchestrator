# V2 Implementation Audit

## Project state inspected

- The repository was a FastAPI service with no React package or frontend source.
- The backend is organized under `app/`; it exposes Iris prediction, hybrid orchestration, metrics, benchmark, and policy comparison endpoints.
- The container runtime executes local scikit-learn Iris inference.
- The serverless runtime invokes a deployed Modal function through the Modal SDK.
- The existing Random Forest runtime-policy artifact is present at `artifacts/runtime_policy.joblib` in this workspace. It was trained from synthetic proxy labels, so it remains unsuitable as evidence of real cloud optimality.
- The empirical Phase 7 policy uses the checked-in profile evidence JSON.
- The Phase 7F policy is recommendation-only and separately handles measured concurrency evidence.
- Benchmark scripts exist for external HTTP execution, but the repository did not contain an in-process benchmark API or persistent experiment history.
- Existing tests are small policy scripts, not pytest suites.

## Existing working features

- FastAPI application and interactive API documentation.
- Direct container inference through `POST /predict`.
- Random Forest/rule-based runtime recommendation.
- Modal remote inference integration.
- Forced-runtime benchmark endpoint protected by `BENCHMARK_API_KEY`.
- In-process metrics snapshot and reset.
- Profile and adaptive policy comparison endpoints.
- Docker deployment configuration.
- Existing evidence JSON and benchmark scripts.

## Incomplete features and technical debt

- No React application existed to preserve or enhance.
- No structured workload-generation module was separated from policy code.
- No V2 benchmark API accepted request count, concurrency, repetitions, and SLO together.
- Benchmark result calculations were not persisted by an application API.
- The dashboard was a static information page.
- Metrics were process-local and could be lost on restart.
- The Random Forest feature pipeline could load only when `runtime_policy.joblib` existed.
- External benchmark scripts required deployed credentials and could not be used offline.
- Synthetic proxy-label model metrics must not be presented as real runtime optimality.
- Docker configuration does not copy a React build because no React build existed.

## API inventory

Existing endpoints include `/health`, `/predict`, `/orchestrate`, `/orchestrate/predict`, `/metrics`, `/metrics/reset`, `/benchmark/predict`, `/orchestrate/compare`, and `/orchestrate/adaptive`.

V2 adds workload listing and generation, common-strategy recommendations, benchmark execution, experiment history, JSON/CSV export, and model metadata endpoints under `/api/v2`.

## Dependencies

FastAPI, Uvicorn, Pydantic, scikit-learn, NumPy, pandas, joblib, and Modal are retained. No frontend framework or additional visualization dependency was added.

## Proposed V2 changes delivered

- Separated reproducible workload descriptors.
- Added baseline, ML, and measured-evidence recommendation views.
- Added a controlled benchmark engine protected by the existing `BENCHMARK_API_KEY` mechanism; the dashboard submits the key without persisting it.
- Added per-request and aggregate latency, P95, throughput, failure, and SLO metrics.
- Added JSON experiment persistence and JSON/CSV export.
- Added a responsive dashboard at `/dashboard`.
- Added model artifact availability and feature-importance reporting.
- Added focused V2 unit tests and architecture documentation.

## Risks and compatibility

- Modal calls remain external and require deployment credentials.
- The local benchmark serverless path fails safely when Modal credentials/services are unavailable.
- CPU and memory values are descriptors, not stress measurements.
- Live concurrency is supplied by benchmark configuration and is not host resource utilization.
- V1 endpoints remain compatible.
