"""Exact finite, passive-world belief planning for first/latest MEM.

No generator, training artifact, trace, future realized event or observation is
read. A declared finite joint kernel supplies hypothetical visible branches.
This is a correctness reference, not the seven-moment/native production owner.
"""
from dataclasses import dataclass
from fractions import Fraction as F

HOLD, WRITE, RESET = range(3)
COST = F(167772, 1 << 24)
MAX_BITS = 4096


def rational(value, zero=False):
    if (not isinstance(value, F) or not (0 <= value <= 1 if zero else 0 < value <= 1)
            or max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS):
        raise ValueError("bounded exact rational probability required")


@dataclass(frozen=True, order=True)
class Memory:
    first: int = 0
    latest: int = 0
    valid: bool = False

    def __post_init__(self):
        if (type(self.first) is not int or type(self.latest) is not int or type(self.valid) is not bool
                or (not self.valid and (self.first != 0 or self.latest != 0))):
            raise ValueError("paired first/latest validity and zero invalid values")


@dataclass(frozen=True, order=True)
class Hidden:
    tag: int
    ideal: Memory

    def __post_init__(self):
        if type(self.tag) is not int or not 0 <= self.tag < 8 or not isinstance(self.ideal, Memory):
            raise ValueError("finite hidden tag and target memory")


@dataclass(frozen=True)
class Belief:
    mass: tuple

    def __post_init__(self):
        if type(self.mass) is not tuple or not 1 <= len(self.mass) <= 128:
            raise ValueError("one to 128 positive posterior atoms")
        previous = None
        for state, probability in self.mass:
            if not isinstance(state, Hidden) or (previous is not None and state <= previous):
                raise ValueError("unique sorted hidden support")
            rational(probability)
            previous = state
        if sum(p for _, p in self.mass) != 1:
            raise ValueError("normalized exact posterior")


@dataclass(frozen=True, order=True)
class Edge:
    source: int
    target: int
    event: int
    payload: int
    observation: int
    probability: F

    def __post_init__(self):
        if (any(type(x) is not int for x in (self.source, self.target, self.event, self.payload, self.observation))
                or not 0 <= self.source < 8 or not 0 <= self.target < 8
                or self.event not in (HOLD, WRITE, RESET) or not 0 <= self.observation < 16):
            raise ValueError("finite declared transition fields")
        rational(self.probability)


@dataclass(frozen=True)
class Model:
    edges: tuple
    payload_scale: int = 2048

    def __post_init__(self):
        if type(self.payload_scale) is not int or not 1 <= self.payload_scale <= 2048:
            raise ValueError("payload scale in 1..2048")
        if type(self.edges) is not tuple or not 1 <= len(self.edges) <= 64:
            raise ValueError("one to 64 immutable model edges")
        totals, identities = {}, set()
        for edge in self.edges:
            if not isinstance(edge, Edge) or abs(edge.payload) > self.payload_scale:
                raise ValueError("declared bounded payload")
            key = (edge.source, edge.target, edge.event, edge.payload, edge.observation)
            if key in identities:
                raise ValueError("duplicate model edge")
            identities.add(key)
            totals[edge.source] = totals.get(edge.source, F(0)) + edge.probability
        if any(p != 1 for p in totals.values()) or any(e.target not in totals for e in self.edges):
            raise ValueError("normalized complete transition kernel for every reachable tag")


class BudgetExceeded(ValueError):
    pass


def transition(memory, action, payload):
    if not isinstance(memory, Memory) or type(action) is not int or type(payload) is not int:
        raise ValueError("typed MEM transition")
    if action == HOLD:
        return memory, 2
    if action == WRITE:
        return Memory(memory.first if memory.valid else payload, payload, True), 4 if memory.valid else 5
    if action == RESET:
        return Memory(), 4
    raise ValueError("HOLD/WRITE/RESET action")


def loss(actual, ideal, scale):
    return (F((actual.first - ideal.first) ** 2 + (actual.latest - ideal.latest) ** 2, scale ** 2 * 10)
            + F(2 * (actual.valid != ideal.valid), 10))


@dataclass(frozen=True)
class Plan:
    action: int
    costs: tuple
    counters: tuple


