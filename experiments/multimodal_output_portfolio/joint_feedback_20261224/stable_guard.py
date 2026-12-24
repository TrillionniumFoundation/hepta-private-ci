"""Predictable character margins against any future convex update in the paid text head."""
import numpy as np
from debit import UNIT
from resource_opt import require

GRID = 1 << 32
BUFFER = 32


def allowance(draft, prior):
    """Greatest integer update satisfying all conservative strict-margin tests, or zero."""
    n = len(draft)
    x = draft[:, :216].reshape(n, 8, 27)
    base = np.broadcast_to(prior, draft.shape)[:, :216].reshape(n, 8, 27)
    require(np.isfinite(x).all() and np.isfinite(base).all() and x.min() >= -1.e-10
            and x.max() <= 1.+1.e-10 and base.min() >= 0. and base.max() <= 1.+1.e-10, "range")
    digit = np.argmax(x, 2)[..., None]
    top = np.take_along_axis(x, digit, 2)
    initial = np.take_along_axis(base, digit, 2)
    lead = np.floor(top*GRID).astype(np.int64)-np.ceil(x*GRID).astype(np.int64)-BUFFER
    exposure = GRID+np.ceil(initial*GRID).astype(np.int64)-np.floor(base*GRID).astype(np.int64)
    # A zero allowance is always safe if no additional text can be bought.
    limit = (lead.clip(0)*UNIT)//exposure.clip(1)
    np.put_along_axis(limit, digit, UNIT, 2)
    return limit.min((1, 2)).clip(0, UNIT)


def schedule_limit(table):
    """Maximum number of text units any descendant of this node can ever order."""
    if table is None:
        return None
    require(table.shape == (30, 4) and table.min() >= 0. and table.max() <= 1.+1.e-10, "fixed tree")
    q = np.floor(table[:, 0]*UNIT).astype(np.int64)
    cap = np.zeros(30, dtype=np.int64)
    for k in range(13, -1, -1):
        j = 2*k+2
        cap[k] = max(q[j]+cap[j], q[j+1]+cap[j+1])
    return cap


def gate(t, history, draft, prior, held, cash, table=None, native=None):
    require(t in range(3) and history.min() >= 0 and history.max() < 2**(t+1) and
            0 <= held.min() and held.max() <= UNIT and cash.min() >= 0 and cash.max() <= 15*UNIT,
            "state")
    lim = allowance(draft, prior)
    cap = np.minimum(UNIT-held, cash//4)
    if table is not None:
        allowed = table[2**(t+1)-2+history]
        # A separate model-class bound can make a larger effective allowance unnecessary.
        lim = np.where(allowed <= lim, UNIT, lim)
    accepted = cap <= lim
    if native is not None:
        raw = np.array([native(h, c, v) for h, c, v in zip(held.tolist(), cash.tolist(),
                                                           lim.tolist(), strict=True)])
        require(np.array_equal(raw, accepted.astype(int)), "HIA stability")
        return raw == 1
    return accepted


def postpone(ok):
    """First acceptable stop at or after the intended stop. Forced events always take priority."""
    require(ok.ndim == 2 and ok.shape[1] == 4 and ok[:, 3].all(), "terminal")
    return np.minimum.accumulate(np.where(ok, np.arange(4), 4)[:, ::-1], 1)[:, ::-1]


def hindsight(draft):
    """Only for diagnosis. Last possible character change along the observed full path."""
    top = draft[:, :, :216].reshape(-1, 4, 8, 27).argmax(-1)
    same = (top == top[:, -1:]).all(2)
    return np.logical_and.accumulate(same[:, ::-1], 1)[:, ::-1]


def verify_profile(out, receipts, history, prior, table):
    from dates_native import CHARGE
    actual = receipts[:, :, 0].cumsum(1)
    remaining = receipts[:, :, 4]-(UNIT-np.cumsum(CHARGE))
    require(actual.max() <= UNIT and remaining.min() >= 0 and
            np.all(4*(actual[:, -1:]-actual) <= remaining), "cash")
    basic = np.ones((len(out), 4), bool)
    enhanced = basic.copy()
    exact = hindsight(out)
    for t in range(3):
        args = t, history[:, t], out[:, t], prior, actual[:, t], remaining[:, t]
        basic[:, t] = gate(*args)
        enhanced[:, t] = gate(*args, table=table)
        if table is not None:
            cap = table[2**(t+1)-2+history[:, t]]
            require((cap >= actual[:, -1]-actual[:, t]).all(), "reachable descendant")
    require((~basic | enhanced).all() and (~enhanced | exact).all(), "pathwise validity")
    return basic, enhanced, exact
