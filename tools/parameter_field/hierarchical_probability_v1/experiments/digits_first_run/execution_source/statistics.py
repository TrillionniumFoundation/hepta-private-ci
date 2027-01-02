"""Current-parent responsibilities, raw shard sums and sparse global convex gaps.

Imported summaries are conditional inputs. merge_summaries checks identity and
coverage, not honest remote computation. verify_summary recomputes the data.
"""
from dataclasses import dataclass
from .arithmetic import ONE, ZERO, PROFILE, identity, require
from .model import Model, MAX_TOKENS

MAX_SAMPLES = 131072


@dataclass(frozen=True, slots=True)
class Dataset:
    rows: tuple
    model_tree: str
    components: int
    identity: str

    @classmethod
    def build(cls, model, rows, budget):
        require(type(model) is Model and type(rows) in (list, tuple), "dataset input")
        require(0 <= len(rows) <= MAX_SAMPLES, "sample count")
        result, parts = [], [PROFILE, "dataset", model.tree.identity, len(model.rows), len(rows)]
        for row in rows:
            require(type(row) in (list, tuple) and len(row) == 3, "sample shape")
            gates, token, weight = row
            require(type(gates) in (list, tuple) and len(gates) == len(model.rows), "gate shape")
            gates = tuple(budget.value(v, input_value=True) for v in gates)
            weight = budget.value(weight, input_value=True)
            require(weight >= ZERO and all(v >= ZERO for v in gates), "negative sample")
            require(budget.total(gates) == ONE, "gate simplex")
            model.tree.token_path(token)
            result.append((gates, token, weight))
            parts.extend((*gates, token, weight))
        return cls(tuple(result), model.tree.identity, len(model.rows), identity(parts))


@dataclass(frozen=True, slots=True)
class Summary:
    parent: str
    dataset: str
    indices: tuple
    counts: tuple
    weight: object


def check_summary(model, summary, budget):
    require(type(summary) is Summary and summary.parent == model.identity, "stale summary parent")
    require(type(summary.indices) is tuple and len(summary.indices) <= MAX_SAMPLES,
            "summary index shape")
    require(all(type(i) is int and 0 <= i < MAX_SAMPLES for i in summary.indices), "summary index")
    require(tuple(sorted(set(summary.indices))) == summary.indices, "summary index order")
    require(type(summary.counts) is tuple and len(summary.counts) <= MAX_TOKENS, "summary shape")
    weight, previous = budget.value(summary.weight), -1
    require(weight >= ZERO, "negative weight")
    values = []
    for item in summary.counts:
        require(type(item) is tuple and len(item) == 2, "count entry")
        token, row = item
        model.tree.token_path(token)
        require(token > previous and type(row) is tuple and len(row) == len(model.rows),
                "count ordering or shape")
        previous = token
        for value in row:
            value = budget.value(value)
            require(value >= ZERO, "negative count")
            values.append(value)
    require(budget.total(values) == weight, "count mass")


def count_shard(model, data, indices, budget):
    require(type(data) is Dataset and data.model_tree == model.tree.identity
            and data.components == len(model.rows), "dataset model mismatch")
    require(type(indices) in (list, tuple) and len(indices) <= len(data.rows), "shard size")
    require(all(type(i) is int and 0 <= i < len(data.rows) for i in indices), "shard index")
    require(len(set(indices)) == len(indices), "duplicate sample")
    counts, total = {}, ZERO
    for index in sorted(indices):
        gates, token, weight = data.rows[index]
        total = budget.add(total, weight)
        if weight == ZERO:
            continue
        values = tuple(budget.mul(gate, model.leaf_probability(j, token, budget))
                       for j, gate in enumerate(gates))
        denominator = budget.total(values)
        require(denominator > ZERO, "zero model probability")
        old = counts.get(token, (ZERO,) * len(model.rows))
        counts[token] = tuple(budget.add(c, budget.div(budget.mul(weight, p), denominator))
                              for c, p in zip(old, values))
    return Summary(model.identity, data.identity, tuple(sorted(indices)),
                   tuple(sorted(counts.items())), total)


def merge_summaries(model, data, summaries, budget):
    require(type(summaries) in (list, tuple) and 1 <= len(summaries) <= 64, "shard count")
    covered, counts, total = [], {}, ZERO
    for summary in summaries:
        check_summary(model, summary, budget)
        require(summary.dataset == data.identity, "different dataset")
        covered.extend(summary.indices)
        require(len(covered) <= len(data.rows), "excess coverage")
        total = budget.add(total, summary.weight)
        for token, row in summary.counts:
            old = counts.get(token, (ZERO,) * len(model.rows))
            counts[token] = tuple(budget.add(a, b) for a, b in zip(old, row))
    require(sorted(covered) == list(range(len(data.rows))), "incomplete or repeated coverage")
    require(total == budget.total(row[2] for row in data.rows), "global weight mismatch")
    return Summary(model.identity, data.identity, tuple(sorted(covered)),
                   tuple(sorted(counts.items())), total)


def verify_summary(model, data, summary, budget):
    """Full current-parent recomputation; no identity-only acceptance."""
    actual = count_shard(model, data, tuple(range(len(data.rows))), budget)
    require(summary == actual, "counts disagree with current data")
    return actual


def global_gap(model, summary, budget):
    """Exact gap conditional on these being the actual current-parent counts."""
    check_summary(model, summary, budget)
    if summary.weight == ZERO:
        return {"status": "zero_weight_no_op", "raw_gap": None, "mean_gap": None,
                "active_internal_nodes": 0}
    active, costs = set(), [dict() for _ in model.rows]
    for token, row in summary.counts:
        active.update(node for node, _ in model.tree.token_path(token))
        leaf = model.tree.leaves[token]
        for j, count in enumerate(row):
            costs[j][leaf] = budget.div(-count, model.leaf_probability(j, token, budget))
    root_sum = ZERO
    for component in costs:
        for node in sorted(active, reverse=True):
            child_costs = tuple(component.get(child, ZERO) for child in model.tree.children[node])
            minimum = child_costs[0]
            for value in child_costs[1:]:
                if budget.compare(value, minimum) < 0:
                    minimum = value
            floor = model.tree.deltas[node]
            remainder = budget.sub(ONE, budget.mul(floor, len(child_costs)))
            component[node] = budget.add(budget.mul(floor, budget.total(child_costs)),
                                         budget.mul(remainder, minimum))
        root_sum = budget.add(root_sum, component.get(0, ZERO))
    gap = budget.sub(-summary.weight, root_sum)
    require(gap >= ZERO, "inconsistent negative global gap")
    return {"status": "conditional_exact_gap", "raw_gap": gap,
            "mean_gap": budget.div(gap, summary.weight), "active_internal_nodes": len(active)}
