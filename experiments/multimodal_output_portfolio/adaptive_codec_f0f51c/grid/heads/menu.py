"""Two rights per request. A paid disclosure may change the chosen output head."""

import itertools
from dataclasses import dataclass

import numpy as np

HEADS = (1, 2, 4, 8)  # text, still, voice, movie
MORE = 16
OPTIONS = (0, *HEADS, MORE)
DIRECT = tuple(i for i in range(16) if i.bit_count() <= 2)


@dataclass(frozen=True)
class Rule:
    first: int
    low: int
    high: int

    @property
    def reserve(self):
        if self.first == 0:
            return self.low.bit_count()
        return 1 + int(bool(self.low or self.high))

    def after_success(self, visible_bit):
        if not self.first or visible_bit not in (0, 1):
            raise ValueError("no such disclosure")
        return self.high if visible_bit else self.low


RULES = tuple(Rule(0, x, x) for x in DIRECT) + tuple(
    Rule(f, a, b) for f, a, b in itertools.product((1, 2), OPTIONS, OPTIONS)
)
COST = tuple(r.reserve for r in RULES)
MENUS = {
    "full": tuple(range(len(RULES))),
    "static": tuple(i for i, r in enumerate(RULES) if r.low == r.high),
    "edit": tuple(range(len(DIRECT))),
    "observe": tuple(
        i for i, r in enumerate(RULES) if r.low in (0, MORE) and r.high in (0, MORE)
    ),
}


def alternatives(rule, z):
    # mass in 64ths, available observations, paid heads, acquisition attempts
    if rule.first == 0:
        yield 64, 0, rule.low, 0
        return
    yield 8, 0, 0, 1
    f = rule.first
    after = rule.after_success(int(bool(z & f)))
    if after == MORE:
        yield 7, f, 0, 2
        yield 49, 3, 0, 2
    else:
        yield 56, f, after, 1


def make_kernel():
    cells = sorted({
        t[1:] for z in range(4) for r in RULES for t in alternatives(r, z)
    })
    table = np.zeros((4, len(RULES), len(cells)), dtype=np.int64)
    for z in range(4):
        for j, r in enumerate(RULES):
            for prob, d, mask, tries in alternatives(r, z):
                table[z, j, cells.index((d, mask, tries))] += prob
                if tries + mask.bit_count() > COST[j]:
                    raise ArithmeticError("overspend")
    if not (table.sum(-1) == 64).all():
        raise ArithmeticError("mass")
    return tuple(cells), table


EVENTS, UNITS = make_kernel()
PROB = UNITS / 64
SEEN = np.array([x[0] for x in EVENTS])
SELECT = np.array([[int(bool(h & m)) for h in HEADS] for _, m, _ in EVENTS])
ATTEMPT = np.array([x[2] for x in EVENTS])
CASH = ATTEMPT + SELECT.sum(1)
FAIL = np.array([a > d.bit_count() for d, _, a in EVENTS])
STATS = np.column_stack((SELECT, ATTEMPT, ATTEMPT > 0, ATTEMPT == 2, FAIL, CASH))


def delivered(base, prediction):
    """base[:,d,0] must use the free root answer, even if new media arrived."""
    if (
        base.ndim != 3
        or base.shape[1:] != (4, 4)
        or prediction.shape != base.shape
        or not np.all(base[:, :, 0] == base[:, :1, 0])
    ):
        raise ValueError("shape or changing default answer")
    for x in (base, prediction):
        if not np.all((0 <= x) & (x <= 1)) or not np.isin(x[:, :, 0], (0, 1)).all():
            raise ValueError("non-decoded quality")
    q = np.where(SELECT[None].astype(bool), prediction[:, SEEN], base[:, SEEN])
    reward = q.sum(-1) / 8 + q.min(-1) / 2 - CASH / 128
    return q, reward, -np.expm1(-4 * reward) / 4


def table(b, z, values, *, unit, tau=1/8):
    if (
        b.ndim != 1 or b.shape != z.shape
        or b.dtype.kind not in "iu" or z.dtype.kind not in "iu"
        or not np.isin(b, range(4)).all() or not np.isin(z, range(4)).all()
        or values.shape != (len(b), len(EVENTS))
        or not np.isfinite(values).all() or not 0 < tau <= 1
    ):
        raise ValueError("records")
    key = 4 * b + z
    cells = np.bincount(key, minlength=16).reshape(4, 4)
    if min(cells.sum(1)) == 0:
        raise ValueError("root absent")
    total = cells + tau * cells.mean(1, keepdims=True)
    prior = total / total.sum(1, keepdims=True)
    means = np.stack([
        np.bincount(key, weights=row, minlength=16) for row in values.T
    ], axis=-1).reshape(4, 4, -1)
    if unit == "event":
        avg = (means + tau * means.mean(1, keepdims=True)) / total[:, :, None]
        return prior, np.einsum("bze,zje->bzj", avg, PROB)
    if unit == "rule":
        mass = np.einsum("bze,zje->bzj", means, PROB)
        return prior, (mass + tau * mass.mean(1, keepdims=True)) / total[:, :, None]
    raise ValueError("must specify the smoothing unit")


def settle(b, z, observations, pi):
    if (
        pi.shape != (4, len(RULES))
        or not np.all(pi >= 0)
        or not np.allclose(pi.sum(1), 1, atol=1e-13, rtol=0)
        or b.shape != z.shape or b.ndim != 1
        or not np.isin(b, range(4)).all() or not np.isin(z, range(4)).all()
    ):
        raise ValueError("probabilities")
    q, r, u = observations
    dist = np.einsum("bj,zje->bze", pi, PROB)[b, z]
    held = (pi @ COST)[b]
    if r.shape != u.shape or r.shape != dist.shape or q.shape != (*r.shape, 4):
        raise ValueError("events")
    if (dist @ CASH > held + 1e-13).any():
        raise ArithmeticError("payment")
    return (dist * u).sum(1), np.column_stack((
        np.einsum("ie,iek->ik", dist, q),
        (dist * r).sum(1), dist @ STATS, held,
    ))
