#!/usr/bin/env python3
"""One shared-head solve preserving the already improved reference values.

The deterministic precheck reconstruction is declared separately from the
single new optimization and the single original Actor verification.
"""
import argparse
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from fractions import Fraction as F
from io import BytesIO
import numpy as np
from joint_curvature_compiler import (
    canonical, read_json, write_json, head, load_problem, save_problem, exact_check,
)
from precheck_reference_value import precheck
from run_design_once import active_profile, freeze_candidate

def sha(data):
    return hashlib.sha256(data).hexdigest()

def npz(path):
    with np.load(path, allow_pickle=False) as stream:
        return {k: stream[k].copy() for k in stream.files}

def scientific(root, protocol, out):
    began = time.monotonic()
    inputs = root / "inputs"
    vendor = inputs / "base/private/source/vendor"
    profile = active_profile(vendor)
    if profile != read_json(root / "NUMERIC_PROFILE_FROZEN.json"):
        raise ValueError("actual numerical runtime differs from preflight")
    write_json(out / "NUMERIC_PROFILE_ACTUAL.json", profile)
    # Rebuild lost derived constraints from identical 131 inputs and identical
    # precheck/compiler. This is explicitly a deterministic reconstruction.
    reconstructed = root / "reconstructed_precheck"
    reconstructed.mkdir(exist_ok=False)
    summary = precheck(root, reconstructed)
    write_json(reconstructed / "RESULT.json", summary)
    old = read_json(root / "PRIOR_PRECHECK_SUMMARY.json")
    if not (summary["status"] == "precheck_completed"
            and summary["reference_primal_pass"]
            and summary["comparison_rows"] == old["comparison_rows"]
            and summary["all_constraints"] == old["all_constraints"]
            and summary["reference_minimum_comparison_slack_exact"] == old["reference_minimum_slack_exact"]
            and summary["reference_objective_exact"] == old["reference_objective_exact"]):
        raise ValueError("reconstruction differs from retained original summary")
    write_json(out / "RECONSTRUCTION_COMPARISON.json", {
        "exact_retained_fields_match": True, "new_solver_calls": 0,
        "new_actor_calls": 0, "new_worlds": 0, "new_entropy": 0,
        "original_archive_not_recovered": True,
        "derived_output_is_new_reconstruction": True,
        "wall_seconds": time.monotonic() - began,
    })
    problem = load_problem(reconstructed)
    save_problem(out, problem)
    cost = {"new_solver_calls": 1, "new_actor_calls": 0, "new_worlds": 0,
            "new_entropy": 0, "test_worlds_read": 0}
    with (out / "SOLVER.stdout").open("xb") as sout, (out / "SOLVER.stderr").open("xb") as serr:
        proc = subprocess.Popen([sys.executable, str(root / "source/solver_worker.py"),
                                 "--directory", str(out)], stdout=sout, stderr=serr)
        try:
            rc = proc.wait(timeout=protocol["solver_wall_seconds"])
        except subprocess.TimeoutExpired:
            proc.kill()
            rc = proc.wait()
            return {"status": "solver_timeout", "returncode": rc, "cost": cost}
    if rc:
        return {"status": "solver_process_failed", "returncode": rc, "cost": cost}
    solver = read_json(out / "SOLVER_RESULT.json")
    proposed = npz(out / "SOLVER_OUTPUT.npz")
    check = exact_check(problem, proposed["theta"], proposed["multipliers"], 512)
    write_json(out / "PRIMAL_DUAL_EXACT.json", check)
    accepted_math = (solver["success"] and check["primal_pass"]
                     and check["reference_objective_not_exceeded_exact"]
                     and check.get("fixed_problem_gap_le_1e_minus_8", False))
    if not accepted_math:
        return {"status": "mathematical_gate_rejected", "solver": solver,
                "check": check, "cost": cost}
    modelpath = inputs / "base/factorial_safeset_v1/closest_highest/PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz"
    parent = read_json(inputs / "base/private/source/private/fit_53_A.json.gz")
    reference = read_json(modelpath)
    candidate, frozen = freeze_candidate(out, reference, proposed["theta"], parent)
    # All original source bytes are in the 131-file immutable input manifest.
    sys.path.insert(0, str(vendor))
    from fixed_value_core import prepare_law, verify_baseline, evaluate
    from original import load_context
    source_root = inputs / "base/private/source/original_sources"
    pins0 = read_json(source_root / "ORIGINAL_SOURCE_PINS.json")
    pins = {k: {"bytes": v["bytes"], "sha256": v["sha256"]} for k, v in pins0.items()}
    _, Actor, *_ = load_context(np, source_root, pins, cost)
    actor = Actor(candidate)
    prior = read_json(inputs / "base/results/design33/PRE_SOLVER_RECEIPT.json")
    choices = read_json(reconstructed / "REFERENCE_GROUP_CHOICES_PRIVATE.json")
    state_safe = [None] * 13452
    for choice in choices:
        for index in choice["members"]:
            if state_safe[index] is not None:
                raise ValueError("overlapping group membership")
            state_safe[index] = set(choice["safe"])
    if any(s is None for s in state_safe):
        raise ValueError("incomplete group membership")
    replay = out / "replay"
    replay.mkdir(exist_ok=False)
    result_rows = []
    offset = 0
    for item in prior["inputs"]:
        phase, index = item["phase"], item["index"]
        if phase not in ("old", "train", "validation"):
            raise ValueError("only original design worlds allowed")
        prefix = "%s_%02d" % (phase, index)
        world = read_json(inputs / ("base/private/worlds/" + prefix + "_inputs.json.gz"))
        retained_values = read_json(inputs / ("reference/" + prefix + "_exact_values.json.gz"))
        old_forward = npz(inputs / ("reference/" + prefix + "_full_replay.npz"))
        n = len(world["states"])
        reference_actions = list(map(int, old_forward["candidate_actions"]))
        rows = []
        for state in world["states"]:
            rows.append(actor.predict(world["public"], state))
            cost["new_actor_calls"] += 1
            if cost["new_actor_calls"] > 13452:
                raise ValueError("original Actor call budget exceeded")
        q = np.asarray([row["q"] for row in rows], dtype=np.float64)
        mask = np.asarray(world["masks"], dtype=bool)
        if q.shape != (n, 6) or not np.isfinite(q).all():
            raise ValueError("invalid original Actor scores")
        actions = np.where(mask, q, -np.inf).argmax(axis=1).tolist()
        unsafe = [i for i, action in enumerate(actions) if action not in state_safe[offset + i]]
        with (replay / (prefix + "_forward.private.npz")).open("xb") as stream:
            np.savez_compressed(stream, q=q, actions=np.asarray(actions),
                belief=np.asarray([row["belief"] for row in rows]),
                logit=np.asarray([row["logit"] for row in rows]),
                mass=np.asarray([row["mass"] for row in rows]),
                bank=np.asarray([row["bank"] for row in rows]))
        laws = {}
        values_out = {}
        for name in ("independent", "learned"):
            law = prepare_law(world["raw_laws"][name], world["states"], world["masks"], cost)
            ref_v = list(map(F, retained_values[name]["candidate_values"]))
            par_v = list(map(F, retained_values[name]["parent_values"]))
            verify_baseline(law, reference_actions, ref_v, cost)
            values = evaluate(law, actions, cost, 66, 26904)
            dr = [v - b for v, b in zip(values, ref_v)]
            dp = [v - b for v, b in zip(values, par_v)]
            laws[name] = {
                "reference_negative_states": sum(d < 0 for d in dr),
                "reference_positive_states": sum(d > 0 for d in dr),
                "parent_negative_states": sum(d < 0 for d in dp),
                "parent_positive_states": sum(d > 0 for d in dp),
                "reference_min_delta_exact": str(min(dr)),
                "reference_root_delta_exact": str(dr[world["root"]]),
                "parent_root_delta_exact": str(dp[world["root"]]),
            }
            values_out[name] = {"reference": list(map(str, ref_v)),
                "candidate": list(map(str, values)), "parent": list(map(str, par_v))}
        write_json(replay / (prefix + "_values.private.json.gz"), values_out, True)
        result_rows.append({"phase": phase, "world": index, "states": n,
            "unsafe_actual_states": unsafe,
            "changed_actions_from_reference": sum(a != b for a, b in zip(actions, reference_actions)),
            "laws": laws})
        write_json(replay / (prefix + "_summary.json"), result_rows[-1])
        offset += n
    if offset != 13452 or cost["fresh_value_passes"] != 66 or cost["fresh_value_updates"] != 26904:
        raise ValueError("incomplete original Actor or exact value verification")
    if active_profile(vendor) != profile:
        raise ValueError("numerical runtime changed during verification")
    all_safe = all(not row["unsafe_actual_states"] for row in result_rows)
    all_values = all(row["laws"][name]["reference_negative_states"] == 0
        for row in result_rows for name in ("independent", "learned"))
    return {"status": "reference_value_candidate_verified" if all_safe and all_values else "actual_value_gate_failed",
        "all_actual_actions_in_reference_safe_sets": all_safe,
        "all_state_values_ge_reference_both_laws": all_values,
        "solver": solver, "exact_check": check, "candidate_freeze": frozen,
        "worlds": result_rows, "cost": cost,
        "scope": "33 previously exposed design worlds; shared 196-word head; no new generalization evidence"}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    raw = (root / "PROTOCOL_FROZEN.json").read_bytes()
    if sha(raw) != args.protocol_sha256:
        raise ValueError("protocol digest mismatch")
    protocol = json.loads(raw)
    if str(root) != protocol["fixed_root"]:
        raise ValueError("one execution root mismatch")
    for name, key in (("SOURCE_MANIFEST.json", "source_manifest_sha256"),
                      ("INPUT_MANIFEST.json", "input_manifest_sha256"),
                      ("NUMERIC_PROFILE_FROZEN.json", "numeric_profile_sha256")):
        if sha((root / name).read_bytes()) != protocol[key]:
            raise ValueError("manifest identity mismatch")
    for row in read_json(root / "SOURCE_MANIFEST.json")["files"]:
        data = (root / row["path"]).read_bytes()
        if len(data) != row["bytes"] or sha(data) != row["sha256"]:
            raise ValueError("source changed before execution")
    with (root / "SCIENTIFIC_CLAIM.json").open("x") as stream:
        json.dump({"protocol_sha256": args.protocol_sha256,
            "utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}, stream)
        stream.flush()
        os.fsync(stream.fileno())
    out = root / "output"
    out.mkdir(exist_ok=False)
    start = time.monotonic()
    try:
        result = scientific(root, protocol, out)
    except BaseException as exc:
        result = {"status": "failed", "error": str(exc), "traceback": traceback.format_exc()}
    result.update({"protocol_sha256": args.protocol_sha256,
        "wall_seconds": time.monotonic() - start, "new_worlds": 0, "new_entropy": 0})
    write_json(out / "RESULT.json", result)
    print(json.dumps({"status": result["status"], "wall_seconds": result["wall_seconds"],
        "result_sha256": sha((out / "RESULT.json").read_bytes())}), flush=True)

if __name__ == "__main__":
    main()
