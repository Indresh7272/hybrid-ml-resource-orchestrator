
import os
import modal
import secrets

from functools import lru_cache
from time import perf_counter

from fastapi import FastAPI, HTTPException, Header

from app.schemas import (
    WorkloadState,
    PredictionInput,
    HybridInferenceRequest,
    BenchmarkInferenceRequest
)

from app.orchestrator import choose_runtime, _get_model
from app.model_service import predict_iris
from app.metrics import record, record_actual, snapshot, reset
from app.phase7_policy import choose_measured_runtime
from app.phase7f_policy import Phase7FRequest, choose_phase7f_runtime
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.openapi.docs import get_swagger_ui_html
from app.schemas import V2BenchmarkRequest
from app.v2_workload import WorkloadProfileRequest, generate_workload, PROFILES
from app.v2_experiments import execute_runtime_benchmark, load_experiments, export_experiment
# --------------------------------------------------
# FastAPI application
# --------------------------------------------------

app = FastAPI(
    title="Hybrid ML Resource Orchestrator",
    description="Hybrid serverless and containerized ML orchestration",
    version="2.0.0",
    docs_url=None,
)


# --------------------------------------------------
# Existing prototype simulation values
# --------------------------------------------------

SERVERLESS_COST_UNITS = 1.0
CONTAINER_COST_UNITS = 0.35

SERVERLESS_COLD_START_MS = 250.0
CONTAINER_BASE_LATENCY_MS = 35.0

EXAMPLE_SLO_MS = 500.0


# --------------------------------------------------
# Actual hybrid execution configuration
# --------------------------------------------------

ACTUAL_SLO_MS = 500.0
BENCHMARK_API_KEY = os.getenv("BENCHMARK_API_KEY", "")

MODAL_APP_NAME = "hybrid-ml-serverless-inference"
MODAL_FUNCTION_NAME = "predict_iris_remote"

MODAL_ENVIRONMENT = os.getenv(
    "MODAL_ENVIRONMENT",
    "main",
)


# --------------------------------------------------
# Modal SDK connection
# --------------------------------------------------

@lru_cache(maxsize=1)
def get_modal_function():
    """
    Retrieve the deployed Modal function.

    The Modal SDK authenticates using the configured
    Modal credentials.
    """

    return modal.Function.from_name(
        MODAL_APP_NAME,
        MODAL_FUNCTION_NAME,
        environment_name=MODAL_ENVIRONMENT,
    )


def call_modal_inference(payload: PredictionInput) -> dict:
    """
    Execute Iris inference remotely through Modal SDK.
    """

    modal_function = get_modal_function()

    prediction_result = modal_function.remote(
        payload.sepal_length,
        payload.sepal_width,
        payload.petal_length,
        payload.petal_width,
    )

    return prediction_result


def verify_benchmark_key(supplied_key: str | None) -> None:
    if not BENCHMARK_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Benchmark endpoint is disabled. Configure BENCHMARK_API_KEY.",
        )
    if not supplied_key or not secrets.compare_digest(supplied_key, BENCHMARK_API_KEY):
        raise HTTPException(
            status_code=401,
            detail="Invalid benchmark API key.",
        )


