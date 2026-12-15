"""Bindings, unique terminal outcomes, resource charges and missing-result bounds.

This is an in-memory observer. It does not authenticate an external result source
or persist transactions. The production runtime owns those responsibilities.
"""
import hashlib
import json
from dataclasses import dataclass
from fractions import Fraction as F

from bound import alpha_for, centered, lower_gain, variance_gain


def digest(data):
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode()
    return hashlib.sha256(payload).hexdigest()


def check_hash(value):
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("expected SHA-256 hex digest")
    return value


def number(value):
    if isinstance(value, float) or isinstance(value, bool):
        raise ValueError("use an exact rational for declared charges and rewards")
    return F(value)


@dataclass(frozen=True)
class Costs:
    """Caps and exact prices use identical coordinates for both episode arms."""
    names: tuple
    caps: tuple
    prices: tuple
    fixed: F = F(0)

    def __post_init__(self):
        if not all(isinstance(x, tuple) for x in (self.names, self.caps, self.prices)):
            raise ValueError("cost vectors must be immutable")
        if len(set(self.names)) != len(self.names) or any(not isinstance(k, str) for k in self.names):
            raise ValueError("resource names must be distinct strings")
        if not len(self.names) == len(self.caps) == len(self.prices):
            raise ValueError("inconsistent resource coordinates")
        if any(type(v) is not int or v < 0 for v in self.caps):
            raise ValueError("invalid resource cap")
        if any(number(p) < 0 for p in (*self.prices, self.fixed)):
            raise ValueError("negative resource price")

    def bill(self, usage):
        if not isinstance(usage, tuple) or len(usage) != len(self.caps):
            raise ValueError("usage must use the declared resource coordinates")
        if any(type(v) is not int or not 0 <= v <= cap for v, cap in zip(usage, self.caps)):
            raise ValueError("episode exceeded the frozen common resource cap")
        return number(self.fixed) + sum((v*number(p) for v, p in zip(usage, self.prices)), F(0))

    @property
    def low(self):
        return -self.bill(self.caps)

    @property
    def high(self):
        return F(1) - number(self.fixed)

    @property
    def width(self):
        return self.high-self.low

    @property
    def sha(self):
        return digest([self.names, self.caps, [str(p) for p in self.prices], str(self.fixed)])


@dataclass(frozen=True)
class Manifest:
    parent: str
    child: str
    parent_state: str
    child_state: str
    engine: str
    environment: str
    costs: Costs
    task: str
    generation: int
    strata: int = 1
    total_alpha: F = F(1, 20)
    margin: F = F(0)
    reward_prediction: F = F(1, 2)
    gain_prediction: F = F(0)

    def __post_init__(self):
        for h in (self.parent, self.child, self.parent_state, self.child_state, self.engine, self.environment):
            check_hash(h)
        if not isinstance(self.task, str) or not self.task:
            raise ValueError("an external task identity is required")
        alpha_for(number(self.total_alpha), self.generation, self.strata)
        if number(self.margin) < 0:
            raise ValueError("the improvement margin cannot be negative")
        if not 0 <= number(self.reward_prediction) <= 1:
            raise ValueError("reward forecast must lie in [0,1]")
        if not -self.estimator_range <= number(self.gain_prediction) <= self.estimator_range:
            raise ValueError("gain forecast must lie in the estimator range")

    @property
    def center(self):
        return number(self.reward_prediction)+(self.costs.low+self.costs.high-1)/2

    @property
    def estimator_range(self):
        return 2*max(self.center-self.costs.low, self.costs.high-self.center)

    @property
    def alpha(self):
        return alpha_for(number(self.total_alpha), self.generation, self.strata)

    @property
    def sha(self):
        return digest([self.parent, self.child, self.parent_state, self.child_state,
                       self.engine, self.environment, self.costs.sha, self.task,
                       self.generation, self.strata, str(self.total_alpha), str(self.margin),
                       str(self.reward_prediction), str(self.gain_prediction)])


@dataclass(frozen=True)
class Ticket:
    index: int
    key: str
    arm: int
    manifest: str
    program: str
    initial_state: str

    @property
    def sha(self):
        return digest([self.index, self.key, self.arm, self.manifest, self.program, self.initial_state])


@dataclass(frozen=True)
class Receipt:
    ticket: str
    program: str
    initial_state: str
    reward: F
    usage: tuple
    trace: str
    final_state: str

    @property
    def sha(self):
        return digest([self.ticket, self.program, self.initial_state, str(self.reward),
                       self.usage, self.trace, self.final_state])


