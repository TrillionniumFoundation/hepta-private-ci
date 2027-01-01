#!/usr/bin/env python3
"""Predeclared scalar-readout selection, then a single locked holdout pass.

This uses the frozen preserved_readout_proposal API.  It does not train memory
dynamics, infer unknown targets, or activate any model.  Run `select`, inspect
the lock if desired, then run `evaluate`.  Existing output files are never
overwritten.  A replica needs a fresh directory and the same protocol/source.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time
from datetime import datetime, timezone

START_WALL, START_CPU = time.perf_counter(), time.process_time()
sys.dont_write_bytecode = True
import numpy as np
import scipy
from scipy.special import erfcx


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")


def now():
    return datetime.now(timezone.utc).isoformat()


def target(t):
    return erfcx(np.sqrt(t)) + 0.05 * t * (t - 0.2) / (1 + t) ** 3


def sample_dates(spec):
    generator = np.random.Generator(np.random.PCG64(spec["seed"]))
    return 10.0 ** generator.uniform(spec["log10_lower"], spec["log10_upper"], spec["count"])


def costs():
    return dict(wall_seconds=time.perf_counter() - START_WALL,
                cpu_seconds=time.process_time() - START_CPU,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                blas_thread_environment={name: os.environ.get(name) for name in
                                         ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")})


def errors(prediction, truth):
    residual = np.asarray(prediction).ravel() - np.asarray(truth).ravel()
    return dict(sse=float(residual @ residual), mse=float(np.mean(residual ** 2)),
                maximum_absolute_error=float(np.max(np.abs(residual))))


def actual_constraints(candidate, prior, retained, protocol):
    difference = retained @ candidate - retained @ prior
    norm = float(np.linalg.norm(candidate - prior))
    drift = float(np.max(np.abs(difference)))
    leakage = float(np.linalg.norm(difference))
    budget = protocol["retention_tolerance"] * max(1.0, float(np.linalg.norm(retained @ prior)))
    reasons = []
    if not np.isfinite(candidate).all():
        reasons.append("nonfinite materialized candidate")
    if norm > protocol["maximum_materialized_update_norm"]:
        reasons.append("materialized update norm exceeds budget")
    if drift > protocol["maximum_absolute_anchor_drift"] or leakage > budget:
        reasons.append("materialized two-anchor retention gate failed")
    return dict(passed=not reasons, reasons=reasons, update_norm=norm,
                maximum_absolute_anchor_drift=drift, anchor_l2_drift=leakage,
                anchor_l2_budget=budget,
                anchor_before=(retained @ prior).ravel().tolist(),
                anchor_after=(retained @ candidate).ravel().tolist())


def select(args, protocol, memory):
    lock_path = args.output_dir / "SELECTION.lock.json"
    if lock_path.exists() or (args.output_dir / "HOLDOUT_EVALUATION.started.json").exists():
        raise RuntimeError("selection is already locked; refusing reselection")
    clock = time.perf_counter()
    bank = memory.from_tolerance(protocol["memory_tolerance"])
    spec = protocol["train"]
    train = np.logspace(spec["log10_lower"], spec["log10_upper"], spec["count"])
    validation = sample_dates(protocol["validation"])
    retained_dates = np.array(protocol["retained_dates"])
    x, v, k = bank.features(train), bank.features(validation), bank.features(retained_dates)
    prior = bank.weights[:, None]
    train_target, validation_target = target(train)[:, None], target(validation)[:, None]
    baseline = dict(train=errors(x @ prior, train_target),
                    validation=errors(v @ prior, validation_target),
                    constraints=actual_constraints(prior, prior, k, protocol))
    feature_seconds = time.perf_counter() - clock
    _, retained_singular, vt = np.linalg.svd(k, full_matrices=True)
    rank = int(np.sum(retained_singular > 1e-10 * retained_singular[0]))
    a_singular = np.linalg.svd(x @ vt[rank:].T, compute_uv=False)
    records, eligible = [], []
    for index, settings in enumerate(protocol["candidates"]):
        record = dict(index=index, **settings)
        clock = time.perf_counter()
        try:
            candidate, diagnostic = memory.preserved_readout_proposal(
                prior, x, train_target, k, ridge=settings["ridge"],
                rank_rtol=settings["rank_rtol"],
                feasibility_tolerance=protocol["feasibility_tolerance"],
                retention_tolerance=protocol["retention_tolerance"],
                max_update_norm=protocol["maximum_materialized_update_norm"])
            record["solve_seconds"] = time.perf_counter() - clock
            record["solver_status"] = "returned_candidate"
            record["api_diagnostics"] = diagnostic
            record["constraints"] = actual_constraints(candidate, prior, k, protocol)
            record["train"] = errors(x @ candidate, train_target)
            record["validation"] = errors(v @ candidate, validation_target)
            record["candidate"] = candidate.ravel().tolist()
            reasons = list(record["constraints"]["reasons"])
            if record["train"]["sse"] >= baseline["train"]["sse"]:
                reasons.append("does not strictly improve training SSE")
            if record["validation"]["sse"] >= baseline["validation"]["sse"]:
                reasons.append("does not strictly improve validation SSE")
            record["selection_rejection_reasons"] = reasons
            record["selection_eligible"] = not reasons
            if not reasons:
                eligible.append(record)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
            record.update(solve_seconds=time.perf_counter() - clock,
                          solver_status="rejected", rejection=str(error),
                          selection_eligible=False,
                          selection_rejection_reasons=["frozen API rejected proposal: " + str(error)])
        record["total_candidate_seconds"] = time.perf_counter() - clock
        records.append(record)
    if eligible:
        best_sse = min(row["validation"]["sse"] for row in eligible)
        tolerance = protocol["tie_relative_tolerance"] * max(baseline["validation"]["sse"], np.finfo(float).eps)
        tied = [row for row in eligible if row["validation"]["sse"] <= best_sse + tolerance]
        selected = min(tied, key=lambda row: (row["constraints"]["update_norm"], row["index"]))
        selected_id, candidate = selected["id"], selected["candidate"]
    else:
        selected_id, candidate = "original_baseline", prior.ravel().tolist()
    legacy = next(row for row in records if row["id"] == "original_unregularized")
    if legacy["solver_status"] != "returned_candidate":
        raise RuntimeError("the required original unregularized comparator was rejected")
    lock = dict(schema="theta-edit-selection-lock-v1", locked_at_utc=now(),
                protocol_sha256=sha(args.protocol), source_sha256=sha(__file__),
                memory_sha256=sha(args.memory),
                versions=dict(numpy=np.__version__, scipy=scipy.__version__, python=sys.version),
                memory_modes=bank.size, feature_seconds=feature_seconds,
                retained_singular_values=retained_singular.tolist(),
                projected_training_singular_values=a_singular.tolist(),
                baseline=baseline, candidates=records,
                selected_id=selected_id, selected_candidate=candidate,
                prior=prior.ravel().tolist(),
                fixture=dict(train_dates=train.tolist(), train_targets=train_target.ravel().tolist(),
                             validation_dates=validation.tolist(), validation_targets=validation_target.ravel().tolist(),
                             retained_dates=retained_dates.tolist(),
                             retained_analytic_targets=target(retained_dates).tolist(),
                             rates=bank.rates.tolist()),
                counts=dict(proposal_calls=len(records), eligible_candidates=len(eligible),
                            rejected_by_api=sum(row["solver_status"] == "rejected" for row in records),
                            training_rows=len(train), validation_rows=len(validation),
                            retained_rows=len(k), fresh_holdout_rows_generated=0,
                            extra_diagnostic_svd_calls=2,
                            feature_array_bytes=x.nbytes + v.nbytes + k.nbytes),
                cost=costs(),
                scope="The new holdout has not been generated or evaluated during selection.")
    write_new(lock_path, lock)
    write_new(args.output_dir / "SELECTION.seal.json", dict(selection_sha256=sha(lock_path)))
    print(json.dumps(dict(phase="select", selected_id=selected_id,
                          eligible=lock["counts"]["eligible_candidates"],
                          api_rejections=lock["counts"]["rejected_by_api"],
                          selection_sha256=sha(lock_path), cost=lock["cost"]), indent=2))


def evaluate(args, protocol, memory):
    lock_path = args.output_dir / "SELECTION.lock.json"
    lock = json.loads(lock_path.read_text())
    seal = json.loads((args.output_dir / "SELECTION.seal.json").read_text())
    if seal["selection_sha256"] != sha(lock_path):
        raise RuntimeError("selection seal mismatch")
    for actual, expected in [(sha(args.protocol), lock["protocol_sha256"]),
                             (sha(__file__), lock["source_sha256"]),
                             (sha(args.memory), lock["memory_sha256"])]:
        if actual != expected:
            raise RuntimeError("protocol, source or feature dependency changed after selection")
    result_path = args.output_dir / "RESULTS.local.json"
    if result_path.exists():
        raise RuntimeError("holdout result already exists; refusing a second pass")
    # The exclusive marker is created before the first new holdout date exists.
    write_new(args.output_dir / "HOLDOUT_EVALUATION.started.json",
              dict(started_at_utc=now(), selection_sha256=sha(lock_path),
                   selected_id=lock["selected_id"], holdout_seed=protocol["fresh_holdout"]["seed"]))
    clock = time.perf_counter()
    bank = memory.from_tolerance(protocol["memory_tolerance"])
    dates = sample_dates(protocol["fresh_holdout"])
    design, truth = bank.features(dates), target(dates)
    prior = np.array(lock["prior"])[:, None]
    selected = np.array(lock["selected_candidate"])[:, None]
    legacy = next(row for row in lock["candidates"] if row["id"] == "original_unregularized")
    original = np.array(legacy["candidate"])[:, None]
    predictions = design @ np.hstack((prior, original, selected))
    forward_seconds = time.perf_counter() - clock
    names = ("original_baseline", "original_unregularized", "locked_selected")
    metrics = {name: errors(predictions[:, j], truth) for j, name in enumerate(names)}
    k = bank.features(protocol["retained_dates"])
    constraints = actual_constraints(selected, prior, k, protocol)
    selected_edit = lock["selected_id"] != "original_baseline"
    quality = metrics["locked_selected"]["sse"] <= metrics["original_baseline"]["sse"]
    scientific_gate = bool(selected_edit and quality and constraints["passed"])
    result = dict(schema="theta-edit-selection-result-v1", completed_at_utc=now(),
                  source_sha256=sha(__file__), memory_sha256=sha(args.memory),
                  protocol_sha256=sha(args.protocol), selection_sha256=sha(lock_path),
                  selected_id=lock["selected_id"],
                  selected_hyperparameters=next((row for row in protocol["candidates"]
                                                if row["id"] == lock["selected_id"]), None),
                  counts=lock["counts"], baseline=lock["baseline"],
                  selected_training_and_validation=next((
                      {key: row[key] for key in ("train", "validation", "constraints", "api_diagnostics")}
                      for row in lock["candidates"] if row["id"] == lock["selected_id"]), lock["baseline"]),
                  all_candidates=lock["candidates"],
                  fresh_holdout=dict(seed=protocol["fresh_holdout"]["seed"], count=len(dates),
                                     evaluation_passes=1, evaluated_readouts=list(names),
                                     dates=dates.tolist(), targets=truth.tolist(),
                                     predictions={name: predictions[:, j].tolist() for j, name in enumerate(names)},
                                     metrics=metrics,
                                     selected_to_baseline_sse_ratio=metrics["locked_selected"]["sse"] / metrics["original_baseline"]["sse"],
                                     unregularized_to_baseline_sse_ratio=metrics["original_unregularized"]["sse"] / metrics["original_baseline"]["sse"]),
                  actual_selected_constraints=constraints,
                  heldout_quality_gate_passed=quality,
                  finite_synthetic_candidate_gate_passed=scientific_gate,
                  model_activated=False,
                  selection_cost=lock["cost"], evaluation_cost=costs(),
                  holdout_feature_and_forward_seconds=forward_seconds,
                  total_wall_seconds=lock["cost"]["wall_seconds"] + time.perf_counter() - START_WALL,
                  total_cpu_seconds=lock["cost"]["cpu_seconds"] + time.process_time() - START_CPU,
                  holdout_feature_array_bytes=design.nbytes,
                  limitations=protocol["interpretation_limits"],
                  original_failed_experiment_modified=False)
    write_new(result_path, result)
    print(json.dumps(dict(phase="evaluate", selected_id=lock["selected_id"],
                          fresh_holdout_metrics=metrics, actual_constraints=constraints,
                          finite_synthetic_candidate_gate_passed=scientific_gate,
                          total_wall_seconds=result["total_wall_seconds"],
                          source_sha256=sha(__file__)), indent=2))


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["select", "evaluate"])
    parser.add_argument("--protocol", type=Path, default=here / "PROTOCOL.json")
    parser.add_argument("--memory", type=Path, default=here.parent / "theta_memory_20261229" / "memory.py")
    parser.add_argument("--output-dir", type=Path, default=here)
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text())
    if sha(args.memory) != protocol["dependency_sha256"]:
        raise RuntimeError("frozen memory source SHA mismatch")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location("frozen_theta_edit_memory", args.memory)
    memory = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = memory
    spec.loader.exec_module(memory)
    if args.phase == "select":
        select(args, protocol, memory)
    else:
        evaluate(args, protocol, memory)


if __name__ == "__main__":
    main()