# --------------------------------------------------
# Health endpoint
# --------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def homepage():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Hybrid ML Resource Orchestrator</title>
        <style>
            * { box-sizing: border-box; }

            body {
                margin: 0;
                font-family: Arial, sans-serif;
                background: #f4f8fb;
                color: #14354d;
            }

            nav {
                background: #14354d;
                color: white;
                padding: 22px 8%;
                display: flex;
                justify-content: space-between;
                align-items: center;
                flex-wrap: wrap;
                gap: 16px;
            }

            nav a {
                color: white;
                text-decoration: none;
                margin-left: 22px;
                font-size: 14px;
            }

            .hero {
                max-width: 1100px;
                margin: 75px auto 45px;
                padding: 20px;
                text-align: center;
            }

            .tag {
                color: #159d91;
                font-weight: bold;
                letter-spacing: 2px;
                font-size: 12px;
            }

            h1 {
                font-size: clamp(32px, 5vw, 52px);
                line-height: 1.15;
                max-width: 850px;
                margin: 20px auto;
            }

            .description {
                color: #647786;
                max-width: 700px;
                margin: 0 auto;
                line-height: 1.8;
            }

            .button {
                display: inline-block;
                padding: 14px 25px;
                margin: 25px 8px 0;
                border-radius: 8px;
                background: #159d91;
                color: white;
                text-decoration: none;
                font-weight: bold;
            }

            .secondary {
                background: #14354d;
            }

            .cards {
                max-width: 1050px;
                margin: 45px auto;
                padding: 20px;
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
                gap: 20px;
            }

            .card {
                padding: 28px;
                background: white;
                border: 1px solid #d8e2e9;
                border-radius: 12px;
            }

            .card p {
                color: #647786;
                line-height: 1.6;
                font-size: 14px;
            }

            footer {
                text-align: center;
                padding: 30px;
                color: #647786;
                border-top: 1px solid #d8e2e9;
                font-size: 13px;
            }
        </style>
    </head>
    <body>

        <nav>
            <strong>HYBRID ML ORCHESTRATOR</strong>
            <div>
                <a href="/">Home</a>
                <a href="/dashboard">Dashboard</a>
                <a href="/docs">API Docs</a>
                <a href="/redoc">ReDoc</a>
                <a href="/health">Health</a>
            </div>
        </nav>

        <section class="hero">
            <div class="tag">CLOUD + ARTIFICIAL INTELLIGENCE</div>

            <h1>
                Smarter ML Inference Through
                Hybrid Cloud Orchestration
            </h1>

            <p class="description">
                A workload-aware orchestration prototype that
                evaluates containerized and serverless machine
                learning execution through ML-driven, empirical
                and adaptive runtime recommendations.
            </p>

            <a class="button" href="/docs">
                Explore API Documentation
            </a>

            <a class="button secondary" href="/health">
                Check API Health
            </a>
        </section>

        <section class="cards">
            <div class="card">
                <h3>Container Inference</h3>
                <p>Local ML inference hosted through the Render container.</p>
            </div>

            <div class="card">
                <h3>Serverless Inference</h3>
                <p>Remote machine learning execution using Modal.</p>
            </div>

            <div class="card">
                <h3>ML Orchestration</h3>
                <p>Random Forest-based workload runtime recommendations.</p>
            </div>

            <div class="card">
                <h3>Adaptive Policies</h3>
                <p>Compare balanced, latency/SLO and throughput objectives.</p>
            </div>
        </section>

        <footer>
            M.Tech CSE — AI & ML | Hybrid ML Resource Orchestrator
            <br><br>
            Research Prototype — Render + Modal
        </footer>

    </body>
    </html>
    """

# --------------------------------------------------
# Health check endpoint
# --------------------------------------------------

@app.get("/health")
def health():
    return {
        "status": "ok",
        "phase": "version 2",
        "version": "2.0.0",
        "runtime_options": ["container", "serverless"],
        "selection_strategies": ["baseline", "machine_learning", "evidence"],
        "modal_integration_configured": bool(os.getenv("MODAL_TOKEN_ID") or os.getenv("MODAL_TOKEN_SECRET")),
    }


@app.get("/docs", include_in_schema=False, response_class=HTMLResponse)
def custom_swagger_ui():
    swagger_response = get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
    )
    html = swagger_response.body.decode("utf-8")
    dashboard_link = """
    <div style="padding: 10px 24px; background: #14354d; text-align: right;">
      <a href="/dashboard" style="color: white; font: bold 14px Arial, sans-serif; text-decoration: none;">
        Open Dashboard
      </a>
    </div>
    """
    html = html.replace("<body>", f"<body>{dashboard_link}", 1)
    return HTMLResponse(content=html)

# --------------------------------------------------
# Direct container prediction endpoint
# --------------------------------------------------

@app.post("/predict")
def predict(payload: PredictionInput):

    result = predict_iris([
        payload.sepal_length,
        payload.sepal_width,
        payload.petal_length,
        payload.petal_width,
    ])

    return {
        "service": "sample_iris_classifier",
        "runtime": "container",
        **result,
    }


# --------------------------------------------------
# Original prototype orchestration endpoint
# --------------------------------------------------

@app.post("/orchestrate")
def orchestrate(state: WorkloadState):
    """
    Original prototype endpoint.

    Preserves the simulated runtime comparison.
    """

    decision = choose_runtime(state)

    start = perf_counter()

    if decision["selected_runtime"] == "serverless":

        simulated_latency = (
            70.0
            + SERVERLESS_COLD_START_MS
            * state.cold_start_rate_pct / 100.0
        )

        cost_units = SERVERLESS_COST_UNITS
        runtime_key = "serverless"

    else:

        simulated_latency = (
            CONTAINER_BASE_LATENCY_MS
            + max(
                0.0,
                state.cpu_utilization_pct - 60.0
            ) * 3.0
        )

        cost_units = CONTAINER_COST_UNITS
        runtime_key = "container"

    api_latency_ms = round(
        (perf_counter() - start) * 1000.0,
        3,
    )

    sla_violation = (
        simulated_latency > EXAMPLE_SLO_MS
        or state.p95_latency_ms > EXAMPLE_SLO_MS
    )

    record(
        runtime_key,
        simulated_latency,
        cost_units,
        sla_violation,
    )

    return {
        **decision,

        "simulated_latency_ms": round(
            simulated_latency,
            2,
        ),

        "orchestration_api_latency_ms": api_latency_ms,

        "simulated_cost_units": cost_units,

        "example_slo_ms": EXAMPLE_SLO_MS,

        "simulated_sla_violation": sla_violation,

        "warning": (
            "Latency and cost are synthetic simulation values, "
            "not real cloud measurements."
        ),
    }


# --------------------------------------------------
# New hybrid inference orchestration endpoint
# --------------------------------------------------

@app.post("/orchestrate/predict")
def orchestrate_predict(payload: HybridInferenceRequest):
    """
    Select the execution runtime using Random Forest.

    Container:
        Execute Iris inference directly inside Render.

    Serverless:
        Invoke the deployed Modal function through
        the authenticated Modal Python SDK.

    Record actual execution latency and request metrics.
    """

    # Step 1: Select runtime using the trained policy
    decision = choose_runtime(payload.workload)

    runtime = decision["selected_runtime"]

    # Step 2: Start measuring execution latency
    start = perf_counter()

    try:

        # ------------------------------------------
        # Container execution on Render
        # ------------------------------------------

        if runtime == "container":

            features = [
                payload.prediction.sepal_length,
                payload.prediction.sepal_width,
                payload.prediction.petal_length,
                payload.prediction.petal_width,
            ]

            prediction_result = predict_iris(features)

        # ------------------------------------------
        # Serverless execution on Modal
        # ------------------------------------------

        elif runtime == "serverless":

            prediction_result = call_modal_inference(
                payload.prediction
            )

        else:

            raise RuntimeError(
                f"Unsupported runtime selected: {runtime}"
            )

        # ------------------------------------------
        # Step 3: Calculate measured latency
        # ------------------------------------------

        execution_latency_ms = round(
            (perf_counter() - start) * 1000.0,
            3,
        )

        # ------------------------------------------
        # Step 4: Record successful execution
        # ------------------------------------------

        sla_violation = (
            execution_latency_ms > ACTUAL_SLO_MS
        )

        record_actual(
            runtime=runtime,
            latency_ms=execution_latency_ms,
            success=True,
            sla_violation=sla_violation,
        )

        # ------------------------------------------
        # Step 5: Return execution result
        # ------------------------------------------

        return {
            **decision,

            "execution": {
                "status": "success",

                "runtime": runtime,

                "measured_latency_ms": execution_latency_ms,

                "actual_slo_ms": ACTUAL_SLO_MS,

                "sla_violation": sla_violation,

                "prediction": prediction_result,
            },

            "measurement_note": (
                "Container latency measures inference execution "
                "inside the Render service. Serverless latency "
                "includes the remote Modal invocation, network "
                "overhead, and any startup or queueing delay. "
                "These scopes should be considered during "
                "performance comparison."
            ),
        }

    # ----------------------------------------------
    # Handle explicitly raised FastAPI errors
    # ----------------------------------------------

    except HTTPException:

        execution_latency_ms = round(
            (perf_counter() - start) * 1000.0,
            3,
        )

        record_actual(
            runtime=runtime,
            latency_ms=execution_latency_ms,
            success=False,
            sla_violation=False,
        )

        raise

    # ----------------------------------------------
    # Handle Modal SDK and other execution failures
    # ----------------------------------------------

    except Exception as exc:

        execution_latency_ms = round(
            (perf_counter() - start) * 1000.0,
            3,
        )

        record_actual(
            runtime=runtime,
            latency_ms=execution_latency_ms,
            success=False,
            sla_violation=False,
        )

        raise HTTPException(
            status_code=502,
            detail=f"Hybrid inference execution failed: {exc}",
        ) from exc


# --------------------------------------------------
# Metrics endpoint
# --------------------------------------------------

@app.get("/metrics")
def metrics(
    x_benchmark_key: str | None = Header(default=None),
):
    verify_benchmark_key(x_benchmark_key)
    return snapshot()


# --------------------------------------------------
# Metrics reset endpoint
# --------------------------------------------------

@app.post("/metrics/reset")
def metrics_reset(
    x_benchmark_key: str | None = Header(default=None),
):
    verify_benchmark_key(x_benchmark_key)
    reset()

    return {
        "status": "metrics reset"
    }

@app.post("/benchmark/predict")
def benchmark_predict(
    payload: BenchmarkInferenceRequest,
    x_benchmark_key: str | None = Header(default=None)
):
    verify_benchmark_key(x_benchmark_key)

    # Get the ML model's recommendation separately from the forced runtime.
    recommendation = choose_runtime(payload.workload)
    runtime = payload.execution_runtime

    start_time = perf_counter()

    try:
        features = [
            payload.prediction.sepal_length,
            payload.prediction.sepal_width,
            payload.prediction.petal_length,
            payload.prediction.petal_width
        ]

        # Execute on the specifically requested runtime.
        if runtime == "container":
            prediction_result = predict_iris(features)
        else:
            prediction_result = call_modal_inference(payload.prediction)

        measured_latency = (perf_counter() - start_time) * 1000
        sla_violation = measured_latency > ACTUAL_SLO_MS

        record_actual(
            runtime,
            measured_latency,
            success=True,
            sla_violation=sla_violation
        )

        return {
            "benchmark_mode": "forced_runtime",
            "recommended_runtime": recommendation.get("selected_runtime"),
            "recommended_policy": recommendation.get("policy"),
            "recommendation_confidence": recommendation.get("model_confidence"),
            "execution": {
                "status": "success",
                "runtime": runtime,
                "measured_latency_ms": round(measured_latency, 3),
                "actual_slo_ms": ACTUAL_SLO_MS,
                "sla_violation": sla_violation,
                "prediction": prediction_result
            },
            "measurement_note": (
                "Latency is measured on the Render API server. "
                "Container execution uses local inference in Render, "
                "while serverless execution includes the remote Modal SDK invocation."
            )
        }

    except Exception as exc:
        measured_latency = (perf_counter() - start_time) * 1000

        record_actual(
            runtime,
            measured_latency,
            success=False,
            sla_violation=measured_latency > ACTUAL_SLO_MS
        )

        raise HTTPException(
            status_code=502,
            detail=f"{runtime} inference failed: {type(exc).__name__}"
        ) from exc

@app.post("/orchestrate/compare")
def orchestrate_compare(state: WorkloadState):

    # Original Random Forest recommendation
    random_forest_decision = choose_runtime(state)

    # New Phase 7 empirical recommendation
    measured_decision = choose_measured_runtime(state)

    return {
        "comparison_mode": "policy_recommendations_only",
        "workload_type": state.workload_type,

        "random_forest_policy": random_forest_decision,

        "phase7_empirical_policy": measured_decision,

        "recommendations_agree": (
            random_forest_decision.get("selected_runtime")
            == measured_decision.get("selected_runtime")
        ),

        "execution_performed": False,

        "note": (
            "This endpoint compares policy recommendations only. "
            "It does not execute inference or change the existing "
            "/orchestrate/predict route."
        )
    }

@app.post("/orchestrate/adaptive")
def orchestrate_adaptive(payload: Phase7FRequest):

    # Original Random Forest recommendation
    random_forest_decision = choose_runtime(payload.workload)

    # Phase 7 empirical recommendation
    empirical_decision = choose_measured_runtime(payload.workload)

    # New Phase 7F adaptive recommendation
    adaptive_decision = choose_phase7f_runtime(payload)

    return {
        "comparison_mode": "recommendation_only",

        "random_forest_policy": random_forest_decision,

        "phase7_empirical_policy": empirical_decision,

        "phase7f_adaptive_policy": adaptive_decision,

        "recommendations": {
            "random_forest": random_forest_decision.get("selected_runtime"),
            "phase7_empirical": empirical_decision.get("selected_runtime"),
            "phase7f_adaptive": adaptive_decision.get("selected_runtime")
        },

        "execution_performed": False
    }


# --------------------------------------------------
# Version 2 API and dashboard
# --------------------------------------------------

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Hybrid ML Orchestrator - V2</title>
  <style>
    :root{--navy:#14354d;--teal:#159d91;--bg:#f4f8fb;--line:#d8e2e9}
    *{box-sizing:border-box}body{margin:0;font:14px/1.5 Arial,sans-serif;color:#14354d;background:var(--bg)}
    nav{background:var(--navy);color:white;padding:16px 6%;display:flex;justify-content:space-between}
    nav a{color:white;text-decoration:none}.shell{max-width:1180px;margin:auto;padding:28px}
    .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}
    .panel{background:white;border:1px solid var(--line);border-radius:10px;padding:18px;margin-bottom:16px}
    label{display:block;font-weight:bold;margin-top:10px}select,input{width:100%;padding:9px;margin-top:5px;border:1px solid #bccbd6;border-radius:6px}
    button{border:0;border-radius:6px;padding:10px 14px;background:var(--teal);color:white;font-weight:bold;cursor:pointer;margin-top:14px}
    button:disabled{opacity:.55}.metric{font-size:24px;font-weight:bold}.muted{color:#647786}
    table{width:100%;border-collapse:collapse}th,td{padding:8px;border-bottom:1px solid var(--line);text-align:left}
    #status{min-height:22px}.error{color:#a12626}.chart{height:22px;background:#dfeaed;border-radius:5px;overflow:hidden}.bar{height:100%;background:var(--teal)}
  </style>
</head>
<body>
<nav><strong>HYBRID ML ORCHESTRATOR V2</strong><a href="/docs">API Documentation</a></nav>
<main class="shell">
  <section class="panel"><h1>Overview</h1><p class="muted">Controlled workload profiling, runtime recommendations, benchmark execution and reproducible experiment exports.</p>
    <div class="grid" id="overview"></div>
  </section>
  <section class="panel">
    <h2>Workload and benchmark</h2>
    <div class="grid">
      <div><label>Workload category<select id="category"><option>bursty</option><option selected>steady</option><option>sustained</option><option>batch</option></select></label></div>
      <div><label>Requests per runtime<input id="requests" type="number" value="10" min="1" max="1000"></label></div>
      <div><label>Concurrency<input id="concurrency" type="number" value="1" min="1" max="100"></label></div>
      <div><label>Repetitions<input id="repetitions" type="number" value="1" min="1" max="20"></label></div>
      <div><label>SLO threshold (ms)<input id="slo" type="number" value="500" min="1"></label></div>
      <div><label>Selection strategy<select id="strategy"><option value="baseline">Baseline</option><option value="machine_learning">Machine learning</option><option value="evidence">Evidence</option></select></label></div>
      <div><label>Benchmark API key<input id="benchmark-key" type="password" autocomplete="off" placeholder="Required; not saved"></label></div>
    </div>
    <button id="run">Generate workload and run benchmark</button>
    <p id="status" class="muted"></p>
  </section>
  <section class="panel"><h2>Runtime recommendation</h2><div id="recommendation" class="muted">No recommendation generated.</div></section>
  <section class="panel"><h2>Benchmark results</h2><div id="results" class="muted">No completed benchmark.</div></section>
  <section class="panel"><h2>Experiment history</h2><div id="history" class="muted">Loading...</div></section>
</main>
<script>
const $=s=>document.querySelector(s);
async function loadOverview(){
 const h=await (await fetch('/health')).json();
 $('#overview').innerHTML=`<div><span class="muted">System status</span><div class="metric">${h.status}</div></div>
 <div><span class="muted">Runtime options</span><div class="metric">2</div></div>
 <div><span class="muted">Selection strategies</span><div class="metric">3</div></div>
 <div><span class="muted">API version</span><div class="metric">2.0</div></div>`;
}
async function loadHistory(){
 const key=$('#benchmark-key').value.trim();
 const response=await fetch('/api/v2/experiments',{headers:key?{'X-Benchmark-Key':key}:{}})
 if(!response.ok){
  $('#history').textContent='Enter the benchmark API key to view experiment history.';
  return;
 }
 const data=await response.json();
 if(!data.experiments.length){$('#history').textContent='No saved experiments.';return;}
 $('#history').innerHTML='<table><thead><tr><th>ID</th><th>Timestamp</th><th>Category</th><th>Status</th><th>Export</th></tr></thead><tbody>'+data.experiments.slice(-10).reverse().map(e=>`<tr><td>${e.experiment_id.slice(0,8)}</td><td>${new Date(e.timestamp_utc).toLocaleString()}</td><td>${e.workload.category}</td><td>${e.status}</td><td><button type="button" onclick="downloadExperiment('${e.experiment_id}','json')">JSON</button> | <button type="button" onclick="downloadExperiment('${e.experiment_id}','csv')">CSV</button></td></tr>`).join('')+'</tbody></table>';
}
async function downloadExperiment(experimentId,format){
 const key=$('#benchmark-key').value.trim();
 const response=await fetch(`/api/v2/experiments/${experimentId}/export/${format}`,{headers:key?{'X-Benchmark-Key':key}:{}})
 if(!response.ok){$('#status').textContent='Enter the benchmark API key to export this experiment.';$('#status').className='error';return;}
 const blob=await response.blob();
 const url=URL.createObjectURL(blob);
 const link=document.createElement('a');
 link.href=url;link.download=`${experimentId}.${format}`;link.click();
 URL.revokeObjectURL(url);
}
$('#run').onclick=async()=>{
 const button=$('#run');button.disabled=true;$('#status').textContent='Generating workload and running benchmark...';$('#status').className='muted';
 const payload={workload_category:$('#category').value,request_count:+$('#requests').value,concurrency:+$('#concurrency').value,repetitions:+$('#repetitions').value,seed:42,slo_threshold_ms:+$('#slo').value,strategy:$('#strategy').value};
 try{
  const work=await (await fetch('/api/v2/workloads/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({category:payload.workload_category,request_count:payload.request_count,concurrency:payload.concurrency,seed:payload.seed,slo_threshold_ms:payload.slo_threshold_ms})})).json();
  const response=await fetch('/api/v2/benchmark',{method:'POST',headers:{'Content-Type':'application/json','X-Benchmark-Key':$('#benchmark-key').value.trim()},body:JSON.stringify(payload)});
  const data=await response.json();if(!response.ok)throw new Error(data.detail||'Benchmark failed');
  const r=data.selection_strategy;$('#recommendation').innerHTML=`<b>${r.selected_runtime}</b><br><span class="muted">${r.strategy}: ${r.reason}</span><br>Benchmark status: ${data.status}<br><span class="muted">The benchmark executed both runtimes; this recommendation did not route or select the benchmark requests.</span>`;
  $('#results').innerHTML='<table><thead><tr><th>Runtime</th><th>Mean ms</th><th>Median ms</th><th>P95 ms</th><th>Throughput/s</th><th>SLO violations</th><th>Success</th></tr></thead><tbody>'+Object.entries(data.results).map(([name,v])=>`<tr><td>${name}</td><td>${v.mean_latency_ms??'—'}</td><td>${v.median_latency_ms??'—'}</td><td>${v.p95_latency_ms??'—'}</td><td>${v.throughput_requests_per_second}</td><td>${v.slo_violation_count} (${v.slo_violation_pct}%)</td><td>${v.successful_requests}/${v.request_count}</td></tr>`).join('')+'</tbody></table>';
  $('#status').textContent=`Experiment ${data.experiment_id} completed`;
  await loadHistory();
 }catch(e){$('#status').textContent=e.message;$('#status').className='error'}finally{button.disabled=false}
};
loadOverview();loadHistory();
</script>
</body></html>
"""


