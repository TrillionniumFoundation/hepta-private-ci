"""Finite passive-model action intervals under explicit expansion/storage limits.

Intervals retain original mass and merge visible branches before minima.
An unresolved result has no action. No owner, effect, training or native call.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import heapq
from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    BudgetExceeded, COST, HOLD, MAX_BITS, Memory, Model, RESET, WRITE, transition,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import (
    MomentBelief, TagMoments, _event, _probability,
)

@dataclass(frozen=True)
class BoundedPlan:
    status: str
    action: int | None
    candidate: int
    lower: tuple
    upper: tuple
    candidate_gap_upper: F
    normalized_regret_upper: F | None
    positive_mass: bool
    stop_reason: str
    expanded_order: tuple
    counters: tuple

@dataclass
class _Node:
    rows: tuple
    memory: Memory
    payload: int
    remaining: int
    depth: int
    parent: int
    lower: tuple
    upper: tuple
    immediate: tuple = ()
    children: tuple = ()

def plan(model, belief, memory, payload, future_steps=0, discount=F(1), cost=COST,
         *, root_mass=F(1), epsilon=F(0), max_expansions=4096,
         max_nodes=100000, max_work=1000000, stop_when_decided=True):
    """Numeric/work failures return no plan; storage exhaustion retains bounds."""
    if not isinstance(model, Model) or not isinstance(belief, MomentBelief):
        raise ValueError("validated finite model and moment belief")
    if not isinstance(memory, Memory) or belief.payload_scale != model.payload_scale:
        raise ValueError("known actual memory and common scale")
    if (type(future_steps) is not int or future_steps not in (0, 1, 2)
            or type(payload) is not int or abs(payload) > model.payload_scale
            or max(abs(memory.first), abs(memory.latest)) > model.payload_scale
            or type(max_expansions) is not int or not 0 <= max_expansions <= 100000
            or type(max_nodes) is not int or not 1 <= max_nodes <= 100000
            or type(max_work) is not int or not 1 <= max_work <= 1000000
            or type(stop_when_decided) is not bool):
        raise ValueError("bounded horizon, payload, memory and budgets")
    for value in (discount, cost, root_mass, epsilon):
        _probability(value)
    by_tag = {}
    for edge in model.edges:
        by_tag.setdefault(edge.source, []).append(edge)
    if any(row.tag not in by_tag for row in belief.rows):
        raise ValueError("posterior tag absent from model")
    stats = dict(expansions=0, allocated_nodes=0, root_scaling_terms=0,
                 latent_edge_visits=0, loss_tag_terms=0, interval_child_terms=0,
                 node_allocations=0, heap_operations=0, work_units=0,
                 logical_node_row_references=0, peak_checked_scalar_bits=0)

    def charge(kind, count=1):
        stats[kind] += count
        stats["work_units"] += count
        if stats["work_units"] > max_work:
            raise BudgetExceeded("bounded planner logical work; no plan returned")

    def checked(value):
        size = max(value.numerator.bit_length(), value.denominator.bit_length())
        stats["peak_checked_scalar_bits"] = max(stats["peak_checked_scalar_bits"], size)
        if size > MAX_BITS:
            raise BudgetExceeded("bounded planner checked bits; no plan returned")
        return value

    for value in (discount, cost, root_mass, epsilon,
                  *(edge.probability for edge in model.edges),
                  *(v for row in belief.rows for v in row.values)):
        checked(value)
    stage_cap = checked(F(4, 5) + cost)
    horizons = tuple(checked(sum((discount ** j for j in range(r + 1)), F(0)))
                     for r in range(3))
    zero = (F(0),) * 3
    if not root_mass:
        return BoundedPlan("formal_zero", HOLD, HOLD, zero, zero, F(0), None,
                           False, "zero_measure", (), tuple(sorted(stats.items())))
    rows = []
    for row in belief.rows:
        charge("root_scaling_terms", 7)
        rows.append(TagMoments(row.tag, tuple(checked(root_mass * v) for v in row.values)))

    def make_node(current, actual, visible_payload, remaining, depth, parent):
        charge("node_allocations")
        mass = checked(sum((row.values[0] for row in current), F(0)))
        cap = checked(mass * stage_cap * horizons[remaining])
        stats["allocated_nodes"] += 1
        stats["logical_node_row_references"] += len(current)
        return _Node(current, actual, visible_payload, remaining, depth, parent,
                     zero, (cap,) * 3)

    nodes = [make_node(tuple(rows), memory, payload, future_steps, 0, -1)]
    frontier, expanded_order = [], []

    def enqueue(index):
        node = nodes[index]
        priority = checked(discount ** node.depth * node.upper[0])
        charge("heap_operations")
        heapq.heappush(frontier, (-priority, index))
    enqueue(0)

    def predict(current):
        branches = {}
        for row in current:
            for edge in by_tag[row.tag]:
                charge("latent_edge_visits")
                values = _event(row.values, edge.event, edge.payload)
                tags = branches.setdefault((edge.observation, edge.payload), {})
                old = tags.get(edge.target, (F(0),) * 7)
                tags[edge.target] = tuple(checked(a + edge.probability * b)
                    for a, b in zip(old, values, strict=True))
        return tuple((visible, tuple(TagMoments(tag, values)
                     for tag, values in sorted(tags.items())))
                     for visible, tags in sorted(branches.items()))

    def immediate(current, after, calls):
        value, mass = F(0), F(0)
        y, scale2 = int(after.valid), model.payload_scale ** 2
        for row in current:
            charge("loss_tag_terms")
            w, vf, mf, sf, vl, ml, sl = row.values
            mass = checked(mass + w)
            for x, valid, mean, second in ((after.first, vf, mf, sf),
                                           (after.latest, vl, ml, sl)):
                numeric = (x * x * w - 2 * x * mean + second) / scale2
                value = checked(value + (numeric + y*w + valid - 2*y*valid) / 10)
        return checked(value + mass * cost * calls / 5)

    def refresh(index):
        while index >= 0:
            node = nodes[index]
            lower, upper = list(node.immediate), list(node.immediate)
            for action, children in enumerate(node.children):
                for child in children:
                    charge("interval_child_terms")
                    lower[action] = checked(lower[action] + discount * min(nodes[child].lower))
                    upper[action] = checked(upper[action] + discount * min(nodes[child].upper))
            if not all(old_l <= lo <= hi <= old_u for old_l, lo, hi, old_u in
                       zip(node.lower, lower, upper, node.upper, strict=True)):
                raise ArithmeticError("interval inclusion or monotonicity broken")
            node.lower, node.upper = tuple(lower), tuple(upper)
            index = node.parent

    def expand(index):
        node = nodes[index]
        successors = tuple(transition(node.memory, a, node.payload) for a in (HOLD, WRITE, RESET))
        values = tuple(immediate(node.rows, after, calls) for after, calls in successors)
        branches = predict(node.rows) if node.remaining and discount else ()
        if len(nodes) + 3 * len(branches) > max_nodes:
            return False
        proposed, children = [], []
        for after, _ in successors:
            ids = []
            for (_, next_payload), current in branches:
                ids.append(len(nodes) + len(proposed))
                proposed.append(make_node(current, after, next_payload, node.remaining-1,
                                          node.depth+1, index))
            children.append(tuple(ids))
        nodes.extend(proposed)
        node.immediate, node.children = values, tuple(children)
        charge("expansions")
        expanded_order.append(index)
        refresh(index)
        for child in range(len(nodes) - len(proposed), len(nodes)):
            enqueue(child)
        return True

    def decision():
        node = nodes[0]
        candidate = min(range(3), key=node.upper.__getitem__)
        gap = checked(node.upper[candidate] - min(node.lower))
        exact = all(node.upper[candidate] < node.lower[b] if b < candidate
                    else node.upper[candidate] <= node.lower[b]
                    for b in range(3) if b != candidate)
        if exact:
            return "exact_action", candidate, candidate, gap, F(0)
        bound = checked(gap / root_mass)
        if epsilon and gap <= checked(epsilon * root_mass):
            return "epsilon_action", candidate, candidate, gap, bound
        return "unresolved", None, candidate, gap, bound

    reason = "expansion_limit"
    while frontier:
        if stop_when_decided and decision()[1] is not None:
            reason = "action_decided"
            break
        if stats["expansions"] >= max_expansions:
            break
        charge("heap_operations")
        _, index = heapq.heappop(frontier)
        if not expand(index):
            reason = "storage_limit"
            break
    else:
        reason = "tree_exhausted"
    status, action, candidate, gap, regret = decision()
    return BoundedPlan(status, action, candidate, nodes[0].lower, nodes[0].upper,
                       gap, regret, True, reason, tuple(expanded_order), tuple(sorted(stats.items())))
