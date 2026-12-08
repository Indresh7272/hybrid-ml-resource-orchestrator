from __future__ import annotations

import random
from typing import Literal

from pydantic import BaseModel, Field


WorkloadCategory = Literal["bursty", "steady", "sustained", "batch"]


class WorkloadProfileRequest(BaseModel):
    category: WorkloadCategory = "steady"
    request_count: int = Field(default=20, ge=1, le=10000)
    concurrency: int = Field(default=1, ge=1, le=100)
    seed: int = Field(default=42, ge=0, le=2147483647)
    slo_threshold_ms: float = Field(default=500.0, gt=0, le=60000)


PROFILES = {
    "bursty": {
        "request_rate_per_min": 80.0,
        "predicted_rate_per_min": 100.0,
        "cpu_utilization_pct": 15.0,
        "memory_utilization_pct": 30.0,
        "p95_latency_ms": 120.0,
        "cold_start_rate_pct": 2.0,
    },
    "steady": {
        "request_rate_per_min": 250.0,
        "predicted_rate_per_min": 300.0,
        "cpu_utilization_pct": 35.0,
        "memory_utilization_pct": 45.0,
        "p95_latency_ms": 180.0,
        "cold_start_rate_pct": 1.0,
    },
    "sustained": {
        "request_rate_per_min": 900.0,
        "predicted_rate_per_min": 1500.0,
        "cpu_utilization_pct": 82.0,
        "memory_utilization_pct": 75.0,
        "p95_latency_ms": 450.0,
        "cold_start_rate_pct": 1.0,
    },
    "batch": {
        "request_rate_per_min": 1200.0,
        "predicted_rate_per_min": 1600.0,
        "cpu_utilization_pct": 90.0,
        "memory_utilization_pct": 85.0,
        "p95_latency_ms": 650.0,
        "cold_start_rate_pct": 0.0,
    },
}


def generate_workload(request: WorkloadProfileRequest) -> dict:
    rng = random.Random(request.seed)
    base = PROFILES[request.category]
    variation = 0.98 + (rng.random() * 0.04)
    workload = {
        key: round(value * variation, 3)
        for key, value in base.items()
    }
    workload["workload_type"] = request.category
    return {
        "category": request.category,
        "seed": request.seed,
        "request_count": request.request_count,
        "concurrency": request.concurrency,
        "slo_threshold_ms": request.slo_threshold_ms,
        "workload": workload,
        "descriptor_note": (
            "These are simulated workload descriptors. This module does not "
            "generate CPU or memory stress."
        ),
    }
