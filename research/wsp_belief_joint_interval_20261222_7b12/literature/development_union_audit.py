"""Only saved development rows, parent head and pinned interval source are read."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
import numpy as np


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def contains(iv, value):
    x = F(float(value))
    return ((x > iv.lower if iv.lower_open else x >= iv.lower)
            and (x < iv.upper if iv.upper_open else x <= iv.upper))


def encode(iv):
    return dict(lower=str(iv.lower), upper=str(iv.upper),
                lower_open=iv.lower_open, upper_open=iv.upper_open)


def origin_residual(iv, offset):
    lower, upper = iv.project(-1), iv.project(2)
    if lower is None or upper is None:
        return None
    residuals = [0.]
    if lower > 0:
        residuals.append(math.log(lower/(1-lower))-offset)
    if upper < 1:
        residuals.append(offset-math.log(upper/(1-upper)))
    return max(residuals)


def audit(development, parent_path, interval_path):
    cpu, wall = time.process_time(), time.perf_counter()
    sources = {str(p): pin(p) for p in (parent_path, interval_path)}
    assert sources[str(interval_path)]["sha256"] == "d508643e20be33c4650f199d58aa5cfe4ca147481ea1fbd7bb816ea8fdfce4f6"
    spec = importlib.util.spec_from_file_location("frozen_intervals", interval_path)
    M = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = M
    spec.loader.exec_module(M)
    rows = []
    for path in sorted(development.glob("constraint_rows_*.json.gz")):
        sources[str(path)] = pin(path)
        rows.extend(json.loads(gzip.decompress(path.read_bytes())))
    assert len(rows) == 466
    parent = np.frombuffer(parent_path.read_bytes(), dtype="<f8").copy()
    assert parent.shape == (196,)
    weights, bias = parent[:192].reshape(4, 48), parent[192:]
    beta = np.r_[parent[144:192], parent[195]]
    path = development/"fit_numeric_system.npz"
    sources[str(path)] = pin(path)
    with np.load(path, allow_pickle=False) as npz:
        b, phi, target = npz["b"].copy(), npz["phi"].copy(), npz["target"].copy()
    assert np.array_equal(phi, np.asarray([r["phi"] for r in rows]))
    counts = dict(rows=466, teacher_changes_parent_action=0, teacher_selected_interval_excludes_parent=0,
        at_least_two_nonempty_safe_branches=0, union_includes_saved_parent_probability=0,
        selected_interval_reconstructed_exactly=0, parent_head_probability_bit_matches_saved=0,
        union_zero_float_logit_feasible=0, union_zero_max_residual_above_1e_12=0)
    details, p_error = [], 0.
    for index, row in enumerate(rows):
        out = weights @ np.asarray(row["phi"][:-1]) + bias
        recomputed = float(1/(1+np.exp(-np.clip(out[3], -700, 700))))
        p0, fixed, legal = float(row["parent"]), [0., *out[:3].tolist()], row["mask"]
        p_error = max(p_error, abs(recomputed-p0))
        counts["parent_head_probability_bit_matches_saved"] += int(F(recomputed) == F(p0))
        action = M.first_legal(M.decoded_q(fixed, p0), legal)
        lower, upper = F(row["q_lower"]), F(row["q_upper"])
        brier = M.robust_brier_interval(p0, lower, upper)
        targets = [action] if action < 4 else [a for a in (4, 5) if legal[a] and
            (a == action or a == 5 and lower >= F(1, 2) or a == 4 and upper <= F(1, 2))]
        chosen = row["interval"]
        iv = M.Interval(F(chosen["lower"]), F(chosen["upper"]), chosen["lower_open"], chosen["upper_open"])
        rebuilt = M.action_interval(fixed, legal, row["target"]).intersect(brier)
        match, excluded = encode(rebuilt) == chosen, not contains(iv, p0)
        counts["selected_interval_reconstructed_exactly"] += int(match)
        counts["teacher_changes_parent_action"] += int(action != row["target"])
        counts["teacher_selected_interval_excludes_parent"] += int(excluded)
        branches, offset = [], float(np.asarray(row["phi"]) @ beta)
        for a in targets:
            iv = M.action_interval(fixed, legal, a).intersect(brier)
            residual = origin_residual(iv, offset)
            if iv.empty or residual is None:
                continue
            branches.append(dict(action=a, probability_interval=encode(iv),
                contains_saved_parent_probability=contains(iv, p0), zero_float_logit_residual=residual))
        assert branches
        residual = min(r["zero_float_logit_residual"] for r in branches)
        counts["at_least_two_nonempty_safe_branches"] += int(len(branches) > 1)
        counts["union_includes_saved_parent_probability"] += int(any(r["contains_saved_parent_probability"] for r in branches))
        counts["union_zero_float_logit_feasible"] += int(residual == 0)
        counts["union_zero_max_residual_above_1e_12"] += int(residual > 1e-12)
        details.append(dict(development_row=index, world_id=row["world_id"], state_index=row["state_index"],
            parent_action=action, teacher_target=row["target"], parent_probability=str(F(p0)),
            reconstructed_probability=str(F(recomputed)), teacher_selected_interval_excludes_parent=excluded,
            selected_interval_reconstructed_exactly=match, selected_interval=chosen,
            safe_branches=branches, union_zero_float_logit_residual=residual))
    positive = np.maximum(-b, 0)
    return dict(schema="hepta.wsp.development_safe_branch_union_audit.v2", source_pins=sources,
        phase="exploratory development-only analysis; prior confirmation results already known",
        confirmation_records_read=0, confirmation_feedback_used_for_fitting=0,
        investigators_blind_to_prior_confirmation_results=False,
        full_model_forwards=0, saved_feature_head_matvecs=466, optimizer_steps=0, solver_calls=0,
        new_parameter_candidates=0, training_runs=0, new_confirmation_runs=0, frozen_program_modified=False,
        counts=counts, maximum_reconstructed_parent_probability_difference=p_error,
        original_fixed_branch_at_zero=dict(positive_float_logit_constraints=int(np.count_nonzero(positive)),
            residual_above_1e_12=int(np.count_nonzero(positive > 1e-12)),
            maximum_float_logit_residual=float(positive.max()), zero_teacher_abs_loss=float(np.abs(target).mean())),
        union_at_zero=dict(maximum_best_branch_float_logit_residual=max(r["union_zero_float_logit_residual"] for r in details)),
        diagnostic_1e_12_is_not_an_acceptance_tolerance=True, numerical_MILP_feasibility_claimed=False,
        source_policy="development constraint rows and numeric system, parent head, pinned frozen interval module only",
        recovery_note="Read-only audit restored after shared scratch cleanup; original scientific run never repeated.",
        rows=details, cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        python=sys.version, numpy=np.__version__)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--development", type=Path, required=True)
    p.add_argument("--parent-head", type=Path, required=True)
    p.add_argument("--interval-module", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    result = audit(a.development, a.parent_head, a.interval_module)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("rows", "source_pins")}))


if __name__ == "__main__":
    main()
