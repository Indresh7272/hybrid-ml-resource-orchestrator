# V2 Benchmarking Guide

## Start the API

Set `BENCHMARK_API_KEY` in the server environment before starting the API. Use a high-entropy value and do not commit it:

```powershell
$env:BENCHMARK_API_KEY = "<your-local-benchmark-key>"
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/dashboard`.
Enter the same key in the dashboard's password field when running a benchmark. The dashboard sends it in the `X-Benchmark-Key` header and does not save it.

## Run through the API

```powershell
$body = @{
  workload_category = "steady"
  request_count = 10
  concurrency = 1
  repetitions = 1
  seed = 42
  slo_threshold_ms = 500
  strategy = "baseline"
} | ConvertTo-Json

$headers = @{ "X-Benchmark-Key" = $env:BENCHMARK_API_KEY }
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v2/benchmark" -Method Post -ContentType "application/json" -Headers $headers -Body $body
```

The endpoint returns `503` if the server key is not configured and `401` if the supplied key is missing or incorrect.

## Outputs

The benchmark response includes experiment ID, configuration, recommendation, per-runtime aggregate metrics, and individual request records.

History:

`GET /api/v2/experiments`

Export:

`GET /api/v2/experiments/{id}/export/json`

`GET /api/v2/experiments/{id}/export/csv`

## Methodology

- `request_count_per_runtime` requests are issued for each runtime.
- `repetitions` creates separate repeated runs.
- `concurrency` controls the benchmark thread pool.
- Sequential runs use one worker.
- Success is an inference call with no exception.
- Mean and median/P95 use successful-request latencies.
- SLO violations use successful and failed measured elapsed times consistently.
- Throughput uses successful requests divided by the observed runtime window.
- Failures are retained and reported separately.
- The first request is not classified as a cold start without evidence.
