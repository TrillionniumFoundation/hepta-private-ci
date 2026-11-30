"""Independent recorded-score/SVD check; never calls a Cell or trains a model."""

import hashlib
import json
from pathlib import Path
import re
import sys
import time

import numpy as np


def read(path):
    return json.loads(path.read_bytes())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


started, cpu = time.perf_counter(), time.process_time()
root = Path(sys.argv[1]).resolve()
plan = read(root / "PLAN.json")
width = plan["router_plan"]["feature_dimensions"] + 1
graphs = [row["graph_id"] for row in plan["graphs"]]
rows, results = {}, {}
for stage, record in zip(("shard_a", "shard_b", "append"), plan["tasks"], strict=True):
    features = np.zeros(width)
    for token in re.findall(r"[a-z_]+|\d+|[^\s]", record["task"]["input"].lower()):
        hashed = hashlib.sha256(token.encode()).digest()
        features[int.from_bytes(hashed[:4], "big") % (width - 1)] += 1 if hashed[4] & 1 else -1
    norm = np.linalg.norm(features)
    if norm:
        features /= norm
    features[-1] = 1
    search = read(root / stage / "batch/SEARCH.json")
    targets = []
    for graph in graphs:
        observed = next(item for item in search["observations"] if item["graph_id"] == graph)
        result = read(root / stage / "batch" / observed["result_path"])
        assert hashlib.sha256(canonical(result)).hexdigest() == observed["result_digest"]
        assert observed["task_id"] == record["task_id"]
        cost = observed["cost"]
        value = (
            int(observed["success"])
            - plan["router_plan"]["output_token_penalty"] * cost["output_tokens"] / (plan["budget"]["model_calls"] * plan["budget"]["max_output_tokens_per_call"])
            - plan["router_plan"]["model_call_penalty"] * cost["model_calls"] / plan["budget"]["model_calls"]
        )
        assert value == observed["utility"]
        targets.append(value)
    rows[record["task_id"]] = (features, targets)
for stage in ("merge", "append"):
    state = read(root / stage / "ROUTER_STATE.json")["router_state"]
    x = np.asarray([rows[row["task_id"]][0] for row in state["rows"]])
    y = np.asarray([rows[row["task_id"]][1] for row in state["rows"]])
    ridge = plan["router_plan"]["ridge"]
    weights = np.linalg.lstsq(
        np.vstack((x, np.sqrt(ridge) * np.eye(width))),
        np.vstack((y, np.zeros((width, len(graphs))))), rcond=None,
    )[0].T
    errors = {
        "weight_max_absolute_error": float(np.max(np.abs(weights - np.asarray(state["weights"])))),
        "gram_max_absolute_error": float(np.max(np.abs(x.T @ x - np.asarray(state["gram"])))),
        "rhs_max_absolute_error": float(np.max(np.abs(x.T @ y - np.asarray(state["rhs"])))),
        "yty_max_absolute_error": float(np.max(np.abs(y.T @ y - np.asarray(state["yty"])))),
    }
    assert all(value <= 1e-10 for value in errors.values()), errors
    results[stage] = {"rows": len(x), "router_parameters": int(weights.size), **errors}
stages = [read(root / (name + ".json")) for name in plan["stages"]]
generation_count = sum(stage["neural_generation_count"] for stage in stages)
load_count = sum(stage["model_load_count"] for stage in stages)
assert generation_count == plan["maximum_neural_generations"] == 24
assert load_count == plan["maximum_model_loads"] == 10
assert all(stage["model_material_bytes_unchanged"] for stage in stages)
parameter_sets = {}
for stage in stages:
    for load in stage["model_loads"]:
        cell = load["cell"]
        original = parameter_sets.setdefault(cell, load["parameters_before"])
        assert load["parameters_before"] == original
merge_stage = next(stage for stage in stages if stage["stage"] == "merge")
assert merge_stage["neural_generation_count"] == merge_stage["model_load_count"] == 0
report = {
    "status": "ENGINEERING_PASS", "independent_oracle": "SVD augmented least squares from actual retained search outcomes",
    "numerical_results": results, "neural_generations": generation_count, "model_loads": load_count,
    "model_parameter_elements": {name: sum(row["elements"] for row in values.values()) for name, values in parameter_sets.items()},
    "cell_model_material_bytes_unchanged": True, "merge_model_loads": 0, "merge_prior_generations": 0,
    "development_predictions": {
        stage["stage"]: [{"input": item["prompt"], "answer": item["prediction"]["answer"], "success": item["development_verification"]["success"]} for item in stage["output"]["predictions"]]
        for stage in stages if "predictions" in stage["output"]
    },
    "body_wall_seconds": time.perf_counter() - started, "body_cpu_seconds": time.process_time() - cpu,
    "scientific_qualification": False, "holdout_samples": 0,
    "scope": "known synthetic inputs; exact same model files, fixed lexical features and graph inventory; no generalized learning or BP time advantage",
}
with (root / "INDEPENDENT_ORACLE.json").open("xb") as stream:
    stream.write(canonical(report) + b"\n")
print(json.dumps(report, indent=2))
