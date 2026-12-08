from app.schemas import V2BenchmarkRequest, WorkloadState
from app.v2_workload import WorkloadProfileRequest, generate_workload
from app.v2_experiments import percentile, summarize_requests
from app.orchestrator import choose_runtime
from fastapi import HTTPException
import app.main as app_main


def test_workload_reproducibility():
    request = WorkloadProfileRequest(category="steady", request_count=12, concurrency=3, seed=99)
    first = generate_workload(request)
    second = generate_workload(request)
    assert first == second
    assert first["workload"]["workload_type"] == "steady"
    assert first["concurrency"] == 3
    assert first["request_count"] == 12


def test_percentile_and_summary():
    assert percentile([10.0, 20.0, 30.0, 40.0], 95) == 40.0
    rows = [
        {"success": True, "latency_ms": 100.0, "sla_violation": False, "started_at_monotonic": 1.0, "completed_at_monotonic": 1.2},
        {"success": True, "latency_ms": 300.0, "sla_violation": True, "started_at_monotonic": 1.1, "completed_at_monotonic": 1.4},
        {"success": False, "latency_ms": 600.0, "sla_violation": True, "started_at_monotonic": 1.2, "completed_at_monotonic": 1.5},
    ]
    summary = summarize_requests(rows)
    assert summary["request_count"] == 3
    assert summary["successful_requests"] == 2
    assert summary["failed_requests"] == 1
    assert summary["mean_latency_ms"] == 200.0
    assert summary["median_latency_ms"] == 200.0
    assert summary["p95_latency_ms"] == 300.0
    assert summary["slo_violation_count"] == 2


def test_baseline_strategy_and_request_validation():
    state = WorkloadState(
        request_rate_per_min=250,
        predicted_rate_per_min=300,
        cpu_utilization_pct=35,
        memory_utilization_pct=45,
        p95_latency_ms=180,
        cold_start_rate_pct=1,
        workload_type="steady",
    )
    decision = choose_runtime(state)
    assert decision["selected_runtime"] in {"container", "serverless"}
    request = V2BenchmarkRequest(request_count=5, concurrency=2, repetitions=2)
    assert request.request_count == 5
    assert request.repetitions == 2


def test_benchmark_key_validation():
    original_key = app_main.BENCHMARK_API_KEY
    original_executor = app_main.execute_runtime_benchmark
    request = V2BenchmarkRequest(
        workload_category="steady",
        request_count=1,
        concurrency=1,
        repetitions=1,
        seed=42,
        slo_threshold_ms=500,
        strategy="baseline",
    )
    try:
        app_main.BENCHMARK_API_KEY = ""
        try:
            app_main.benchmark_v2(request, None)
            raise AssertionError("Missing server key should disable benchmarks")
        except HTTPException as exc:
            assert exc.status_code == 503

        app_main.BENCHMARK_API_KEY = "test-key"
        for supplied_key in (None, "wrong-key"):
            try:
                app_main.benchmark_v2(request, supplied_key)
                raise AssertionError("Missing or incorrect key should be rejected")
            except HTTPException as exc:
                assert exc.status_code == 401

        app_main.execute_runtime_benchmark = lambda **kwargs: {
            "experiment_id": "auth-test",
            "status": "completed",
        }
        result = app_main.benchmark_v2(request, "test-key")
        assert result["experiment_id"] == "auth-test"
    finally:
        app_main.BENCHMARK_API_KEY = original_key
        app_main.execute_runtime_benchmark = original_executor


def test_sensitive_routes_require_benchmark_key():
    original_key = app_main.BENCHMARK_API_KEY
    try:
        app_main.BENCHMARK_API_KEY = ""
        protected_calls = (
            lambda: app_main.metrics(),
            lambda: app_main.metrics_reset(),
            lambda: app_main.experiments_v2(),
            lambda: app_main.experiment_v2("missing"),
            lambda: app_main.export_v2("missing", "json"),
        )
        for call in protected_calls:
            try:
                call()
                raise AssertionError("Missing server key should protect sensitive routes")
            except HTTPException as exc:
                assert exc.status_code == 503
    finally:
        app_main.BENCHMARK_API_KEY = original_key


if __name__ == "__main__":
    test_workload_reproducibility()
    test_percentile_and_summary()
    test_baseline_strategy_and_request_validation()
    test_benchmark_key_validation()
    test_sensitive_routes_require_benchmark_key()
    print("V2 local unit checks passed.")
