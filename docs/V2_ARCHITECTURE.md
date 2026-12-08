# V2 Architecture

## Logical components

```mermaid
flowchart LR
  UI[Dashboard / API Client] --> W[Workload Profile Generator]
  W --> R[Runtime Selection Engine]
  R --> C[Container Runtime]
  R --> S[Serverless Runtime]
  C --> B[Benchmark Engine]
  S --> B
  B --> P[Performance Analysis]
  P --> H[Experiment History]
  H --> E[JSON / CSV Export]
  M[Random Forest Artifact] --> R
  EV[Measured Evidence JSON] --> R
```

## Component responsibilities

- Workload input: validates category, count, concurrency, SLO, and seed.
- Workload profile generator: creates reproducible descriptor values.
- Runtime selection: exposes baseline, machine-learning, and evidence strategies.
- Container runtime: local Iris inference.
- Serverless runtime: Modal SDK invocation.
- Benchmark engine: runs identical request profiles, records individual results, and calculates aggregate metrics.
- Performance analysis: summarizes latency, throughput, failures, and SLO violations.
- Explainability: reports Random Forest feature importance when the artifact is loaded.
- Persistence: appends experiments to `experiment_results/v2_experiments.json`.

## Separation of concerns

A recommendation is never represented as execution. The benchmark response explicitly separates `selection_strategy` from runtime request results. The Phase 7F policy remains recommendation-only.

## Measurement limitations

Container and serverless measurements have different scopes. Serverless measurements include SDK, network, queueing, and provider overhead. No hardware equivalence or cold-start classification is claimed.
