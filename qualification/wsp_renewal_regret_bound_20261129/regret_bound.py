"""Exact value-loss bound from one original, fixed-radius outer witness."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import numpy as np
from exact_dag_certificate import TERMINAL, pair, rational
import necessary_dual
import safe_q

MAX_BITS = 8192
OUTPUT_CAP = 1 << 20


def count(work, budget, name, amount=1):
    work[name] = work.get(name, 0) + amount
    budget()


def bounded(value):
    if not isinstance(value, Fraction) or max(value.numerator.bit_length(),
                                               value.denominator.bit_length()) > MAX_BITS:
        raise ValueError("bounded exact scalar")
    return value


def encode(value):
    if isinstance(value, Fraction):
        return pair(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def best_without(profile, target, forbidden, work, budget=lambda: None):
    """Rebuilt fixed-B profile; every other state's complete action set remains."""
    n, order, initial, _, terminal, edges, _, _ = profile["checked"]
    if (type(target) is not int or not 0 <= target < n or type(forbidden) is not int
            or forbidden not in profile["allowed"][target]):
        raise ValueError("original node/action identity")
    if len(profile["allowed"][target]) < 2:
        raise ValueError("no policy can avoid the sole allowed action")
    count(work, budget, "forbidden_DPs_attempted")
    values = [Fraction(0)] * n
    for node in reversed(order):
        count(work, budget, "forbidden_nodes_attempted")
        best = None
        for action in profile["allowed"][node]:
            if node == target and action == forbidden:
                continue
            if action in TERMINAL:
                value = bounded(terminal[node][action])
            else:
                value = Fraction(0)
                for probability, after, fee in edges[node][action - 1]:
                    count(work, budget, "forbidden_edge_terms_attempted")
                    difference = bounded(values[after] - fee)
                    product = bounded(probability * difference)
                    value = bounded(value + product)
                    count(work, budget, "forbidden_edge_terms_completed")
            count(work, budget, "forbidden_action_values")
            if best is None or value > best:
                best = value
        if best is None:
            raise ValueError("empty constrained action set")
        values[node] = best
        count(work, budget, "forbidden_nodes_completed")
    answer = values[initial]
    if answer > profile["values"][initial]:
        raise ArithmeticError("constrained Bellman value exceeds original upper")
    count(work, budget, "forbidden_DPs_completed")
    return answer


def certify(worlds, parent_q, multipliers, weights, expected_binding,
            work, budget=lambda: None):
    """Reconstruct original rows; delete only multipliers, never solve or rescale."""
    count(work, budget, "value_bound_audits_attempted")
    if len(weights) != len(worlds):
        raise ValueError("complete objective weights")
    exact_weights = [bounded(rational(value)) for value in weights]
    if any(value < 0 for value in exact_weights) or not any(exact_weights):
        raise ValueError("nonnegative nonzero fixed objective")
    data = necessary_dual.reconstruct(worlds, parent_q, multipliers, work, budget)
    profiles, matrix, rhs, identities, lam, support, binding = data
    if binding != expected_binding:
        raise ValueError("original input/source/rows/full-multiplier binding")
    original_work = {}
    work["original_dual"] = original_work
    original = safe_q.exact_dual(matrix, rhs, lam, parent_q, original_work, budget)
    by_id = {world["world_index"]: (profile, weight) for world, profile, weight
             in zip(worlds, profiles, exact_weights)}
    upper = Fraction(0)
    for profile, weight in zip(profiles, exact_weights):
        initial = profile["checked"][2]
        upper = bounded(upper + bounded(weight * bounded(profile["values"][initial])))
        count(work, budget, "weighted_upper_terms")
    cache, retained, kept = {}, np.zeros_like(lam), []
    for raw_index in support:
        index = int(raw_index)
        row = identities[index]
        key = row["world_index"], row["node"], row["winner"]
        profile, weight = by_id[key[0]]
        if key not in cache:
            without = best_without(profile, key[1], key[2], work, budget)
            old_upper = bounded(profile["values"][profile["checked"][2]])
            gap = bounded(old_upper - without)
            weighted_gap = bounded(weight * gap)
            if gap < 0:
                raise ArithmeticError("negative constrained loss")
            cache[key] = dict(world_index=key[0], node=key[1], winner=key[2],
                upper=old_upper, without_value=without, gap=gap, weighted_gap=weighted_gap)
        count(work, budget, "original_nonzero_rows_classified")
        if cache[key]["weighted_gap"] > 0:
            retained[index] = lam[index]
            kept.append(index)
    filtered_work = {}
    work["filtered_dual"] = filtered_work
    filtered = safe_q.exact_dual(matrix, rhs, retained, parent_q, filtered_work, budget)
    exclusion = bool(filtered["recorded_constraint_ball_excluded"])
    gap_floor = min((item["weighted_gap"] for item in cache.values()
                     if item["weighted_gap"] > 0), default=Fraction(0)) if exclusion else Fraction(0)
    if exclusion and (not kept or gap_floor <= 0):
        raise ArithmeticError("strict witness lacks positive regret rows")
    method_raw = Path(__file__).read_bytes()
    count(work, budget, "method_source_bytes_read", len(method_raw))
    record = dict(schema="hepta.fixed-b.quantitative-witness-bound.v1",
        status="STRICT_CONDITIONAL_VALUE_UPPER" if exclusion else "NO_QUANTITATIVE_EXCLUSION",
        original_binding=binding, method_sha256=hashlib.sha256(method_raw).hexdigest(),
        objective_weights=exact_weights, unconstrained_weighted_upper=upper,
        value_loss_lower_bound=gap_floor, shared_head_value_upper=bounded(upper-gap_floor),
        original_dual=original, filtered_dual=filtered, retained_rows=kept,
        retained_multiplier_sha256=necessary_dual.array_digest(retained),
        node_regrets=list(cache.values()), original_radius_unchanged=True,
        outer_enclosure_unchanged=True, multipliers_rescaled=False,
        global_value_bound_attained=False, source_authenticated=False,
        numerical_premises_authenticated=False, actual_head_validated=False,
        fresh_generalization_claim=False, model_forwards=0, neural_gradients=0,
        numerical_optimizer_calls=0, candidates=0, production_promotions=0)
    prospective = dict(work)
    prospective["value_bound_audits_completed"] = work.get("value_bound_audits_completed", 0) + 1
    record["work"] = prospective
    record = encode(record)
    encoded = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if len(encoded) > OUTPUT_CAP:
        raise ValueError("complete certificate cap includes final work")
    budget()
    work["value_bound_audits_completed"] = prospective["value_bound_audits_completed"]
    return record