@app.get("/api/v2/workloads")
def list_workloads():
    return {"profiles": [
        {"category": category, "parameters": values}
        for category, values in PROFILES.items()
    ]}


@app.post("/api/v2/workloads/generate")
def generate_profile(request: WorkloadProfileRequest):
    return generate_workload(request)


@app.post("/api/v2/recommend")
def recommend_v2(payload: V2BenchmarkRequest):
    profile = generate_workload(WorkloadProfileRequest(
        category=payload.workload_category,
        request_count=payload.request_count,
        concurrency=payload.concurrency,
        seed=payload.seed,
        slo_threshold_ms=payload.slo_threshold_ms,
    ))
    from app.schemas import WorkloadState
    state = WorkloadState(**profile["workload"])
    if payload.strategy == "machine_learning":
        decision = choose_runtime(state)
        return {
            "selected_runtime": decision["selected_runtime"],
            "strategy": "machine_learning",
            "reason": decision["explanation"],
            "details": decision,
            "execution_performed": False,
        }
    if payload.strategy == "evidence":
        decision = choose_measured_runtime(state)
        return {
            "selected_runtime": decision["selected_runtime"],
            "strategy": "evidence",
            "reason": "Lowest measured SLO violation rate, then median and P95 latency.",
            "details": decision,
            "execution_performed": False,
        }
    projected_growth = state.predicted_rate_per_min / max(state.request_rate_per_min, 1.0)
    reasons = []
    if state.workload_type in {"sustained", "batch"}:
        reasons.append(f"workload type is {state.workload_type}")
    if state.predicted_rate_per_min >= 600:
        reasons.append("predicted request rate is high")
    if state.cpu_utilization_pct >= 70:
        reasons.append("CPU utilization is high")
    if state.p95_latency_ms >= 400:
        reasons.append("P95 latency is approaching/exceeding the example SLO")
    if projected_growth >= 3:
        reasons.append("predicted demand is growing rapidly")
    selected_runtime = "container" if reasons else "serverless"
    reason = "; ".join(reasons) if reasons else "low/moderate demand; serverless is selected by the transparent baseline"
    decision = {
        "selected_runtime": selected_runtime,
        "policy": "rule_based_baseline",
        "explanation": reason,
        "projected_growth_ratio": round(projected_growth, 3),
    }
    return {
        "selected_runtime": decision["selected_runtime"],
        "strategy": "baseline",
        "reason": reason,
        "details": decision,
        "execution_performed": False,
    }


