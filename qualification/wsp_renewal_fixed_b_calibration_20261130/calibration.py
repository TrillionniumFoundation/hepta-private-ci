"""Five fixed arms. Source/owner authority and actual head evaluation are external."""
from fractions import Fraction

import numpy as np

import ball_quadratic as quadratic
import fixed_b_targets

ARM_ORDER = ("KEEP", "RAW_DIRECT", "RAW_GD", "ALIGNED_DIRECT", "ALIGNED_GD")


def target_snapshot(graph, scores, work, budget):
    """Reuse the shared exact DP; exactly one F64 rounding per legal target."""
    target = fixed_b_targets.compute(graph, scores, work, budget)
    n = len(graph["states"])
    raw, aligned = np.zeros((n, 3), dtype="<f8"), np.zeros((n, 3), dtype="<f8")
    legal = np.asarray(graph["masks"], dtype="bool")[:, 1:4].copy()
    for node, values in enumerate(target["continuation"]):
        budget()
        terminal = target["terminal_winners"][node]
        shift = Fraction.from_float(float(scores[node, terminal])) - target["terminal_rewards"][node]
        for action, value in enumerate(values):
            if value is not None:
                raw[node, action] = float(value)
                aligned[node, action] = float(value + shift)
                work["legal_target_pairs_rounded_completed"] = work.get("legal_target_pairs_rounded_completed", 0) + 1
    if not np.isfinite(raw).all() or not np.isfinite(aligned).all():
        raise ArithmeticError("finite rounded targets")
    return dict(raw_q=raw, aligned_q=aligned, legal=legal, exact=target,
        raw_q_sha256=quadratic.words(raw), aligned_q_sha256=quadratic.words(aligned),
        source_authority_checked_here=False, exact_real_alignment_implies_f64_argmax=False)


def compare(parent_head, hidden, legal, raw, aligned, work, budget, prefix, emit):
    """Synchronous emit retains each completed arm before the next starts.

    An exception aborts this call without retry. Earlier arms and work remain in
    caller-owned prefix. An emit acknowledgement is not itself a durability proof.
    """
    quadratic.finite(parent_head, (4, 49))
    prefix.update(completed=False, stage="PREPARING", arms={},
        source_authority_checked_here=False, task_quality_evaluated_here=False,
        production_adoption=False, parent_head_sha256=quadratic.words(parent_head))
    try:
        problem = quadratic.prepare(parent_head[:3], hidden, legal, raw, aligned, work, budget)
        prefix["shared"] = dict(rows=problem["rows"], rows_by_action=[b["rows"] for b in problem["blocks"]],
            radius_squared=quadratic.fraction_pair(problem["radius2"]), numerical_radius=problem["radius"],
            gd_step_size=1.0/problem["L"], parent_q_sha256=quadratic.words(parent_head[:3]),
            gram_sha256=[quadratic.words(b["gram"]) for b in problem["blocks"]],
            target_cross_sha256=[quadratic.words(b["cross"]) for b in problem["blocks"]],
            eigenvalues_sha256=[quadratic.words(b["eigenvalues"]) for b in problem["blocks"]],
            clipped_negative_eigenvalues=[b["clipped"] for b in problem["blocks"]],
            eigen_residuals=[b["eigen_residual"] for b in problem["blocks"]],
            orthogonality_residuals=[b["orthogonality"] for b in problem["blocks"]])
        for name in ARM_ORDER:
            prefix["stage"] = name
            budget()
            if name == "KEEP":
                candidate, method = parent_head[:3].copy(), dict(status="KEEP", updates=0)
            else:
                target_index = int(name.startswith("ALIGNED"))
                solver = quadratic.direct if name.endswith("DIRECT") else quadratic.projected_gd
                candidate, method = solver(problem, target_index, work, budget)
            full = parent_head.copy(); full[:3] = candidate
            if full[3].tobytes() != parent_head[3].tobytes():
                raise ArithmeticError("B49 represented bytes changed")
            distance = quadratic.call(work, budget, "final_radius", lambda: quadratic.displacement_squared(parent_head[:3], candidate))
            if distance > problem["radius2"]:
                raise ArithmeticError("actual represented Q147 outside original ball")
            record = dict(method=method, fitting_losses=quadratic.losses(problem, candidate, work, budget),
                head_sha256=quadratic.words(full), q_sha256=quadratic.words(candidate),
                radius_squared=quadratic.fraction_pair(problem["radius2"]),
                edit_squared=quadratic.fraction_pair(distance), B49_bytes_unchanged=True,
                head=full, actual_strict_scores_evaluated=False)
            prefix["arms"][name] = record
            emit(name, record)
        budget()
        prefix.update(completed=True, stage="FIVE_FITTED_HEADS_RETAINED")
        return prefix
    except BaseException as error:
        prefix["error"] = dict(type=type(error).__name__, message=str(error))
        raise
