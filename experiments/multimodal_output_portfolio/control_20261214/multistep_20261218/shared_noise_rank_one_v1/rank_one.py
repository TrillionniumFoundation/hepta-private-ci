"""Finite rank-one common-current reference; exact geometry and bounded float laws."""
from dataclasses import dataclass
from fractions import Fraction as F
import itertools
import math


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def exact(v):
    need(type(v) is F and abs(v.numerator).bit_length() <= 128
         and v.denominator.bit_length() <= 128, "Bounded exact Fraction required")


@dataclass(frozen=True)
class Cell:
    x: F
    threshold: F
    loading: F
    reset: F
    rate: F
    reset_fee: F

    def __post_init__(self):
        for v in (self.x, self.threshold, self.loading, self.reset, self.rate, self.reset_fee):
            exact(v)
        need(self.loading > 0 and self.x < self.threshold and self.reset < self.threshold,
             "Aligned positive loading and positive initial/reset distance")
        need(self.rate >= 0 and self.reset_fee >= 0, "Nonnegative physical costs")

    @property
    def level(self):
        return (self.threshold - self.x) / self.loading

    @property
    def spacing(self):
        return (self.threshold - self.reset) / self.loading


def checked(cells):
    need(type(cells) is tuple and 1 <= len(cells) <= 4
         and all(type(c) is Cell for c in cells), "One to four immutable cells")


def event_contract(cells, budget, reserve, deadline):
    checked(cells)
    for v in (budget, reserve, deadline):
        exact(v)
    need(min(budget, reserve, deadline) >= 0, "Nonnegative budget/time")
    rate = sum((c.rate for c in cells), F(0))
    need(rate > 0, "Positive aggregate work rate")
    level = min(c.level for c in cells)
    winners = tuple(i for i, c in enumerate(cells) if c.level == level)
    fee = sum((cells[i].reset_fee for i in winners), F(0))
    need(budget >= reserve + fee, "Reserve all simultaneous resets and delivery")
    cap = min(deadline, (budget - reserve - fee) / rate)
    state = tuple(c.reset if i in winners else c.x + c.loading * level
                  for i, c in enumerate(cells))
    return dict(level=level, winners=winners, reset_fee=fee, total_rate=rate,
                cap=cap, hit_state=state, hit_budget_at_cap=budget-rate*cap-fee,
                timeout_budget=budget-rate*cap, delivery_reserve=reserve)


def domain(level, time, mu, sigma):
    h, t, drift, noise = (float(v) for v in (level, time, mu, sigma))
    need(all(math.isfinite(v) for v in (h, t, drift, noise)), "Finite law parameters")
    need(0.125 <= h <= 4 and 0 <= t <= 2 and -1 <= drift <= 1 and 0.5 <= noise <= 2,
         "Declared bounded floating law domain")
    return h, t, drift, noise


def hit_cdf(level, time, mu, sigma):
    h, t, drift, noise = domain(level, time, mu, sigma)
    if t == 0:
        return 0.0
    root = noise * math.sqrt(2*t)
    v = (math.erfc((h-drift*t)/root)
         + math.exp(2*drift*h/noise**2)*math.erfc((h+drift*t)/root))/2
    need(0 <= v <= 1, "CDF arithmetic probability domain")
    return v


def hit_density(level, time, mu, sigma):
    h, t, drift, noise = domain(level, time, mu, sigma)
    if t == 0:
        return 0.0
    standard = (h-drift*t)/(noise*math.sqrt(t))
    log_value = (math.log(h)-math.log(noise)-0.5*math.log(2*math.pi)
                 -1.5*math.log(t)-0.5*standard*standard)
    return math.exp(log_value)


def killed_density(level, time, position, mu, sigma):
    h, t, drift, noise = domain(level, time, mu, sigma)
    z = float(position)
    need(t > 0 and math.isfinite(z) and z <= h, "Positive time and killed halfline")
    scale = noise*math.sqrt(t)
    standard = (z-drift*t)/scale
    gaussian = math.exp(-0.5*standard*standard-math.log(scale)-0.5*math.log(2*math.pi))
    return gaussian*(-math.expm1(2*(h/scale)*((z-h)/scale)))


def nested_completion(cells, time, mu, sigma):
    checked(cells)
    levels = sorted({c.level for c in cells})
    tails = [hit_cdf(h, time, mu, sigma) for h in levels]
    probs = [1-tails[0]] + [a-b for a, b in zip(tails, tails[1:])] + [tails[-1]]
    masks = [tuple(False for _ in cells)] + [tuple(c.level <= h for c in cells) for h in levels]
    need(all(p >= 0 for p in probs) and abs(math.fsum(probs)-1) <= 2e-15,
         "Nested law positivity and normalization")
    return tuple(zip(masks, probs))


def false_independent_completion(cells, time, mu, sigma):
    """Intentionally wrong comparison: same marginals, fictitious independence."""
    checked(cells)
    probs = [hit_cdf(c.level, time, mu, sigma) for c in cells]
    return tuple((mask, math.prod(p if yes else 1-p for yes, p in zip(mask, probs)))
                 for mask in itertools.product((False, True), repeat=len(cells)))


def certainty_equivalent(atoms, weights, eta, all_required=False):
    need(math.isfinite(eta) and 0 <= eta <= 2, "Registered risk domain")
    need(type(all_required) is bool and 1 <= len(weights) <= 4
         and all(math.isfinite(w) and w >= 0 for w in weights)
         and abs(math.fsum(weights)-1) <= 2e-15, "Normalized terminal weights")
    rewards = []
    for mask, p in atoms:
        need(len(mask) == len(weights) and math.isfinite(p) and 0 <= p <= 1, "Complete law")
        r = float(all(mask)) if all_required else math.fsum(w for w, yes in zip(weights, mask) if yes)
        rewards.append((p, r))
    need(abs(math.fsum(p for p, _ in rewards)-1) <= 2e-15, "Full mass required")
    if eta == 0:
        return math.fsum(p*r for p, r in rewards)
    center = min(r for _, r in rewards)
    change = math.fsum(p*math.expm1(-eta*(r-center)) for p, r in rewards)
    need(-1 < change <= 0, "Positive partition required")
    return center-math.log1p(change)/eta


def ladder_events(cells, height, max_levels=512):
    """Exact finite threshold levels; no Brownian simulation."""
    checked(cells)
    exact(height)
    need(type(max_levels) is int and 1 <= max_levels <= 512, "Finite structural work cap")
    events, used = {}, 0
    for i, cell in enumerate(cells):
        level = cell.level
        while level <= height:
            need(used < max_levels, "Structural ladder cap exhausted")
            events.setdefault(level, []).append(i)
            level += cell.spacing
            used += 1
    return tuple((level, tuple(events[level])) for level in sorted(events))