def plan(model, belief, memory, payload, future_steps=0, discount=F(1), cost=COST,
         max_nodes=100000, max_work=1000000):
    """Exact h-extra-stage closed-loop plan, h=0/1/2; ties HOLD, WRITE, RESET.

    Future action choices see only (observation, payload) histories. The model
    is passive: chosen actions affect actual MEM, never the external kernel.
    Receding use commits only the returned current action, not hypothetical ones.
    """
    if not isinstance(model, Model) or not isinstance(belief, Belief) or not isinstance(memory, Memory):
        raise ValueError("validated model, posterior and actual MEM required")
    if (type(future_steps) is not int or future_steps not in (0, 1, 2)
            or type(payload) is not int or abs(payload) > model.payload_scale
            or type(max_nodes) is not int or not 1 <= max_nodes <= 100000
            or type(max_work) is not int or not 1 <= max_work <= 1000000):
        raise ValueError("bounded horizon, payload and work budget")
    rational(discount, zero=True)
    rational(cost, zero=True)
    by_tag = {}
    for edge in model.edges:
        by_tag.setdefault(edge.source, []).append(edge)
    for hidden, _ in belief.mass:
        if hidden.tag not in by_tag:
            raise ValueError("posterior tag absent from model")
    for state in [memory, *(hidden.ideal for hidden, _ in belief.mass)]:
        if max(abs(state.first), abs(state.latest)) > model.payload_scale:
            raise ValueError("memory values exceed declared payload bound")
    stats = dict(decision_nodes=0, latent_edge_visits=0, loss_terms=0, work_units=0,
                 peak_support=len(belief.mass), peak_visible_branches=0,
                 peak_live_posterior_atoms=len(belief.mass), peak_scalar_bits=0)
    live = len(belief.mass)

    def charge(kind, count=1):
        stats[kind] += count
        stats['work_units'] += count
        if stats['decision_nodes'] > max_nodes or stats['work_units'] > max_work:
            raise BudgetExceeded("finite planning budget; no action committed")

    def bits(value):
        size = max(value.numerator.bit_length(), value.denominator.bit_length())
        stats['peak_scalar_bits'] = max(stats['peak_scalar_bits'], size)
        if size > MAX_BITS:
            raise BudgetExceeded("exact scalar bit budget; no approximation applied")
        return value

    def predict(current):
        branches = {}
        for hidden, prior in current.mass:
            for edge in by_tag[hidden.tag]:
                charge('latent_edge_visits')
                ideal, _ = transition(hidden.ideal, edge.event, edge.payload)
                latent = Hidden(edge.target, ideal)
                # Merge indistinguishable latent paths BEFORE any future minimum.
                mass = branches.setdefault((edge.observation, edge.payload), {})
                mass[latent] = bits(mass.get(latent, F(0)) + prior * edge.probability)
        result = []
        for visible, mass in sorted(branches.items()):
            probability = bits(sum(mass.values(), F(0)))
            posterior = Belief(tuple((s, bits(p / probability)) for s, p in sorted(mass.items())))
            stats['peak_support'] = max(stats['peak_support'], len(posterior.mass))
            result.append((visible, probability, posterior))
        stats['peak_visible_branches'] = max(stats['peak_visible_branches'], len(result))
        return result

    def solve(current, actual, visible_payload, remaining):
        nonlocal live
        charge('decision_nodes')
        next_actual, costs = [], []
        for action in (HOLD, WRITE, RESET):
            after, calls = transition(actual, action, visible_payload)
            next_actual.append(after)
            charge('loss_terms', len(current.mass))
            costs.append(bits(sum((p * loss(after, s.ideal, model.payload_scale)
                                   for s, p in current.mass), F(0)) + cost * calls / 5))
        if remaining and discount:
            branches = predict(current)
            added = sum(len(posterior.mass) for _, _, posterior in branches)
            live += added
            stats['peak_live_posterior_atoms'] = max(stats['peak_live_posterior_atoms'], live)
            for (_, next_payload), probability, posterior in branches:
                for action, after in enumerate(next_actual):
                    value = min(solve(posterior, after, next_payload, remaining - 1))
                    costs[action] = bits(costs[action] + discount * probability * value)
            live -= added
        return tuple(costs)

    costs = solve(belief, memory, payload, future_steps)
    return Plan(min(range(3), key=costs.__getitem__), costs, tuple(sorted(stats.items())))
