"""Mass-weighted finite MEM values without conditional branch normalization.

The public root is an already validated MomentBelief and an exact root mass.
Internal TagMoments retain that mass; no posterior MomentBelief is constructed.
Fixed scale divisions and Fraction arithmetic remain. No native or owner path.
"""

from dataclasses import dataclass
from fractions import Fraction as F

from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    BudgetExceeded, COST, HOLD, MAX_BITS, Memory, Model, RESET, WRITE, transition,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import (
    MomentBelief, TagMoments, _event, _probability,
)


@dataclass(frozen=True)
class UnnormalizedPlan:
    action: int
    costs: tuple
    counters: tuple


def plan(model, belief, memory, payload, future_steps=0, discount=F(1),
         cost=COST, *, root_mass=F(1), max_nodes=100000, max_work=1000000):
    """Return root_mass times the normalized exact costs, or explicitly reject.

    Positive root mass preserves action/tie order when computation succeeds.
    Zero mass returns three zero costs and HOLD after validating public inputs.
    Work and scalar-bit checks are declared checkpoints, not CPU/RAM/wall bounds.
    """
    if not isinstance(model, Model) or not isinstance(belief, MomentBelief):
        raise ValueError("declared finite model and validated root moments")
    if not isinstance(memory, Memory) or belief.payload_scale != model.payload_scale:
        raise ValueError("known actual Memory and matching scale contract")
    if (type(future_steps) is not int or future_steps not in (0, 1, 2)
            or type(payload) is not int or abs(payload) > model.payload_scale
            or type(max_nodes) is not int or not 1 <= max_nodes <= 100000
            or type(max_work) is not int or not 1 <= max_work <= 1000000
            or max(abs(memory.first), abs(memory.latest)) > model.payload_scale):
        raise ValueError("bounded horizon, payload, actual Memory and budgets")
    for value in (discount, cost, root_mass):
        _probability(value)
    by_tag = {}
    for edge in model.edges:
        by_tag.setdefault(edge.source, []).append(edge)
    if any(row.tag not in by_tag for row in belief.rows):
        raise ValueError("posterior tag absent from model")
    stats = dict(decision_nodes=0, latent_edge_visits=0, loss_tag_terms=0,
                 root_scaling_terms=0, work_units=0, peak_tag_rows=0,
                 peak_visible_branches=0, peak_live_tag_rows=0,
                 peak_checked_scalar_bits=0, conditional_moment_divisions=0,
                 equivalent_reference_normalization_sites=0)

    def charge(kind, count=1):
        stats[kind] += count
        stats["work_units"] += count
        if stats["decision_nodes"] > max_nodes or stats["work_units"] > max_work:
            raise BudgetExceeded("unnormalized planning budget; no action committed")

    def checked(value):
        size = max(value.numerator.bit_length(), value.denominator.bit_length())
        stats["peak_checked_scalar_bits"] = max(stats["peak_checked_scalar_bits"], size)
        if size > MAX_BITS:
            raise BudgetExceeded("checked scalar bit budget; no approximation")
        return value

    for value in (discount, cost, root_mass, *(edge.probability for edge in model.edges),
                  *(value for row in belief.rows for value in row.values)):
        checked(value)

    def predict(current):
        branches = {}
        for row in current:
            for edge in by_tag[row.tag]:
                charge("latent_edge_visits")
                moved = _event(row.values, edge.event, edge.payload)
                tags = branches.setdefault((edge.observation, edge.payload), {})
                previous = tags.get(edge.target, (F(0),) * 7)
                tags[edge.target] = tuple(checked(left + edge.probability * right)
                    for left, right in zip(previous, moved, strict=True))
        result = []
        # Merge all hidden origins sharing the visible pair before any minimum.
        for visible, tags in sorted(branches.items()):
            rows = tuple(TagMoments(tag, values) for tag, values in sorted(tags.items()))
            stats["equivalent_reference_normalization_sites"] += 7 * len(rows)
            stats["peak_tag_rows"] = max(stats["peak_tag_rows"], len(rows))
            result.append((visible, rows))
        stats["peak_visible_branches"] = max(stats["peak_visible_branches"], len(result))
        return result

    def immediate(current, after, calls):
        total, mass = F(0), F(0)
        y, scale_squared = int(after.valid), model.payload_scale ** 2
        for row in current:
            charge("loss_tag_terms")
            w, vf, mf, sf, vl, ml, sl = row.values
            mass = checked(mass + w)
            for value, valid, mean, second in (
                (after.first, vf, mf, sf), (after.latest, vl, ml, sl)
            ):
                numeric = (value * value * w - 2 * value * mean + second) / scale_squared
                validity = y * w + valid - 2 * y * valid
                total = checked(total + (numeric + validity) / 10)
        return checked(total + mass * cost * calls / 5)

    def solve(current, actual, visible_payload, remaining):
        nonlocal live
        charge("decision_nodes")
        if not current:
            return (F(0),) * 3
        successors, costs = [], []
        for action in (HOLD, WRITE, RESET):
            after, calls = transition(actual, action, visible_payload)
            successors.append(after)
            costs.append(immediate(current, after, calls))
        if remaining and discount:
            branches = predict(current)
            added = sum(len(rows) for _, rows in branches)
            live += added
            stats["peak_live_tag_rows"] = max(stats["peak_live_tag_rows"], live)
            for (_, next_payload), rows in branches:
                for action, after in enumerate(successors):
                    value = min(solve(rows, after, next_payload, remaining - 1))
                    # Child values already carry original mass: no second P(z).
                    costs[action] = checked(costs[action] + discount * value)
            live -= added
        return tuple(costs)

    root = []
    if root_mass:
        for row in belief.rows:
            charge("root_scaling_terms", 7)
            root.append(TagMoments(row.tag, tuple(checked(root_mass * value) for value in row.values)))
    root = tuple(root)
    live = len(root)
    stats["peak_tag_rows"] = stats["peak_live_tag_rows"] = live
    costs = solve(root, memory, payload, future_steps)
    stats["peak_live_moment_scalars"] = 7 * stats["peak_live_tag_rows"]
    return UnnormalizedPlan(min(range(3), key=costs.__getitem__), costs, tuple(sorted(stats.items())))
