"""Exact loss-threshold filtration of an authenticated, fixed-radius dual ray.

The outer caller authenticates A, b, lambda, the original parent, every
decision identity, and the complete prior forbidden-action Bellman record.
This module neither reconstructs nor certifies those external premises.
"""
from fractions import Fraction
import json
import math

COLS = 147
MAX_ROWS = 4096
MAX_SUPPORT = 64
MAX_BITS = 8192
OUTPUT_CAP = 1 << 20


def bounded(value):
    if not isinstance(value, Fraction) or max(
            value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError("bounded exact rational")
    return value


def pair(value):
    value = bounded(value)
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def unpack(value):
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("exact fraction object")
    n, d = value["numerator"], value["denominator"]
    if (type(n) is not str or type(d) is not str or not n or not d
            or len(n) > 2500 or len(d) > 2500
            or (n[1:] if n.startswith("-") else n).isdigit() is not True
            or d.isdigit() is not True or int(d) <= 0):
        raise ValueError("bounded integer fraction encoding")
    result = bounded(Fraction(int(n), int(d)))
    if pair(result) != value:
        raise ValueError("canonical reduced exact fraction required")
    return result


def finite(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("original finite Python binary64 word")
    return value


def decision(value):
    if (type(value) is not tuple or len(value) != 3
            or any(type(x) is not int for x in value)
            or value[0] < 0 or value[1] < 0 or not 0 <= value[2] < 6):
        raise ValueError("world, node, winner identity")
    return value


def filtrate(matrix, rhs, multipliers, parent_q, decision_keys, node_losses,
             work, budget=lambda: None):
    """Report every distinct positive cutoff; optimize only its retained ray.

    At cutoff c retain original lambda_i iff the authenticated weighted loss
    for avoiding its winner is >=c. Optimize t*lambda, t>=0, exactly.
    The admissible radius is unchanged: R=||parent_q||/2, R^2/2=||q||^2/8.
    """
    def count(name, amount=1):
        work[name] = work.get(name, 0) + amount
        budget()

    count("filtrations_attempted")
    rows = len(matrix)
    if (not 1 <= rows <= MAX_ROWS or len(rhs) != rows
            or len(multipliers) != rows or len(decision_keys) != rows
            or len(parent_q) != COLS or type(node_losses) is not dict):
        raise ValueError("complete fixed row and 147-coordinate extents")
    support = []
    for i in range(rows):
        count("input_rows_checked")
        if len(matrix[i]) != COLS:
            raise ValueError("147 columns")
        for value in matrix[i]:
            finite(value)
        finite(rhs[i])
        lam = finite(multipliers[i])
        if lam < 0:
            raise ValueError("nonnegative original multiplier")
        decision(decision_keys[i])
        if lam > 0:
            support.append(i)
    if not 1 <= len(support) <= MAX_SUPPORT:
        raise ValueError("bounded nonempty original support")
    needed = {decision_keys[i] for i in support}
    if set(node_losses) != needed:
        raise ValueError("exact support decision loss coverage")
    for key, value in node_losses.items():
        decision(key)
        if bounded(value) < 0:
            raise ValueError("nonnegative certified weighted loss")
    qnorm = Fraction()
    for value in parent_q:
        count("original_q_words_checked")
        qnorm = bounded(qnorm + bounded(Fraction(finite(value)) ** 2))
    threshold = bounded(qnorm / 8)
    buckets = {}
    for i in support:
        loss = node_losses[decision_keys[i]]
        if loss > 0:
            buckets.setdefault(loss, []).append(i)
    cuts = sorted(buckets)
    alpha = Fraction()
    vector = [Fraction()] * COLS
    contributions = {}
    for i in support:
        if node_losses[decision_keys[i]] <= 0:
            continue
        scale = Fraction(multipliers[i])
        a = bounded(scale * Fraction(rhs[i]))
        v = []
        for word in matrix[i]:
            count("weighted_row_products")
            v.append(bounded(scale * Fraction(word)))
        alpha = bounded(alpha + a)
        vector = [bounded(x + y) for x, y in zip(vector, v)]
        contributions[i] = (a, v)
    active = set(contributions)
    results = []
    best = Fraction()
    previous = None
    for cutoff in cuts:
        count("cutoffs_attempted")
        if previous is not None:
            for i in buckets[previous]:
                a, v = contributions[i]
                alpha = bounded(alpha - a)
                vector = [bounded(x - y) for x, y in zip(vector, v)]
                active.remove(i)
                count("original_rows_removed")
        beta = Fraction()
        for value in vector:
            count("squared_ray_components")
            beta = bounded(beta + bounded(value * value))
        unscaled = bounded(alpha - beta / 2)
        unbounded = beta == 0 and alpha > 0
        if alpha <= 0:
            scale = Fraction()
        elif beta > 0:
            scale = bounded(alpha / beta)
        else:
            # A finite exact witness suffices for the unbounded linear ray.
            scale = bounded((threshold + 1) / alpha)
        bound = bounded(bounded(scale * alpha) - bounded(scale * scale * beta) / 2)
        if not unbounded and bound < unscaled:
            raise ArithmeticError("optimized nonnegative ray worsened t=1")
        excluded = bound > threshold
        if excluded:
            best = max(best, cutoff)
        result = dict(cutoff=pair(cutoff), retained_rows=sorted(active),
            retained_decisions=len({decision_keys[i] for i in active}),
            alpha=pair(alpha), beta=pair(beta), unscaled_dual=pair(unscaled),
            exact_scale=pair(scale), witnessed_dual=pair(bound),
            ball_objective_bound=pair(threshold), ray_unbounded_above=unbounded,
            recorded_constraint_ball_excluded=excluded,
            value_loss_lower_bound=pair(cutoff if excluded else Fraction()))
        results.append(result)
        previous = cutoff
        count("cutoffs_completed")
    record = dict(schema="hepta.fixed-radius.loss-filtration.v1",
        status="STRICT_CONDITIONAL_VALUE_UPPER" if best > 0 else "NO_QUANTITATIVE_EXCLUSION",
        original_support_rows=support,
        original_positive_loss_rows=sorted(contributions),
        original_zero_loss_rows=sorted(set(support)-set(contributions)),
        all_distinct_positive_cutoffs_evaluated=len(cuts),
        best_value_loss_lower_bound=pair(best),
        ball_objective_bound=pair(threshold), cutoffs=results,
        original_radius_unchanged=True, original_outer_enclosure_unchanged=True,
        multipliers_rescaled_exactly=True, multiplier_rows_removed_only=True,
        optimality_scope="Largest certified cutoff in this finite nested family only.",
        original_source_authenticated=False, forbidden_losses_authenticated=False,
        ordered_f64_value_bound=False, global_value_bound_attained=False,
        fresh_generalization_claim=False, model_forwards=0, graph_DPs=0,
        neural_gradients=0, numerical_optimizer_calls=0, parameter_writes=0,
        production_promotions=0)
    prospective = dict(work)
    prospective["filtrations_completed"] = work.get("filtrations_completed", 0) + 1
    record["work"] = prospective
    raw = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if len(raw) > OUTPUT_CAP:
        raise ValueError("bounded complete exact certificate")
    budget()
    work["filtrations_completed"] = prospective["filtrations_completed"]
    return record