@app.post("/api/v2/benchmark")
def benchmark_v2(
    payload: V2BenchmarkRequest,
    x_benchmark_key: str | None = Header(default=None),
):
    verify_benchmark_key(x_benchmark_key)
    profile = generate_workload(WorkloadProfileRequest(
        category=payload.workload_category,
        request_count=payload.request_count,
        concurrency=payload.concurrency,
        seed=payload.seed,
        slo_threshold_ms=payload.slo_threshold_ms,
    ))
    recommendation = recommend_v2(payload)
    prediction_payload = PredictionInput(
        sepal_length=5.1,
        sepal_width=3.5,
        petal_length=1.4,
        petal_width=0.2,
    )

    def execute(runtime: str) -> dict:
        if runtime == "container":
            return predict_iris([
                prediction_payload.sepal_length,
                prediction_payload.sepal_width,
                prediction_payload.petal_length,
                prediction_payload.petal_width,
            ])
        return call_modal_inference(prediction_payload)

    experiment = execute_runtime_benchmark(
        workload_config=profile,
        runtimes=["container", "serverless"],
        request_count=payload.request_count,
        concurrency=payload.concurrency,
        repetitions=payload.repetitions,
        slo_threshold_ms=payload.slo_threshold_ms,
        recommendation=recommendation,
        executor=execute,
    )
    experiment["status"] = "completed"
    return experiment


