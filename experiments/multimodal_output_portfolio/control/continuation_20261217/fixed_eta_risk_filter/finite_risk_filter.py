"""Exact finite risk filter; eta=ln(2), integer net root-unit rewards.
Synthetic-law reference only. No numerical/population/production authority.
"""
import hashlib
import json
from dataclasses import dataclass, field
from fractions import Fraction as F


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def integer(x, lo, hi, reason):
    need(type(x) is int and lo <= x <= hi, reason)


def fraction(x):
    need(type(x) is F and abs(x.numerator).bit_length() <= 2048
         and x.denominator.bit_length() <= 2048, "bounded exact fraction")


def tilt(reward):
    integer(reward, -16, 16, "integer reward exponent")
    return F(1, 1 << reward) if reward >= 0 else F(1 << -reward)


@dataclass
class Work:
    limit: int
    used: int = field(default=0, init=False)

    def __post_init__(self):
        integer(self.limit, 1, 1000000, "work limit domain")

    def tick(self, amount=1):
        integer(amount, 1, 1024, "work increment")
        need(self.used + amount <= self.limit, "work limit exhausted")
        self.used += amount


@dataclass(frozen=True)
class Kernel:
    states: int
    observations: int
    actions: int
    horizon: int
    costs: tuple
    masks: tuple
    terminal: tuple
    rows: tuple
    totals: tuple = field(init=False)
    minimum_suffix: tuple = field(init=False)
    identity: str = field(init=False)

    def __post_init__(self):
        for n in (self.states, self.observations, self.actions):
            integer(n, 1, 2, "dimension")
        integer(self.horizon, 1, 3, "horizon")
        for v in (self.costs, self.masks, self.terminal, self.rows):
            need(type(v) is tuple, "immutable tuple")
        need(len(self.costs) == self.actions, "cost shape")
        for c in self.costs:
            integer(c, 0, 3, "cost domain")
        need(len(self.masks) == self.horizon, "mask shape")
        for m in self.masks:
            integer(m, 1, (1 << self.actions) - 1, "mask domain")
        need(len(self.terminal) == self.states, "terminal shape")
        for g in self.terminal:
            integer(g, -4, 4, "terminal domain")
        need(len(self.rows) == self.horizon * self.states * self.actions, "row shape")
        totals = []
        for row in self.rows:
            need(type(row) is tuple and 1 <= len(row) <= 8, "atom row shape")
            keys, total = set(), 0
            for atom in row:
                need(type(atom) is tuple and len(atom) == 4, "atom shape")
                sp, reward, obs, count = atom
                integer(sp, 0, self.states - 1, "next state")
                integer(reward, -4, 4, "net reward")
                integer(obs, 0, self.observations - 1, "observation")
                integer(count, 1, 16, "positive atom count")
                need((sp, reward, obs) not in keys, "duplicate joint atom")
                keys.add((sp, reward, obs))
                total += count
            need(total <= 64, "row count total")
            totals.append(total)
        suffix = [0] * (self.horizon + 1)
        for k in range(self.horizon - 1, -1, -1):
            suffix[k] = suffix[k + 1] + min(self.costs[a] for a in range(self.actions)
                                          if self.masks[k] & (1 << a))
        payload = (self.states, self.observations, self.actions, self.horizon,
                   self.costs, self.masks, self.terminal, self.rows)
        raw = json.dumps(payload, separators=(",", ":"), allow_nan=False).encode()
        object.__setattr__(self, "totals", tuple(totals))
        object.__setattr__(self, "minimum_suffix", tuple(suffix))
        object.__setattr__(self, "identity", hashlib.sha256(raw).hexdigest())

    def legal(self, k, budget):
        integer(k, 0, self.horizon - 1, "decision layer")
        integer(budget, 0, 12, "observable budget")
        return tuple(a for a in range(self.actions)
                     if self.masks[k] & (1 << a)
                     and self.costs[a] + self.minimum_suffix[k + 1] <= budget)


