"""All candidate trees, continuous shadow balances and integer post-debit capacity."""
from unittest.mock import patch
import numpy as np
from after_opt import After, tasks
from after_paths import candidates, compile_plan, exact, orders, FAMILY, NAMES
from cross_mix import combine
from debit import UNIT
from reserve_opt import Reserve, tasks as prior
from resource_opt import C, require
from test_bank import example


def verify():
    d, p, y, offers, scale = example(40)
    d.update(prior=p, y=y, offers=offers, scale=scale, ids=np.arange(len(p)) % 8)
    rng = np.random.default_rng(29034)
    worst = np.zeros(3)
    count = 0
    for subset in ("ordinary", "script"):
        for anchor in ("L", "H"):
            base = rng.uniform(0., 1., (len(p), 4, 2, 4))
            if subset == "script":
                base[:, :, :, 0] = 0.
            d["shadow"] = base/np.maximum(1., np.maximum(
                base.sum(1).max(2), (base.sum(1) @ C)/15.))[:, None, :, None]
            tables, expected, rounded = {}, [], []
            for key, spec in [*prior(), *tasks()]:
                if spec[-4:-2] != (subset, anchor):
                    continue
                prob = Reserve(d, *spec) if len(spec) == 4 else After(d, *spec)
                if not expected:
                    expected.append(prob.increments(prob.hold))
                x = prob.project(rng.uniform(.01, .33, prob.d))
                tables[key.replace(subset+"_"+anchor+"_", "")] = x
                expected.append(prob.increments(x))
                if len(spec) == 5:
                    rounded.append(prob.increments(x, True))
            require(list(tables) == NAMES[1:], "policy order")
            def read(root, storage, tag, net, name, fold=8):
                return tables[name]
            def old(root, key, storage, j=None):
                return tables[key.replace(subset+"_"+anchor+"_", "")]
            args = (None, None, subset, anchor)
            with patch("after_paths.entry", read), patch("cross_paths.table", old):
                a = candidates(*args, d)
                worst[0] = max(worst[0], abs(a-np.stack(expected, 1)).max())
                for family, ix in FAMILY.items():
                    for v in rng.dirichlet(np.ones(len(ix)), 16):
                        w = np.zeros(25)
                        w[ix] = v
                        b = orders(d, anchor, compile_plan(*args, w))
                        if family == "protect":
                            require(np.array_equal(b[:, 0], a[:, 0, 0]), "first delivery")
                        worst[1] = max(worst[1], abs(b-combine(a, w)).max())
                        count += 1
                for i, amt in enumerate(rounded, 7):
                    k = int(NAMES[i][1])
                    plan = compile_plan(*args, np.eye(25)[i])
                    b = orders(d, anchor, plan, k)
                    amt[:, :k] = np.floor(amt[:, :k]*UNIT)/UNIT
                    worst[2] = max(worst[2], abs(b-amt).max())
                    q = np.floor(b*UNIT).astype(np.int64).sum(3)
                    require(q.sum(1).max() <= UNIT and (q.sum(1) @ C).max() <= 15*UNIT, "actual")
                    ref = q[:, :k].sum(1)
                    cap = np.minimum(15*(UNIT-ref), (15*UNIT-ref @ C)[:, None])
                    require(np.array_equal(exact(d["shadow"][:, :, "LH".index(anchor)], k),
                                           cap/(15*UNIT)), "actual post-charge balance")
                    count += 1
    require(count == 264 and worst.max() < 1.e-12, "capital compression")
    print(count, worst)


if __name__ == "__main__":
    verify()
