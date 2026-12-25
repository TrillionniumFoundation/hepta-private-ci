"""Check analytic constants with outward rounding, and recompute the statistical refinement."""

from fractions import Fraction as R
import argparse
import json
from pathlib import Path
import math
from curve_box import K
from restart_log_box import proof
from restart_box import hull
import restart_information as it


def constants():
    a = proof()["integer"]
    assert R(a["lower"][0], K) >= R(".983")
    assert all(R(a[k][1], K) <= R("1.493") for k in ("partial", "middle_upper"))
    c, p = hull(128)
    for pair, lo, hi in ((c, ".941", "1.075"), (p, ".957", "1.038")):
        assert R(lo) <= R(pair[1].l, K) <= R(pair[1].h, K) <= R(hi)
    l, u = R(".63"), R("2")
    rho, k, g = R(".875"), R(".25"), R(".24")
    amin = g * R(".957") - k * (1 - rho) * R("1.075")
    amax = g * R("1.038") - k * (1 - rho) * R(".941")
    assert amin > 0 and R(".983") + min(0, amin * l - k * rho * R("1.075") * u) > l
    assert 0 < amax * u <= R(".5") and R("1.493") + amax * u < 2
    assert it.RHO == 0.99 and it.T == 128 and it.SIG == 0.35 and it.N == 2048 and it.VAR == 0.25
    t = it.T
    bound = ((u - l) / 2 + (u + l) / 20) ** 2
    linear = R(t - 1, 100 * t)

    def risk(b):
        return R(t - 1, t) / (1 + it.N * R(".25") * b / (R(".35") ** 2 * (t - 1)))

    assert risk(bound) > R(".2079") ** 2
    assert risk(linear) > R(".8648") ** 2
    return {
        k: float(v)
        for k, v in dict(
            maximum=bound,
            linear=linear,
            lower=math.sqrt(risk(bound)),
            linear_lower=math.sqrt(risk(linear)),
            amin=amin,
            amax=amax,
        ).items()
    }


def interval(avg, count, alpha):
    # One-sided Chernoff interval for independent draws in [0,4].
    target = math.log(1 / alpha) / count
    y = avg / 4
    lo = y
    hi = 1.0
    for _ in range(60):
        mid = (lo + hi) * 0.5
        f = y * math.log(y / mid) + (1 - y) * math.log((1 - y) / (1 - mid))
        if f > target:
            hi = mid
        else:
            lo = mid
    return 4 * hi


def check(full):
    rows = []
    for i, seed in enumerate(it.SEEDS):
        obj = json.loads(Path(f"probe_info_{i}.json").read_text())
        assert (obj["seed"], obj["frames"], obj["inputs"], obj["rho"], obj["weight_var"]) == (
            seed,
            it.T,
            it.D,
            it.RHO,
            it.VAR,
        )
        assert len(obj["rows"]) == it.REPEATS
        if full:
            it.torch.set_num_threads(1)
            gen = it.torch.Generator().manual_seed(seed)
        for v in obj["rows"]:
            assert v["m"] == it.M
            assert 0.63 <= v["low"] <= v["high"] <= 2.0
            assert 0 <= v["minimum"] <= v["first"] / it.M <= v["maximum"] <= 4.0
            assert v["second"] >= v["first"] ** 2 / it.M - 1.0e-10
            if full:
                fresh = it.sample(gen, it.M)
                for name, w in v.items():
                    assert abs(w - fresh[name]) < 1.0e-9 * max(1.0, abs(w))
        rows.extend(obj["rows"])
    m = sum(v["m"] for v in rows)
    mean = lambda k: sum(v[k] for v in rows) / m
    first = mean("first")
    linear = mean("linear")
    assert abs(linear - (1 - it.RHO) * (it.T - 1) / it.T) < 6 * math.sqrt(
        (mean("linear2") - linear * linear) / m
    )
    limit = interval(first, m, 1.0e-6)
    const = constants()
    assert first < limit < const["maximum"]
    raw = math.sqrt((it.T - 1) / it.T / (1 + it.N * it.VAR * limit / (it.SIG**2 * (it.T - 1))))
    target = (
        lambda err: (it.T - 1) * ((it.T - 1) / it.T / err**2 - 1) * it.SIG**2 / (it.VAR * limit)
    )
    print(const)
    print(
        dict(
            n=m,
            mean=first,
            se=math.sqrt((mean("second") - first**2) / (m - 1)),
            linear=linear,
            ratio=limit,
            lower=raw,
            n10=target(0.1),
            n01=target(0.01),
            low=min(v["low"] for v in rows),
            high=max(v["high"] for v in rows),
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--full", action="store_true")
    check(p.parse_args().full)