class Book:
    def __init__(self, manifest):
        self._manifest = manifest
        self.tickets = []
        self.by_key = {}
        self.by_ticket = {}
        self.values = []
        self.receipts = {}
        self.bills = {}
        self.utilities = {}
        self.closed = False

    @property
    def manifest(self):
        return self._manifest

    def issue(self, key, arm):
        # The runner samples the fair coin independently of the environment.
        # This observer validates and records it, it cannot establish independence.
        if type(arm) is not int or arm not in (0, 1):
            raise ValueError("expected a fair assignment bit")
        if not isinstance(key, str) or not key:
            raise ValueError("missing trial identity")
        if key in self.by_key:
            t = self.tickets[self.by_key[key]]
            if arm != t.arm:
                raise ValueError("a retry cannot change the arm")
            return t, False
        if self.closed:
            raise ValueError("assessment is closed to new trials")
        m = self.manifest
        ticket = Ticket(len(self.tickets)+1, key, arm, m.sha,
                        m.child if arm else m.parent, m.child_state if arm else m.parent_state)
        self.by_key[key] = len(self.tickets)
        self.by_ticket[ticket.sha] = len(self.tickets)
        self.tickets.append(ticket)
        self.values.append(-m.costs.width)
        return ticket, True

    def receive(self, receipt):
        # Every failure below precedes mutation. In particular over-budget results
        # cannot be clipped into a statistically legitimate trial.
        index = self.by_ticket.get(receipt.ticket)
        if index is None:
            raise ValueError("unknown dispatch")
        t = self.tickets[index]
        if receipt.program != t.program or receipt.initial_state != t.initial_state:
            raise ValueError("result is bound to a different program or state")
        for h in (receipt.trace, receipt.final_state):
            check_hash(h)
        r = number(receipt.reward)
        if not 0 <= r <= 1:
            raise ValueError("task return must lie in [0,1]")
        bill = self.manifest.costs.bill(receipt.usage)
        utility = r - bill
        value = centered(t.arm, utility, self.manifest.costs.low, self.manifest.costs.high)
        if index in self.receipts:
            if self.receipts[index] != receipt.sha:
                raise ValueError("conflicting terminal result")
            return False
        assert value >= self.values[index]
        self.receipts[index] = receipt.sha
        self.bills[index] = bill
        self.utilities[index] = utility
        self.values[index] = value
        return True

    def report(self, n=None):
        if n is None:
            n = len(self.tickets)
        if type(n) is not int or not 1 <= n <= len(self.tickets):
            raise ValueError("report a nonempty dispatch prefix")
        score = sum(self.values[:n], F(0))
        observed = sum(i < n for i in self.receipts)
        m = self.manifest
        constant_bound = lower_gain(n, score, m.costs.width, m.alpha)
        known = [2*(2*self.tickets[i].arm-1)*(u-m.center)
                 for i, u in self.utilities.items() if i < n]
        residuals = sum(((v-m.gain_prediction)**2 for v in known), F(0))
        pending = [sum(t.arm == arm and i not in self.receipts
                       for i, t in enumerate(self.tickets[:n])) for arm in (0, 1)]
        ranges = [(pending[0], -2*(m.costs.high-m.center), -2*(m.costs.low-m.center)),
                  (pending[1], 2*(m.costs.low-m.center), 2*(m.costs.high-m.center))]
        variance_bound = variance_gain(sum(known, F(0)), residuals, ranges,
                                      m.gain_prediction, m.estimator_range+abs(m.gain_prediction), m.alpha)
        bound = max(constant_bound, variance_bound)
        bill_known = sum((v for i, v in self.bills.items() if i < n), F(0))
        unpriced = n-observed
        return dict(manifest=self.manifest.sha, n=n, observed=observed, missing=n-observed,
                    sum_lower=score, cumulative_lower=bound, mean_lower=bound/n,
                    constant_lower=constant_bound/n, variance_lower=variance_bound/n,
                    variance_estimate_sum=sum(known, F(0)), residual_squares=residuals,
                    alpha=self.manifest.alpha,
                    bill_lower=bill_known + unpriced*self.manifest.costs.fixed,
                    bill_upper=bill_known - unpriced*self.manifest.costs.low)

    def close(self):
        self.closed = True
