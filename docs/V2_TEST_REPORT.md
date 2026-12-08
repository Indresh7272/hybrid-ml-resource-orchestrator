# V2 Test Report

Run the smallest available validation commands from the repository root:

```powershell
python -m compileall .\app
python test_v2.py
python test_phase7_policy.py
python test_phase7f_policy.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use `curl.exe` or the `/docs` page for live endpoint checks.

## Coverage

The focused V2 test script covers deterministic workload generation, percentile and benchmark-summary calculations, baseline recommendation shape, input validation, and benchmark-key rejection/acceptance. Experiment persistence, export, and model information were also exercised through local API smoke checks.

## Actual local validation

- `python -m compileall .\app`: passed.
- `python test_v2.py`: passed.
- `python test_phase7_policy.py`: passed.
- `python test_phase7f_policy.py`: passed, 8 scenarios.
- FastAPI health endpoint: passed.
- `/dashboard`: returned HTML.
- `/api/v2/workloads`: passed.
- `/api/v2/recommend`: passed.
- `/api/v2/model`: passed and reported the present synthetic-proxy artifact.
- `/api/v2/benchmark`: passed as a local API smoke benchmark. Container and serverless outcomes were measured and persisted, but are local-run observations rather than evidence for a general production claim.
- `/api/v2/experiments`: passed.
- Benchmark authorization: missing server key disables the endpoint (503); missing or incorrect supplied keys are rejected (401); a valid key reaches the benchmark handler.

## External-service coverage

Live Render and Modal benchmarks are not executed unless credentials and network access are explicitly available. Unavailable external calls are treated as failed requests and must not be described as real successful cloud measurements.
