"""Freeze and qualify the actual dense64 horizon-two direct-weight NDU head."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from ..numeric_belief_20261231.model import Belief, RUNTIME_ID as BELIEF_RUNTIME
from .compiler import compile_head, exact, canonical, RUNTIME as COMPILER_RUNTIME
from .model import NDUHead, RUNTIME as HEAD_RUNTIME

BELIEF_ARCHIVE_SHA = "377d21750d76ea04e1ac6e82856f2210d4d58d8ae8d402005fd8d161df71d278"
BELIEF_ID = "ecd42dad76d0127df1bbaf4de5ffc53c93fde481a3dc71e5b6ddcf20a0c6605a"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def objective():
    return (np.eye(2, dtype="<f4"), np.zeros(2, dtype="<f4"),
            np.array([1/64], dtype="<f4"), np.ones(1, dtype="<f4"))


def forward_oracle(model, mass, first, depth, specification):
    """Independent forward belief-tree Bellman recursion, without alpha tables."""
    utility, costs, observation_cost, discount = specification
    actions = len(utility)
    values = [sum((exact(utility[action, sign])-exact(costs[action]))*mass[2*k+sign]
                  for k in range(len(model.prior)) for sign in (0, 1)) for action in range(actions)]
    if depth:
        future = 0
        for observed in (0, 1):
            child = []
            for k in range(len(model.prior)):
                for sign in (0, 1):
                    predicted = mass[2*k+sign] if first else sum(
                        exact(model.transition[k, sign, old])*mass[2*k+old] for old in (0, 1))
                    child.append(predicted*exact(model.emission[k, observed, sign]))
            future += forward_oracle(model, tuple(child), False, depth-1, specification)[0]
        values.append(-exact(observation_cost[0])*sum(mass)+exact(discount[0])*future)
    optimum = max(values)
    return optimum, tuple(action for action, value in enumerate(values) if value == optimum)


def qualify(belief_path, output):
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).parent
    root = here.parents[2]
    sources = {path.name: digest(path.read_bytes()) for path in here.iterdir() if path.suffix == ".py"}
    belief_raw = belief_path.read_bytes()
    if digest(belief_raw) != BELIEF_ARCHIVE_SHA:
        raise ValueError("exact frozen dense64 belief archive required")
    belief = Belief.loads(belief_raw)
    if belief.identity != BELIEF_ID:
        raise ValueError("frozen dense64 belief identity mismatch")
    specification = objective()
    raw, metadata = compile_head(belief, *specification, horizon=2)
    head = NDUHead(raw, belief)
    coefficient_names = [entry["name"] for entry in metadata["tables"]]
    coefficients = [head.weights[name] for name in coefficient_names]
    if any(not np.array_equal(array.astype(np.float64)*(1 << 24),
                              np.floor(array.astype(np.float64)*(1 << 24))) for array in coefficients):
        raise AssertionError("declared dense head is not exact Q24")
    if any(np.any(head.weights[name+"_rounding"] != 0) for name in coefficient_names):
        raise AssertionError("declared dyadic dense head has unexpected coefficient rounding")
    (output/"belief.npz").write_bytes(belief_raw)
    (output/"head.npz").write_bytes(raw)
    frozen = dict(schema="hepta.ndu-alpha-frozen-profile.v1", frozen_utc=datetime.now(timezone.utc).isoformat(),
        belief_npz_sha256=digest(belief_raw), belief_id=belief.identity, belief_runtime=BELIEF_RUNTIME,
        head_npz_sha256=digest(raw), head_identity=head.identity, compiler_runtime=COMPILER_RUNTIME,
        head_runtime=HEAD_RUNTIME, horizon=2, hypotheses=64, posterior_dimension=128,
        objective={name: dict(dtype=array.dtype.str, shape=list(array.shape), hex=array.tobytes().hex())
                   for name, array in zip(("utility", "action_cost", "observation_cost", "discount"), specification)},
        coefficient_tables=metadata["tables"], total_coefficient_rows=sum(len(array) for array in coefficients),
        coefficient_f32_words=sum(array.size for array in coefficients),
        total_f32_words=sum(array.size for array in head.weights.values() if array.dtype == np.dtype("<f4")),
        exact_q24_coefficients=True, zero_coefficient_rounding_error=True,
        max_absolute_coefficient=max(float(abs(array).max()) for array in coefficients),
        sources=sources, gradient_steps=0, optimizer_steps=0, task_examples=0,
        artifact_purpose="bounded-horizon direct-weight terminal-or-observe policy; no external dispatch",
        production_adoption=False)
    save(output/"FROZEN.json", frozen)
    observations = (1, -1, 1, 1, -1, -1, 1, -1)
    protocol = dict(schema="hepta.ndu-alpha-cpu-qualification.v1", observations=observations,
        horizons=[0, 1, 2], include_genesis=True, expected_decisions=27,
        oracle="exact forward unnormalized belief-tree recursion, independent of alpha construction",
        interval_scope="conditional on actual materialized F64 joint; filter/log/exp error excluded",
        cpu_inference="exact Fraction dot products and argmax; slower correctness reference",
        freeze_sha256=digest((output/"FROZEN.json").read_bytes()), sources=sources,
        scientific_task_samples=0, native_calls=0, external_actions_executed=0)
    save(output/"PROTOCOL.json", protocol)
    print(json.dumps(dict(status="frozen", output=str(output), head_identity=head.identity,
                          head_npz_sha256=digest(raw), head_runtime=HEAD_RUNTIME)), flush=True)
    unit = subprocess.run([sys.executable, "-B", "-m", "unittest",
        "tools.hcsn.ndu_alpha_20261231.test_ndu", "-v"], cwd=root, text=True, capture_output=True)
    (output/"unit.stdout").write_text(unit.stdout)
    (output/"unit.stderr").write_text(unit.stderr)
    if unit.returncode:
        raise RuntimeError("NDU unit qualification failed")
    state, rows = belief.initial(), []
    try:
        for observation in (None,)+observations:
            if observation is not None:
                state, _ = belief.step(observation, state)
            mass = tuple(exact(value) for value in state.joint.ravel())
            for horizon in protocol["horizons"]:
                result = head.select(state, horizon)
                optimum, actions = forward_oracle(belief, mass, state.cursor == 0, horizon, specification)
                selected = sum(exact(coefficient)*value for coefficient, value
                               in zip(head.weights[result["table"]][result["policy_row"]], mass))
                record = dict(cursor=state.cursor, horizon=horizon, decision=result,
                    oracle_optimum=str(optimum), oracle_optimal_actions=list(actions),
                    exact_selected_policy_value=str(selected), exact_regret=str(optimum-selected))
                rows.append(record)
                if (not exact(result["optimal_value_interval"][0]) <= optimum <= exact(result["optimal_value_interval"][1])
                        or optimum-selected > exact(result["selected_policy_regret_bound"])
                        or result["action"] not in actions or selected != optimum):
                    raise AssertionError("dense exact policy/oracle/interval mismatch")
    except BaseException:
        save(output/"FAILED_DECISIONS.json", rows)
        raise
    save(output/"DECISIONS.json", rows)
    (output/"state.json").write_bytes(belief.checkpoint(state))
    warm = head.select(state)
    command = [sys.executable, "-B", "-m", "tools.hcsn.ndu_alpha_20261231.cold_load", str(output)]
    process = subprocess.run(command, cwd=root, text=True, capture_output=True, timeout=60)
    (output/"cold.stdout").write_text(process.stdout)
    (output/"cold.stderr").write_text(process.stderr)
    if process.returncode:
        raise RuntimeError("NDU cold process load failed; diagnostics retained")
    cold = json.loads((output/"COLD_RESULT.json").read_text())
    if cold["pid"] == os.getpid() or cold["decision"] != warm:
        raise AssertionError("actual cold process did not reproduce the warm result")
    if sources != {path.name: digest(path.read_bytes()) for path in here.iterdir() if path.suffix == ".py"}:
        raise RuntimeError("qualified NDU sources changed")
    result = dict(schema="hepta.ndu-alpha-cpu-result.v1", status="passed",
        completed_utc=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.perf_counter()-started,
        head_identity=head.identity, head_npz_sha256=digest(raw), head_runtime=HEAD_RUNTIME,
        belief_id=belief.identity, belief_npz_sha256=digest(belief_raw),
        decisions=len(rows), exact_policy_oracle_mismatches=0, interval_failures=0, regret_bound_failures=0,
        unit_returncode=unit.returncode, unit_stderr_sha256=digest(unit.stderr.encode()),
        cold_process_exact=True, cold_record_sha256=digest((output/"COLD_RESULT.json").read_bytes()),
        protocol_sha256=digest((output/"PROTOCOL.json").read_bytes()), sources=sources,
        scientific_task_samples=0, native_calls=0, gradient_steps=0, gpu_training=False,
        external_actions_executed=0, production_adoption=False)
    save(output/"RESULT.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--belief", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        qualify(args.belief, args.output)
    except BaseException as error:
        if args.output.is_dir():
            save(args.output/"FAILURE.json", dict(status="failed", error_type=type(error).__name__, error=str(error)))
        raise
