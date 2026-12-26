"""One development-only exhaustive safe-branch LP proposal run."""
import os
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
CPU_AFFINITY_BEFORE = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
if CPU_AFFINITY_BEFORE:
    os.sched_setaffinity(0, {CPU_AFFINITY_BEFORE[0]})
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time
import traceback
import signal

import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, eye, hstack, vstack
try:
    from threadpoolctl import threadpool_info
    THREADPOOL_DISCOVERY_AVAILABLE = True
except ImportError:
    THREADPOOL_DISCOVERY_AVAILABLE = False
    def threadpool_info():
        return []
import belief_intervals as I
from r2_contract_v2 import (BOX, MUTABLE, PROTECTED, sigmoid, first, scores,
    qualify_probability_endpoints, inverse_endpoint, rounded_down,
    inward_body, parameter_contract, saved_feature_validation)


REGULARIZER = 1e-6
LP_OPTIONS = {"time_limit": 5., "dual_feasibility_tolerance": 1e-10,
              "primal_feasibility_tolerance": 1e-10, "ipm_optimality_tolerance": 1e-10}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else (canonical(value)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def prepare(development, parent_path):
    sources, rows = {}, []
    for path in sorted(development.glob("constraint_rows_*.json.gz")):
        raw = path.read_bytes()
        sources[str(path)] = pin(raw)
        rows.extend(json.loads(gzip.decompress(raw)))
    assert len(rows) == 466
    raw = parent_path.read_bytes()
    sources[str(parent_path)] = pin(raw)
    parent = np.frombuffer(raw, dtype="<f8").copy()
    assert parent.shape == (196,)
    path = development/"fit_numeric_system.npz"
    sources[str(path)] = pin(path.read_bytes())
    with np.load(path, allow_pickle=False) as data:
        phi, target = data["phi"].copy(), data["target"].copy()
    assert phi.shape == (466, 49) and np.array_equal(phi, np.asarray([r["phi"] for r in rows]))
    beta = parent[MUTABLE]
    W, bias = parent[:192].reshape(4, 48), parent[192:]
    alternatives, multi = [], []
    for index, row in enumerate(rows):
        output = W @ np.asarray(row["phi"][:-1])+bias
        fixed = [0., *output[:3].tolist()]
        row["fixed_q"] = fixed
        row["replayed_parent_probability"] = sigmoid(output[3])
        row["planning_parent_probability"] = row["replayed_parent_probability"]
        row["archived_parent_action_with_replayed_Q"] = first(scores(fixed, row["parent"]), row["mask"])
        old = first(scores(fixed, row["planning_parent_probability"]), row["mask"])
        row["parent_action"] = old
        targets = [old]
        if old >= 4:
            other = 9-old
            if row["mask"][other] and ((other == 5 and F(row["q_lower"]) >= F(1, 2))
                                      or (other == 4 and F(row["q_upper"]) <= F(1, 2))):
                targets.append(other)
        brier = I.robust_brier_interval(row["planning_parent_probability"], row["q_lower"], row["q_upper"])
        exact_offset = sum((F(float(x))*F(float(y)) for x, y in zip(row["phi"], beta)), F(0))
        branches = []
        for action in targets:
            endpoints = qualify_probability_endpoints(brier, action, row)
            if endpoints is None:
                continue
            low, high, repairs = endpoints
            if high < sigmoid(-700) or low > sigmoid(700):
                continue
            zlow, receipt_low = inverse_endpoint(low, "lower")
            zhigh, receipt_high = inverse_endpoint(high, "upper")
            if zlow is not None and zhigh is not None and zlow > zhigh:
                continue
            a, b = [], []
            if zlow is not None:
                a.append(-phi[index])
                b.append(rounded_down(exact_offset-F(zlow)))
            if zhigh is not None:
                a.append(phi[index])
                b.append(rounded_down(F(zhigh)-exact_offset))
            branches.append({"action": action, "probability_lower": low, "probability_upper": high,
                "probability_endpoint_inward_adjustments": repairs, "z_lower": zlow, "z_upper": zhigh,
                "inverse_lower": receipt_low, "inverse_upper": receipt_high,
                "a": a, "b": b})
        assert branches and branches[0]["action"] == old, "parent safe branch must be retained"
        if len(branches) > 1:
            multi.append(index)
        alternatives.append(branches)
    assert len(multi) == 7 and all(len(x) <= 2 for x in alternatives)
    return rows, parent, phi, target, alternatives, multi, sources


def run(args):
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    out = args.output
    out.mkdir(exist_ok=False, parents=True)
    preparation_cpu, preparation_wall = time.process_time(), time.perf_counter()
    rows, parent, phi, target, alternatives, multi, sources = prepare(args.development, args.parent_head)
    preparation = dict(cpu_seconds=time.process_time()-preparation_cpu, wall_seconds=time.perf_counter()-preparation_wall,
                       saved_feature_parent_head_matvecs=len(rows), full_original_Actor_forwards=0)
    own = Path(__file__).resolve().parent
    source_pins = {name: pin((own/name).read_bytes()) for name in (Path(__file__).name, "r2_contract_v2.py", "belief_intervals.py", "union_review_f64_action_preimage.py")}
    assert source_pins["belief_intervals.py"]["sha256"] == "d508643e20be33c4650f199d58aa5cfe4ca147481ea1fbd7bb816ea8fdfce4f6"
    protocol = {"schema": "hepta.wsp.development-safe-union-r2.v1",
        "phase": "exploratory development-only, earlier confirmation results already known",
        "allowed_inputs": sources, "source_pins": source_pins, "states": len(rows),
        "dimensions": 49, "box": "1/16", "mutable_indices": MUTABLE.tolist(), "protected_indices": PROTECTED.tolist(),
        "objective": "mean_abs(Phi_delta-original_teacher_logit_shift)+1e-6*mean_abs(delta)",
        "original_teacher_target_unchanged": True, "interval_hinge_penalty": False,
        "safety": "same saved-feature producer parent Brier/actual-F64-action/safe-sign union; all safe branches retained",
        "parent_reference": "same saved-feature NumPy 4x48 GEMV and sigmoid; original archived p with replayed Q is only a separate diagnostic",
        "old_row_interval_is_teacher_diagnostic_only": True,
        "hard_affine_constraint_scope": "qualified F64 sigmoid preimages, exact stored-coefficient parent dot, rhs rounded inward",
        "dot_roundoff_not_proved_by_inverse_check": True, "actual_producer_validation_required": True,
        "sigmoid_monotonicity_scope": "runtime implementation assumed monotone; endpoints and adjacent values checked, not a universal libm proof",
        "solver_tolerance_is_acceptance": False, "multi_branch_rows": multi,
        "branch_order": "parent action first, alternate safe action second; all 128 combinations",
        "maximum_LP_calls": 128, "LP_options": LP_OPTIONS, "LP_cpu_budget_seconds": 150,
        "direct_parameter_fitting": True, "gradient_steps": 0, "confirmation_records_read": 0,
        "new_confirmation_runs": 0, "production_changes": 0, "automatic_adoption": False}
    save(out/"R2_PROTOCOL_BEFORE_SOLVER.json", protocol)
    exported = []
    for row, branches in zip(rows, alternatives):
        copy = dict(row)
        copy["safe_branches"] = [{k: v for k, v in branch.items() if k not in ("a", "b")} for branch in branches]
        exported.append(copy)
    save(out/"contract_rows.json.gz", gzip.compress(canonical(exported).encode(), mtime=0))
    n, d = phi.shape
    P, N, D = csr_matrix(phi), eye(n, format="csr"), eye(d, format="csr")
    base = vstack([hstack([P, -N, csr_matrix((n, d))]),
                   hstack([-P, -N, csr_matrix((n, d))]),
                   hstack([D, csr_matrix((d, n)), -D]),
                   hstack([-D, csr_matrix((d, n)), -D])], format="csr")
    rhs_base = np.r_[target, -target, np.zeros(2*d)]
    objective = np.r_[np.zeros(d), np.full(n, 1/n), np.full(d, REGULARIZER/d)]
    bounds = [(-float(BOX), float(BOX))]*d+[(0, None)]*(n+d)
    candidates, candidate_lookup, attempts = [], {}, []
    def retain(body, branch_id):
        identity = pin(body.tobytes())
        sha = identity["sha256"]
        if sha in candidate_lookup:
            candidate_lookup[sha]["branch_ids"].append(branch_id)
            return candidate_lookup[sha]["candidate_id"]
        candidate_id = "candidate_"+str(len(candidates)).zfill(3)
        rel = "candidates/"+candidate_id+".f64le"
        save(out/rel, body.tobytes())
        change = body[MUTABLE]-parent[MUTABLE]
        row = {"candidate_id": candidate_id, "relative_path": rel, "identity": identity,
            "branch_ids": [branch_id], "parameter_contract": parameter_contract(parent, body),
            "deployment_objective_float": float(np.abs(phi@change-target).mean()+REGULARIZER*np.abs(change).mean()),
            "body_is_parent": bool(np.array_equal(body.view("<u8"), parent.view("<u8")))}
        candidates.append(row)
        candidate_lookup[sha] = row
        return candidate_id
    retain(parent.copy(), "identity_reference")
    lp_cpu, lp_wall = time.process_time(), time.perf_counter()
    for ordinal, choices in enumerate(itertools.product((0, 1), repeat=len(multi))):
        if time.process_time()-lp_cpu > 150:
            raise RuntimeError("declared cumulative LP CPU budget exhausted; preserve all attempts")
        choice_map = dict(zip(multi, choices))
        selected = [branches[choice_map.get(i, 0)] for i, branches in enumerate(alternatives)]
        A = np.asarray([a for branch in selected for a in branch["a"]])
        b = np.asarray([b for branch in selected for b in branch["b"]])
        matrix = vstack([base, hstack([csr_matrix(A), csr_matrix((len(b), n+d))])], format="csr")
        cpu, wall = time.process_time(), time.perf_counter()
        result = linprog(objective, A_ub=matrix, b_ub=np.r_[rhs_base, b],
                         bounds=bounds, method="highs", options=LP_OPTIONS)
        record = {"ordinal": ordinal, "choices": choices, "status": int(result.status),
            "message": result.message, "success": bool(result.success), "cpu_seconds": time.process_time()-cpu,
            "wall_seconds": time.perf_counter()-wall, "iterations": None if result.nit is None else int(result.nit),
            "constraints": len(b), "source_objective": float(result.fun) if result.fun is not None else None}
        if result.success:
            assert np.isfinite(result.x).all()
            body = inward_body(parent, result.x[:d])
            record["candidate_id"] = retain(body, ordinal)
            record["nominal_affine_positive_residual_count"] = int(np.count_nonzero(A@result.x[:d] > b))
            record["nominal_affine_max_positive_residual"] = float(np.maximum(A@result.x[:d]-b, 0).max())
            path = out/"solver_outputs"/("branch_"+str(ordinal).zfill(3)+".npz")
            path.parent.mkdir(exist_ok=True)
            np.savez_compressed(path, nominal_delta=result.x[:d], inequality_duals=result.ineqlin.marginals)
            record["solver_output"] = {"relative_path": str(path.relative_to(out)), **pin(path.read_bytes())}
        attempts.append(record)
        save(out/"attempts"/("branch_"+str(ordinal).zfill(3)+".json"), record)
        if (ordinal+1) % 16 == 0:
            print("union-r2 branches", ordinal+1, "distinct candidates", len(candidates), flush=True)
    lp_cost = dict(cpu_seconds=time.process_time()-lp_cpu, wall_seconds=time.perf_counter()-lp_wall,
                   LP_calls=len(attempts))
    validation_cpu, validation_wall = time.process_time(), time.perf_counter()
    exact_phi = [[F(float(x)) for x in row] for row in phi]
    for row in candidates:
        body = np.frombuffer((out/row["relative_path"]).read_bytes(), dtype="<f8").copy()
        row["saved_feature_validation"] = saved_feature_validation(parent, body, rows)
        beta = [F(float(x)) for x in body[MUTABLE]]
        violations, maximum = 0, F(0)
        for features, branches in zip(exact_phi, alternatives):
            z = sum((x*y for x, y in zip(features, beta)), F(0))
            errors = []
            for branch in branches:
                error = F(0)
                if branch["z_lower"] is not None:
                    error = max(error, F(branch["z_lower"])-z)
                if branch["z_upper"] is not None:
                    error = max(error, z-F(branch["z_upper"]))
                errors.append(error)
            best = min(errors)
            violations += best > 0
            maximum = max(maximum, best)
        row["exact_affine_union_check"] = {"violating_rows": violations, "maximum_residual": str(maximum),
            "passed": violations == 0, "actual_float_Actor_certificate": False}
    validation_cost = dict(cpu_seconds=time.process_time()-validation_cpu,
        wall_seconds=time.perf_counter()-validation_wall,
        saved_feature_parent_head_matvecs=len(rows)*len(candidates),
        saved_feature_candidate_head_matvecs=len(rows)*len(candidates), full_original_Actor_forwards=0)
    manifest = {"schema": "hepta.wsp.union-r2-candidate-manifest.v1", "protocol": pin((out/"R2_PROTOCOL_BEFORE_SOLVER.json").read_bytes()),
        "parent_identity": pin(parent.tobytes()), "mutable_indices": MUTABLE.tolist(), "protected_indices": PROTECTED.tolist(),
        "box": "1/16", "candidates": candidates, "original_Actor_validation_pending": True,
        "selection_or_adoption_performed": False, "confirmation_records_read": 0}
    save(out/"CANDIDATE_MANIFEST.json", manifest)
    summary = {"status": "completed", "source_pins": source_pins, "preparation": preparation,
        "lp_cost": lp_cost, "saved_feature_validation_cost": validation_cost,
        "LP_status_counts": {str(s): sum(r["status"] == s for r in attempts) for s in sorted({r["status"] for r in attempts})},
        "distinct_candidates_including_parent": len(candidates),
        "nonidentity_same_producer_head_passes": [r["candidate_id"] for r in candidates if not r["body_is_parent"] and r["saved_feature_validation"]["same_producer_joint_passed"]],
        "nonidentity_mixed_archived_head_passes": [r["candidate_id"] for r in candidates if not r["body_is_parent"] and r["saved_feature_validation"]["mixed_archived_reference_joint_passed"]],
        "exact_affine_union_passes": [r["candidate_id"] for r in candidates if r["exact_affine_union_check"]["passed"]],
        "actual_Actor_validation_pending": True, "new_confirmation_runs": 0, "confirmation_records_read": 0,
        "gradient_steps": 0, "direct_parameter_fitting": True, "production_changes": 0,
        "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
        "threadpool_discovery_available": THREADPOOL_DISCOVERY_AVAILABLE,
        "cpu_affinity_before": CPU_AFFINITY_BEFORE, "cpu_affinity_during": sorted(os.sched_getaffinity(0)) if CPU_AFFINITY_BEFORE else [],
        "threadpools": threadpool_info(), "cpu_seconds": time.process_time()-started_cpu,
        "wall_seconds": time.perf_counter()-started_wall}
    save(out/"SUMMARY.json", summary)
    print(canonical(summary), flush=True)


def main():
    def limited(signum, frame):
        raise RuntimeError("retained partial development-only run after resource signal "+str(signum))
    signal.signal(signal.SIGTERM, limited)
    signal.signal(signal.SIGXCPU, limited)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--development", type=Path, required=True)
    p.add_argument("--parent-head", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    try:
        run(args)
    except BaseException as error:
        args.output.mkdir(parents=True, exist_ok=True)
        save(args.output/"FAILURE.json", {"status": "failed_retained", "error": str(error),
            "traceback": traceback.format_exc(), "confirmation_records_read": 0, "new_confirmation_runs": 0})
        raise


if __name__ == "__main__":
    main()
