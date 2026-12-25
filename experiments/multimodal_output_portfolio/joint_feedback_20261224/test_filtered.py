"""Cross-check filtered grammar, stop-specific planes and exhaustive stopping on synthetic data."""
from itertools import product
import numpy as np
from bounded_risk import curve
from dates_opt import FEES
from debit import PRICES
from filtered_data import DATES, PHYS, opening, spelling, bit
from filtered_market import Market, mix, ROUTES
from filtered_solve import optimize, passive, PATH, ends
from rebalance_domain import Domain
from resource_opt import require
from syntax_law import grammar, factors, WORDS_BY_SLOT, spell


def fixture():
    rng = np.random.default_rng(3027)
    n = 32
    key = grammar()
    x = rng.uniform(.1, .9, size=(n, 8, 179))
    x[:, :, :27] = 0.
    raw = []
    for j in range(n):
        code = [j % 4, (j//4) % 4, j % 4, j % 25, j % 10]
        text = " ".join(v[k] for v, k in zip(WORDS_BY_SLOT, code))
        lang = spell(text[:16])
        x[j, np.arange(8), lang[:8]] = 1.
        raw.append(lang[8:16])
        for t, end in enumerate(DATES):
            x[j, end-1, 95:111] = .25+.5*(ROUTES[j % 16, t] % 2)
    y = rng.random((n, 144))
    first, allowed, target = key.panel(x, np.eye(27)[raw].reshape(n, -1))
    data = dict(x=x, first=first, colors=allowed, target=target, text=np.array(raw), y=y,
                ids=np.repeat(np.arange(4), 8), w=np.full(n, 1./n))
    q = factors(rng.standard_normal((n, 3, 4, 43)), allowed[:, None])
    a = rng.random((n, 3, 4, 144))
    prior = rng.uniform(.1, .9, 144)
    design = dict(cuts=[[5.]*2**t for t in range(4)], scales=[6., .12, .11, .1])
    return data, q, a, design, prior


def test_filter():
    d, q, v, design, prior = fixture()
    m = Market(d, q, v, design, prior)
    require(np.array_equal(m.leaf, np.arange(32) % 16), "activity")
    rng = np.random.default_rng(1288)
    ask = rng.uniform(.02, .09, (16, 4, 4))
    orders = ask[m.leaf]
    start = opening(d["x"], prior)
    losses, fee, y, jac = m.losses(orders)
    diff = 0.
    for i, s, t in product(range(len(orders)), range(3), range(4)):
        k = d["first"][i]
        law = spelling(k, orders[i:i+1, :t+1, 0], q[i:i+1, s, :t+1], d["colors"][i:i+1, t])
        j = grammar().index[k][tuple(d["text"][i])]
        error = [-np.log(law[0, j])/design["scales"][0]]
        for asset, (a, b) in enumerate(PHYS, 1):
            base = start[i, a:b]
            draft = base+orders[i, :t+1, asset] @ (v[i, s, :t+1, a:b]-base)
            error.append(np.mean((draft-d["y"][i, a:b])**2)/design["scales"][asset])
        cost = (orders[i, :t+1].sum(0) @ PRICES/16.+FEES[t])/256.
        ret = 1.-np.sum(error)/8.-max(error)/2.-cost
        diff = max(diff, abs(ret-y[i, s, t]), abs(error-losses[i, s, t]).max())
    require(diff < 1.e-12, "salary")
    x = np.zeros((16, 4, 6))
    x[:, :, :4] = ask
    u = rng.uniform(-1., 1., x.shape)
    h = 2.e-6
    gap = 0.
    for kind in ("risk", "mean", "exp"):
        val, der = m.planes(x, kind)
        for t in range(4):
            at = np.minimum(t, np.arange(4))
            outcome = y[:, :, at]
            p = mix(ROUTES)[m.leaf, None]
            loss = -outcome if kind == "mean" else curve(outcome, p, 4 if kind == "risk" else None)[0]
            gold = np.bincount(m.leaf, m.w*loss.mean((1, 2)), minlength=16)
            require(abs(gold-val[:, t]).max() < 1.e-12, "expiry")
        num = (m.planes(x+h*u, kind)[0]-m.planes(x-h*u, kind)[0])/(2.*h)
        gap = max(gap, abs(num-np.einsum("lijk,ljk->li", der, u)).max())
        other = x*rng.uniform(0., 2., x.shape)
        lhs = val+np.einsum("lijk,ljk->li", der, other-x)
        require((lhs-m.planes(other, kind)[0]).max() < 1.e-12, "support")
    require(gap < 1.e-8, "adjoint")
    return diff, gap


def test_plans():
    m = Market(*fixture())
    costs = [optimize(m, mode) for mode in ("shared", "initial", "adaptive")]
    for large, small in zip(costs[1:], costs):
        require(large["lower"] <= small["upper"]+1.e-9, "dominance")
    reader = passive(m, False)
    require(reader["diagnostics"]["choices"] == 676 and reader["upper"] >= costs[-1]["lower"], "stops")
    require(reader["upper"] <= passive(m, True)["upper"], "initial")
    print("synthetic optimality", [v["upper"]-v["lower"] for v in costs])


if __name__ == "__main__":
    print("independent loss and derivative errors", test_filter())
    test_plans()