@dataclass(frozen=True)
class Update:
    mode: str
    physical_probability: F
    denominator: F
    b: object
    risk: tuple
    budget: int

    @property
    def mass(self):
        return sum(self.risk, F(0))

    @property
    def beta(self):
        m = self.mass
        return tuple(v / m for v in self.risk) if m else None


def admit(model, k, b, risk, budget):
    need(type(model) is Kernel, "kernel type")
    integer(k, 0, model.horizon, "layer")
    integer(budget, 0, 12, "observable budget")
    for v in (b, risk):
        need(type(v) is tuple and len(v) == model.states, "belief shape")
        for x in v:
            fraction(x)
            need(x >= 0, "nonnegative belief")
    need(sum(b, F(0)) == 1, "physical belief normalization")
    need(all(x == 0 or b[i] > 0 for i, x in enumerate(risk)), "compatible support")


def reference_probabilities(model, q):
    need(type(q) is tuple and len(q) == model.observations, "reference shape")
    for x in q:
        fraction(x)
        need(x > 0, "positive reference probability")
    need(sum(q, F(0)) == 1, "reference normalization")


def aggregate(model, k, b, risk, a, obs, budget, work):
    admit(model, k, b, risk, budget)
    integer(k, 0, model.horizon - 1, "decision layer")
    integer(a, 0, model.actions - 1, "action")
    integer(obs, 0, model.observations - 1, "observation")
    need(a in model.legal(k, budget), "infeasible action")
    need(type(work) is Work, "work type")
    next_b, tilted = [F(0)] * model.states, [F(0)] * model.states
    for s in range(model.states):
        index = (k * model.states + s) * model.actions + a
        for sp, reward, seen, count in model.rows[index]:
            work.tick()
            if seen == obs:
                p = F(count, model.totals[index])
                next_b[sp] += b[s] * p
                tilted[sp] += risk[s] * p * tilt(reward)
    return tuple(next_b), tuple(tilted)


def physical_update(model, k, b, nu, a, obs, budget, work):
    next_b, tilted = aggregate(model, k, b, nu, a, obs, budget, work)
    need(sum(nu, F(0)) > 0, "positive physical risk mass")
    p = sum(next_b, F(0))
    need(p > 0, "zero physical observation")
    return Update("physical_nu", p, p, tuple(x / p for x in next_b),
                  tuple(x / p for x in tilted), budget - model.costs[a])


def reference_update(model, k, b, rho, a, obs, budget, q, work):
    reference_probabilities(model, q)
    next_b, tilted = aggregate(model, k, b, rho, a, obs, budget, work)
    p = sum(next_b, F(0))
    if not p:
        need(all(x == 0 for x in tilted), "zero-branch support invariant")
        return Update("reference_rho", p, q[obs], None, tilted, budget - model.costs[a])
    return Update("reference_rho", p, q[obs], tuple(x / p for x in next_b),
                  tuple(x / q[obs] for x in tilted), budget - model.costs[a])


def terminal_value(model, rho, work):
    work.tick(model.states)
    return sum((rho[s] * tilt(model.terminal[s]) for s in range(model.states)), F(0))


def dpp(model, k, b, rho, budget, q, work):
    """Only nonzero equal-support, viable-budget inputs guarantee a complete
    policy on physical-positive histories. Other cone inputs are value-only;
    zero risk returns are algebraic conventions, not empty-menu minima."""
    admit(model, k, b, rho, budget)
    reference_probabilities(model, q)
    need(type(work) is Work, "work type")
    work.tick()
    if not sum(rho, F(0)):
        return F(0), None
    if k == model.horizon:
        return terminal_value(model, rho, work), None
    actions = model.legal(k, budget)
    need(bool(actions), "no feasible continuation")
    best, tree = None, None
    for a in actions:
        value, children = F(0), []
        for obs in range(model.observations):
            u = reference_update(model, k, b, rho, a, obs, budget, q, work)
            child_value, child_tree = ((F(0), None) if not u.mass else
                dpp(model, k + 1, u.b, u.risk, u.budget, q, work))
            value += q[obs] * child_value
            children.append(child_tree)
        if best is None or value < best:
            best, tree = value, (a, tuple(children))
    return best, tree
