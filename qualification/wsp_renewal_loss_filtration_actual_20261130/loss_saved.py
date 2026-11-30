"""Reuse complete prior forbidden-action values; no new Bellman or neural call."""
from fractions import Fraction
import json
import numpy as np
import ray_saved as prior
import loss_filtration as core


def losses(quantified, binding, identities, lam, hidden):
    if (quantified["schema"] != "hepta.fixed-b.quantitative-witness-bound.v1"
            or quantified["status"] != "STRICT_CONDITIONAL_VALUE_UPPER"
            or quantified["original_binding"] != binding
            or quantified["original_radius_unchanged"] is not True
            or quantified["outer_enclosure_unchanged"] is not True
            or quantified["multipliers_rescaled"] is not False):
        raise ValueError("original full quantitative binding")
    weight = Fraction(1, len(hidden))
    if quantified["objective_weights"] != [core.pair(weight)] * len(hidden):
        raise ValueError("same complete uniform world objective")
    by_key = {}
    for row in quantified["node_regrets"]:
        key = core.decision((row["world_index"], row["node"], row["winner"]))
        if key in by_key or key[0] not in hidden or not 0 <= key[1] < len(hidden[key[0]]):
            raise ValueError("unique original hidden/node regret identity")
        upper, without, gap, weighted = (core.unpack(row[name]) for name in
            ("upper", "without_value", "gap", "weighted_gap"))
        if gap < 0 or upper - without != gap or weighted != weight * gap:
            raise ValueError("exact forbidden-action weighted loss")
        by_key[key] = weighted
    keys = [core.decision((r["world_index"], r["node"], r["winner"])) for r in identities]
    support = [int(i) for i in np.flatnonzero(lam)]
    if set(by_key) != {keys[i] for i in support}:
        raise ValueError("complete original nonzero multiplier decisions")
    kept = [i for i in support if by_key[keys[i]] > 0]
    retained = np.zeros_like(lam)
    retained[kept] = lam[kept]
    if (kept != quantified["retained_rows"]
            or prior.array_hash(retained) != quantified["retained_multiplier_sha256"]):
        raise ValueError("same prior positive-loss multiplier words")
    upper = core.unpack(quantified["unconstrained_weighted_upper"])
    previous = core.unpack(quantified["value_loss_lower_bound"])
    if (previous <= 0 or upper - previous != core.unpack(quantified["shared_head_value_upper"])
            or previous != min((x for x in by_key.values() if x > 0), default=Fraction())):
        raise ValueError("original exact quantitative upper subtraction")
    return keys, by_key, upper, previous


def audit_saved(fit, parent, hidden, members, names, old_parent, necessary_raw,
                necessary_result, expected, method_sha, quantitative_raw,
                quantitative_receipt_result, quantitative_pin, work, budget=lambda: None):
    if fit != 53 or work.get("loss_filtration_parent_attempts", 0):
        raise ValueError("one frozen fit53 loss filtration")
    prior.count(work, budget, "loss_filtration_parent_attempts")
    if not 1 <= len(hidden) <= 32:
        raise ValueError("complete bounded original world family")
    old = prior.audit_saved(fit, parent, hidden, members, names, old_parent,
        necessary_raw, necessary_result, expected, method_sha,
        work.setdefault("prior_exact_recheck", {}), budget)
    if old["status"] != "JOINT_ALL_GRAPH_UPPER_EXCLUDED_BY_FIXED_RAY":
        raise ValueError("original strict exclusion before value filtration")
    if (dict(bytes=len(quantitative_raw), sha256=prior.digest(quantitative_raw)) != quantitative_pin
            or len(quantitative_raw) > 1 << 20):
        raise ValueError("complete original quantitative FIT bytes")
    previous_result = json.loads(quantitative_raw)
    if (prior.canonical(previous_result) != prior.canonical(quantitative_receipt_result)
            or previous_result["fit"] != 53
            or previous_result["status"] != "STRICT_CONDITIONAL_VALUE_UPPER"
            or previous_result["ordered_F64_evaluator_bound"] is not False
            or previous_result["multipliers_rescaled"] is not False):
        raise ValueError("original quantitative whole receipt/result identity")
    quantified = previous_result["quantitative"]
    if prior.proof(quantified["original_dual"]) != expected["original"]:
        raise ValueError("previous exact full original dual")
    system = json.loads(members[names["system"]])
    matrix = prior.rebuild(system["identities"], hidden, work, budget)
    rhs = prior.vectors(members[names["rhs"]], ("inner", "outer"), work, budget)["outer"]
    lam = prior.vectors(members[names["vectors"]], ("point", "multipliers"), work, budget)["multipliers"]
    binding = expected["binding"]
    if (prior.array_hash(matrix) != binding["matrix_sha256"]
            or prior.array_hash(rhs) != binding["outer_rhs_sha256"]
            or prior.array_hash(lam) != binding["multiplier_sha256"]):
        raise ValueError("original complete reconstructed words")
    keys, by_key, upper, previous = losses(quantified, binding, system["identities"], lam, hidden)
    new = core.filtrate(matrix.tolist(), rhs.tolist(), lam.tolist(),
        parent[:3].reshape(-1).tolist(), keys, by_key,
        work.setdefault("filtration", {}), budget)
    if not new["cutoffs"]:
        raise ValueError("original positive witness must yield at least one cutoff")
    first = new["cutoffs"][0]
    filtered = quantified["filtered_dual"]
    if (first["unscaled_dual"] != filtered["lower_bound"]
            or first["ball_objective_bound"] != filtered["original_ball_objective_bound"]
            or filtered["recorded_constraint_ball_excluded"] is not True
            or first["cutoff"] != core.pair(previous)
            or first["recorded_constraint_ball_excluded"] is not True):
        raise ValueError("original unscaled positive-loss dual and gap must match first")
    best = core.unpack(new["best_value_loss_lower_bound"])
    if best < previous:
        raise ArithmeticError("retained original t=1 witness was lost")
    prior.count(work, budget, "loss_filtration_parent_completions")
    return dict(fit=fit, status=new["status"], original_fixed_ray=old,
        original_quantitative_fit=quantitative_pin, original_binding=binding,
        old_value_loss_lower_bound=core.pair(previous),
        new_value_loss_lower_bound=core.pair(best),
        unconstrained_weighted_upper=core.pair(upper),
        shared_head_value_upper=core.pair(core.bounded(upper-best)),
        exact_gap_strictly_improved=best > previous, filtration=new,
        original_first_unscaled_dual_reverified=True,
        old_quantitative_result_unchanged=True, original_radius_unchanged=True,
        outer_enclosure_unchanged=True, multipliers_rescaled_exactly=True,
        mathematical_objective="Same exact uniform weighted value on the stored finite DAG.",
        ordered_F64_evaluator_bound=False, rounding_error_enclosure_added=False,
        original_quantitative_owner_authenticated=False,
        numerical_solver_calls=0, model_forwards=0, neural_gradients=0,
        new_graph_DPs=0, new_minimum_hit_DPs=0, parameter_writes=0, new_worlds=0,
        global_value_bound_attained=False, production_promotions=0)