@app.get("/api/v2/experiments")
def experiments_v2(
    x_benchmark_key: str | None = Header(default=None),
):
    verify_benchmark_key(x_benchmark_key)
    return {"experiments": load_experiments(), "count": len(load_experiments())}


@app.get("/api/v2/experiments/{experiment_id}")
def experiment_v2(
    experiment_id: str,
    x_benchmark_key: str | None = Header(default=None),
):
    verify_benchmark_key(x_benchmark_key)
    experiment = next(
        (item for item in load_experiments() if item["experiment_id"] == experiment_id),
        None,
    )
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return experiment


@app.get("/api/v2/experiments/{experiment_id}/export/{format}")
def export_v2(
    experiment_id: str,
    format: str,
    x_benchmark_key: str | None = Header(default=None),
):
    verify_benchmark_key(x_benchmark_key)
    if format not in {"json", "csv"}:
        raise HTTPException(status_code=400, detail="Format must be json or csv")
    try:
        path, media_type = export_experiment(experiment_id, format)
    except KeyError:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return FileResponse(path, media_type=media_type, filename=path.name)


@app.get("/api/v2/model")
def model_v2():
    model = _get_model()
    if model is None:
        return {
            "artifact_available": False,
            "model": None,
            "feature_importance": [],
            "note": "No runtime_policy.joblib artifact is available; recommendations fall back to the baseline.",
        }
    classifier = getattr(model, "named_steps", {}).get("classifier")
    preprocessor = getattr(model, "named_steps", {}).get("preprocessor")
    feature_names = [
        "request_rate_per_min",
        "predicted_rate_per_min",
        "cpu_utilization_pct",
        "memory_utilization_pct",
        "p95_latency_ms",
        "cold_start_rate_pct",
        "workload_type",
    ]
    importance = []
    if classifier is not None and hasattr(classifier, "feature_importances_"):
        try:
            names = list(preprocessor.get_feature_names_out(feature_names))
        except Exception:
            names = feature_names
        values = classifier.feature_importances_
        importance = [
            {"feature": str(name).replace("numeric__", "").replace("categorical__", ""), "importance": round(float(value), 6)}
            for name, value in zip(names, values)
        ]
        importance.sort(key=lambda item: item["importance"], reverse=True)
    return {
        "artifact_available": True,
        "model": "random_forest_synthetic_proxy",
        "feature_importance": importance,
        "warning": "Feature importance describes model behavior on synthetic proxy labels, not causal cloud-runtime effects.",
    }