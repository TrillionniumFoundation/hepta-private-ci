"""Bounded count intervals for fixed rational gates and one immutable parent.

Each row's exact responsibility is enclosed on a dyadic grid before aggregation.
Weights in this profile have at most 64 numerator bits and a dyadic denominator
at most 2**32. The producer has exact total mass by largest-remainder allocation.
Directed rounding at every leaf and internal node also bounds the gap's shared
denominator. Individual exact path calculations still obey the common Budget.
The intervals enclose the supplied rational-gate objective, not Gaussian exp or
untrusted remote data. Imported records need verify_interval_summary.
"""
from dataclasses import dataclass
from functools import cmp_to_key

from .arithmetic import ONE, ZERO, require
from .model import Model
from .statistics import (Dataset, Summary, MAX_SAMPLES, check_summary, merge_summaries)


@dataclass(frozen=True, slots=True)
class IntervalSummary:
    parent: str
    dataset: str
    indices: tuple
    precision: int
    lower: tuple
    upper: tuple
    producer: Summary
    weight: object


def _precision(value):
    require(type(value) is int and 1 <= value <= 128, "count interval precision")
    return value


def _dyadic(value, exponent):
    denominator = value.denominator
    return denominator <= 1 << exponent and denominator & (denominator - 1) == 0


def _weight(value, budget):
    value = budget.value(value)
    require(value >= ZERO and value.numerator.bit_length() <= 64 and _dyadic(value, 32),
            "interval weight needs 64-bit numerator and dyadic denominator <= 2**32")
    return value


