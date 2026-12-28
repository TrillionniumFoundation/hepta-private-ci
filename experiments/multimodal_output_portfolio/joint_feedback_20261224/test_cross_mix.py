"""Check the seven-path control and non-smooth one-sided test independently."""
import numpy as np
from av_opt import ETA
from bank_opt import deliver
from cross_mix import Mix, combine, ORDER
from resource_opt import C, aggregate, require
from test_bank import example


def fixture(seed, tied):
    data, p, y, offers, scale = example(40)
    data.update(prior=p, y=y, offers=offers, scale=scale, ids=np.arange(len(p)) % 8)
    rng = np.random.default_rng(seed)
    # In the tied case all errors vanish on the protected trajectory.
    if tied:
        data["prior"] = data["y"].copy()
    a = rng.uniform(.00, .055, (len(p), len(ORDER), 4, 4, 3))
    need = a.sum((2, 4)) @ C
    a /= np.maximum(1., need/15.)[:, :, None, None, None]
    if tied:
        a[:, 0] = 0.
    return data, a


def verify():
    rng = np.random.default_rng(9831)
    peak = np.zeros(4)
    count = 0
    for seed in (10, 19):
        for tied in (True, False):
            d, a = fixture(seed, tied)
            for obj in ("fixed", "floor"):
                p = Mix(d, a, obj)
                result = p.fit()
                vertex = p.anchor
                base = p.planes(vertex)[0]
                if tied:
                    require(result["ties"] == len(a)*4 and abs(result["direction"]["upper"]) < 1.e-9
                            and abs(result["value"]-base) < 1.e-9, "no gain")
                for _ in range(24):
                    x, z = rng.dirichlet(np.ones(p.d), 2)
                    val, lines = p.planes(x)
                    direct = deliver(d["prior"], d["y"], d["offers"], combine(a, x), d["scale"])[0]
                    if obj == "fixed":
                        ref = aggregate(direct.ravel(), np.repeat(d["w"]/4., 4), ETA)[0]
                    else:
                        ref = min(aggregate(direct[d["ids"] == k].ravel(), np.full(20, .05), ETA)[0]
                                  -p.initial[k] for k in range(8))
                    directional, hyper = p.direction(x)
                    eps = 1.e-7
                    fd = (p.planes((1.-eps)*vertex+eps*x)[0]-base)/eps
                    peak = np.maximum(peak, [abs(ref-val), abs(fd-directional),
                                             p.planes(z)[0]-min(lines @ z), p.direction(z)[0]-min(hyper @ z)])
                    require(val <= result["upper"]+1.e-10 and val-base <= directional+1.e-10, "support")
                    count += 1
    require(count == 192 and (peak < [1.e-10, 1.e-6, 1.e-10, 1.e-10]).all(), "accuracy")
    print(count, peak)


if __name__ == "__main__":
    verify()
