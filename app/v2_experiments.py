from __future__ import annotations

import csv
import json
import statistics
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Callable, Literal


EXP_DIR = Path("experiment_results")
EXP_FILE = EXP_DIR / "v2_experiments.json"
_lock = threading.Lock()


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round((p / 100.0) * (len(ordered) - 1))))
    return round(ordered[index], 3)


def summarize_requests(request_rows: list[dict], elapsed_seconds: float | None = None) -> dict:
    successful = [row for row in request_rows if row["success"]]
    latencies = [row["latency_ms"] for row in successful]
    failed = len(request_rows) - len(successful)
    violations = sum(bool(row["sla_violation"]) for row in request_rows)
    if elapsed_seconds is None:
        start_times = [row["started_at_monotonic"] for row in request_rows if "started_at_monotonic" in row]
        end_times = [row["completed_at_monotonic"] for row in request_rows if "completed_at_monotonic" in row]
        elapsed = max(end_times) - min(start_times) if start_times and end_times else sum(row["latency_ms"] for row in request_rows) / 1000.0
    else:
        elapsed = elapsed_seconds
    window_seconds = max(elapsed, 0.001)
    throughput = round(len(successful) / window_seconds, 3)
    return {
        "request_count": len(request_rows),
        "successful_requests": len(successful),
        "failed_requests": failed,
        "mean_latency_ms": round(statistics.fmean(latencies), 3) if latencies else None,
        "median_latency_ms": round(statistics.median(latencies), 3) if latencies else None,
        "p95_latency_ms": percentile(latencies, 95),
        "throughput_requests_per_second": throughput,
        "slo_violation_count": violations,
        "slo_violation_pct": round(100 * violations / len(request_rows), 3) if request_rows else 0.0,
    }


def execute_runtime_benchmark(
    *,
    workload_config: dict,
    runtimes: list[str],
    request_count: int,
    concurrency: int,
    repetitions: int,
    slo_threshold_ms: float,
    recommendation: dict,
    executor: Callable[[str], dict],
) -> dict:
    experiment_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()
    rows: list[dict] = []

    def execute_one(runtime: Literal["container", "serverless"], index: int, repetition: int) -> dict:
        started = perf_counter()
        try:
            result = executor(runtime)
            success = True
            error = None
        except Exception as exc:
            result = {}
            success = False
            error = type(exc).__name__
        latency = round((perf_counter() - started) * 1000.0, 3)
        completed = perf_counter()
        return {
            "request_index": index,
            "repetition": repetition,
            "runtime": runtime,
            "latency_ms": latency,
            "success": success,
            "sla_violation": latency > slo_threshold_ms,
            "error": error,
            "prediction": result,
            "started_at_monotonic": started,
            "completed_at_monotonic": completed,
        }

    per_runtime_count = request_count
    for repetition in range(1, repetitions + 1):
        jobs: list[tuple[str, int, int]] = [
            (runtime, index, repetition)
            for runtime in runtimes
            for index in range(1, per_runtime_count + 1)
        ]
        if concurrency > 1:
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                futures = [
                    pool.submit(execute_one, runtime, index, repetition)
                    for runtime, index, repetition in jobs
                ]
                rows.extend(future.result() for future in as_completed(futures))
        else:
            rows.extend(execute_one(runtime, index, repetition) for runtime, index, repetition in jobs)

    runtimes_summary = {}
    for runtime in runtimes:
        runtime_rows = [row for row in rows if row["runtime"] == runtime]
        runtimes_summary[runtime] = summarize_requests(runtime_rows)

    experiment = {
        "experiment_id": experiment_id,
        "timestamp_utc": timestamp,
        "workload": workload_config,
        "runtime_configuration": {"runtimes": runtimes, "concurrency": concurrency},
        "selection_strategy": recommendation,
        "request_count_per_runtime": request_count,
        "repetitions": repetitions,
        "slo_threshold_ms": slo_threshold_ms,
        "status": "completed",
        "results": runtimes_summary,
        "requests": rows,
    }
    save_experiment(experiment)
    return experiment


def save_experiment(experiment: dict) -> None:
    EXP_DIR.mkdir(parents=True, exist_ok=True)
    with _lock:
        experiments = load_experiments()
        experiments.append(experiment)
        EXP_FILE.write_text(json.dumps(experiments, indent=2), encoding="utf-8")


def load_experiments() -> list[dict]:
    if not EXP_FILE.exists():
        return []
    try:
        parsed = json.loads(EXP_FILE.read_text(encoding="utf-8"))
        experiments = parsed if isinstance(parsed, list) else []
        for experiment in experiments:
            for row in experiment.get("requests", []):
                error = row.get("error")
                if error:
                    row["error"] = str(error).split(":", 1)[0]
        return experiments
    except json.JSONDecodeError:
        return []


def export_experiment(experiment_id: str, format: Literal["json", "csv"]) -> tuple[Path, str]:
    experiment = next(
        (item for item in load_experiments() if item["experiment_id"] == experiment_id),
        None,
    )
    if experiment is None:
        raise KeyError(experiment_id)
    EXP_DIR.mkdir(parents=True, exist_ok=True)
    if format == "json":
        path = EXP_DIR / f"{experiment_id}.json"
        path.write_text(json.dumps(experiment, indent=2), encoding="utf-8")
        media_type = "application/json"
    else:
        path = EXP_DIR / f"{experiment_id}.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "experiment_id", "timestamp_utc", "runtime", "request_index",
                "repetition", "latency_ms", "success", "sla_violation", "error",
            ])
            writer.writeheader()
            for row in experiment["requests"]:
                writer.writerow({
                    "experiment_id": experiment_id,
                    "timestamp_utc": experiment["timestamp_utc"],
                    "runtime": row["runtime"],
                    "request_index": row["request_index"],
                    "repetition": row["repetition"],
                    "latency_ms": row["latency_ms"],
                    "success": row["success"],
                    "sla_violation": row["sla_violation"],
                    "error": row["error"],
                })
        media_type = "text/csv"
    return path, media_type