def _directed(value, precision, upward, budget):
    scaled = budget.mul(value, 1 << precision)
    numerator = (-(-scaled.numerator // scaled.denominator) if upward
                 else scaled.numerator // scaled.denominator)
    return budget.div(numerator, 1 << precision)


def _enclose_responsibilities(values, denominator, precision, budget):
    scale = 1 << precision
    low, high, tails = [], [], []
    for value in values:
        scaled = budget.mul(budget.div(value, denominator), scale)
        floor = scaled.numerator // scaled.denominator
        ceiling = -(-scaled.numerator // scaled.denominator)
        low.append(floor)
        high.append(ceiling)
        tails.append(budget.sub(scaled, floor))
    remaining = scale - sum(low)
    require(0 <= remaining < len(values), "responsibility rounding mass")

    def comparison(i, j):
        order = budget.compare(tails[j], tails[i])
        return order if order else (i > j) - (i < j)

    order = sorted(range(len(values)), key=cmp_to_key(comparison))
    produced = list(low)
    for index in order[:remaining]:
        produced[index] += 1
    require(sum(produced) == scale and
            all(lo <= p <= hi for lo, p, hi in zip(low, produced, high)),
            "responsibility rounding enclosure")
    return tuple(tuple(budget.div(v, scale) for v in row) for row in (low, produced, high))


def _add_row(mapping, token, row, budget):
    old = mapping.get(token, (ZERO,) * len(row))
    mapping[token] = tuple(budget.add(a, b) for a, b in zip(old, row))


def interval_count_shard(model, data, indices, precision, budget):
    """Compute rigorous dyadic count enclosures before denominator growth."""
    precision = _precision(precision)
    require(type(model) is Model and type(data) is Dataset
            and data.model_tree == model.tree.identity and data.components == len(model.rows),
            "interval dataset model mismatch")
    require(type(indices) in (list, tuple) and len(indices) <= len(data.rows), "interval shard size")
    require(all(type(i) is int and 0 <= i < len(data.rows) for i in indices), "interval shard index")
    require(len(set(indices)) == len(indices), "interval duplicate sample")
    lower, producer, upper, weight = {}, {}, {}, ZERO
    for index in sorted(indices):
        gates, token, raw_weight = data.rows[index]
        raw_weight = _weight(raw_weight, budget)
        weight = budget.add(weight, raw_weight)
        if raw_weight == ZERO:
            continue
        values = tuple(budget.mul(gate, model.leaf_probability(j, token, budget))
                       for j, gate in enumerate(gates))
        denominator = budget.total(values)
        require(denominator > ZERO, "interval zero model probability")
        lo, mid, hi = _enclose_responsibilities(values, denominator, precision, budget)
        for target, row in ((lower, lo), (producer, mid), (upper, hi)):
            _add_row(target, token, tuple(budget.mul(raw_weight, x) for x in row), budget)
    indices = tuple(sorted(indices))
    selected = Summary(model.identity, data.identity, indices, tuple(sorted(producer.items())), weight)
    result = IntervalSummary(model.identity, data.identity, indices, precision,
                             tuple(sorted(lower.items())), tuple(sorted(upper.items())), selected, weight)
    check_interval_summary(model, result, budget)
    return result


def check_interval_summary(model, summary, budget):
    """Check finite shape, same-parent binding and the producer's mass invariant."""
    require(type(summary) is IntervalSummary, "interval summary type")
    _precision(summary.precision)
    check_summary(model, summary.producer, budget)
    require(summary.parent == model.identity == summary.producer.parent
            and summary.dataset == summary.producer.dataset
            and summary.indices == summary.producer.indices, "interval summary binding")
    weight = budget.value(summary.weight)
    require(weight == summary.producer.weight and _dyadic(weight, 32)
            and budget.compare(weight, MAX_SAMPLES * (1 << 64)) < 0,
            "interval weight mismatch or profile bound")
    require(type(summary.lower) is tuple and type(summary.upper) is tuple
            and len(summary.lower) == len(summary.upper) == len(summary.producer.counts),
            "interval count shape")
    for lower, current, upper in zip(summary.lower, summary.producer.counts, summary.upper):
        require(type(lower) is tuple and len(lower) == 2 and type(upper) is tuple and len(upper) == 2,
                "interval count entry")
        require(lower[0] == current[0] == upper[0]
                and type(lower[1]) is tuple and type(upper[1]) is tuple
                and len(lower[1]) == len(upper[1]) == len(current[1]), "interval count coordinates")
        for lo, produced, hi in zip(lower[1], current[1], upper[1]):
            lo, hi = budget.value(lo), budget.value(hi)
            require(all(_dyadic(v, summary.precision + 32) for v in (lo, produced, hi)),
                    "interval counts must share a bounded dyadic grid")
            require(lo >= ZERO and budget.compare(lo, produced) <= 0
                    and budget.compare(produced, hi) <= 0 and budget.compare(hi, weight) <= 0,
                    "invalid count enclosure")


def merge_interval_summaries(model, data, summaries, budget):
    """Sum raw count enclosures with complete disjoint coverage, never average."""
    require(type(data) is Dataset and data.model_tree == model.tree.identity
            and data.components == len(model.rows), "interval merge dataset")
    require(type(summaries) in (list, tuple) and 1 <= len(summaries) <= 64, "interval shard count")
    lower, upper = {}, {}
    precision = _precision(summaries[0].precision) if type(summaries[0]) is IntervalSummary else None
    for summary in summaries:
        check_interval_summary(model, summary, budget)
        require(summary.precision == precision and summary.dataset == data.identity,
                "interval precision or dataset mismatch")
        for target, counts in ((lower, summary.lower), (upper, summary.upper)):
            for token, row in counts:
                _add_row(target, token, row, budget)
    produced = merge_summaries(model, data, tuple(s.producer for s in summaries), budget)
    result = IntervalSummary(model.identity, data.identity, produced.indices, precision,
                             tuple(sorted(lower.items())), tuple(sorted(upper.items())),
                             produced, produced.weight)
    check_interval_summary(model, result, budget)
    return result


def verify_interval_summary(model, data, summary, budget):
    """Recompute the entire declared dataset, not just a supplied count digest."""
    check_interval_summary(model, summary, budget)
    actual = interval_count_shard(model, data, tuple(range(len(data.rows))), summary.precision, budget)
    require(actual == summary, "interval counts disagree with current data")
    return actual


def count_error_bound(model, summary, budget):
    """An exact L1 bound E for producer counts relative to enclosed true counts."""
    check_interval_summary(model, summary, budget)
    error = ZERO
    for (_, lo), (_, current), (_, hi) in zip(summary.lower, summary.producer.counts, summary.upper):
        for low, produced, high in zip(lo, current, hi):
            left, right = budget.sub(produced, low), budget.sub(high, produced)
            error = budget.add(error, left if budget.compare(left, right) >= 0 else right)
    return error


def _linear_minimum(model, counts, budget, *, precision=None, upward=None):
    active, costs = set(), [dict() for _ in model.rows]
    for token, row in counts:
        active.update(node for node, _ in model.tree.token_path(token))
        leaf = model.tree.leaves[token]
        for j, count in enumerate(row):
            value = budget.div(-count, model.leaf_probability(j, token, budget))
            costs[j][leaf] = (value if precision is None
                             else _directed(value, precision, upward, budget))
    roots = ZERO
    for component in costs:
        for node in sorted(active, reverse=True):
            children = tuple(component.get(child, ZERO) for child in model.tree.children[node])
            minimum = children[0]
            for value in children[1:]:
                if budget.compare(value, minimum) < 0:
                    minimum = value
            floor = model.tree.deltas[node]
            remainder = budget.sub(ONE, budget.mul(floor, len(children)))
            value = budget.add(budget.mul(floor, budget.total(children)),
                               budget.mul(remainder, minimum))
            component[node] = (value if precision is None
                               else _directed(value, precision, upward, budget))
        roots = budget.add(roots, component.get(0, ZERO))
    return roots, len(active)


def _gap(model, summary, budget, precision):
    check_interval_summary(model, summary, budget)
    error = count_error_bound(model, summary, budget)
    if summary.weight == ZERO:
        require(not summary.producer.counts, "zero weight needs structural empty counts")
        return {"status": "zero_weight_no_op", "raw_lower": None, "raw_upper": None,
                "mean_lower": None, "mean_upper": None, "raw_count_l1_error": ZERO,
                "active_internal_nodes": 0}
    cost_at_lower, active = _linear_minimum(model, summary.lower, budget,
                                            precision=precision, upward=True)
    cost_at_upper, _ = _linear_minimum(model, summary.upper, budget,
                                     precision=precision, upward=False)
    low = budget.sub(-summary.weight, cost_at_lower)
    high = budget.sub(-summary.weight, cost_at_upper)
    require(high >= ZERO and budget.compare(low, high) <= 0, "inconsistent count gap bounds")
    low = max(ZERO, low)
    return {"status": "conditional_count_interval_gap", "raw_lower": low, "raw_upper": high,
            "mean_lower": budget.div(low, summary.weight),
            "mean_upper": budget.div(high, summary.weight), "raw_count_l1_error": error,
            "active_internal_nodes": active, "rounding_precision": precision}


def interval_global_gap(model, summary, budget, *, precision=None):
    """Directed dyadic gap enclosure; true W never comes from endpoint counts.

    The lower/upper gradients and every internal DP result are rounded outward
    to the same 2**-precision grid. The DP always uses the original tree floors,
    independently of the per-update retention constraints used by step().
    """
    require(type(summary) is IntervalSummary, "interval summary type")
    precision = _precision(summary.precision if precision is None else precision)
    return _gap(model, summary, budget, precision)


def interval_global_gap_exact(model, summary, budget):
    """Tiny-instance oracle without DP rounding; may refuse denominator growth."""
    return _gap(model, summary, budget, None)

