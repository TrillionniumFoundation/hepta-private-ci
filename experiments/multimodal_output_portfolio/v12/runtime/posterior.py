"""Native eight-block feedback for the two-period calibration model in control.md."""
import argparse
from collections import Counter
from itertools import product
import json
import math
from pathlib import Path
from random import Random

from native import build

S = 1 << 28
ACTIONS = (2222, 2231, 2213, 3131, 1313)
HERE = Path(__file__).resolve().parent
PROGRAM = HERE / "posterior.hepta"


def source():
    args = ",".join(f"{n}:i64" for n in ("blocks", "post", "p4", "n4", "p6", "n6"))
    lines = ["hia-asm.v1 hepta.hia.program.v8 posterior_count_v1", "exports(allocate)",
             f"fn allocate({args}) -> (i64) effects(trap) entry(entry)", f"block entry({args})"]

    def add(name, body, kind="i64"):
        lines.append(f"  {name}:{kind} = {body}")
        return name

    def flag(name, body):
        return add(name, body, "bool")

    for k, v in dict(zero=0, bad=-1, eight=8, scale=S, lo=-4*S, hi=4*S, margin=10*S).items():
        add(k, 'const() {"value":' + str(v) + '}')
    for i, code in enumerate(ACTIONS):
        add(f"a{i}", 'const() {"value":' + str(code) + '}')
    valid = flag("funded", "compare.eq(blocks,eight)")
    for arg in ("post", "p4", "n4", "p6", "n6"):
        lo, hi = ("zero", "scale") if arg == "post" else ("lo", "hi")
        flag(f"above_{arg}", f"compare.ge({arg},{lo})")
        flag(f"below_{arg}", f"compare.le({arg},{hi})")
        flag(f"ok_{arg}", f"bool.and(above_{arg},below_{arg})")
        valid = flag(f"valid_{arg}", f"bool.and({valid},ok_{arg})")
        add(f"safe_{arg}", f"select(ok_{arg},{arg},zero)")
    add("neg", "int.sub.checked(scale,safe_post)")
    best, act = "margin", "a0"
    for i, (left, right) in enumerate((("p4", "n4"), ("n4", "p4"), ("p6", "n6"), ("n6", "p6")), 1):
        add(f"term_a{i}", f"int.mul.checked(safe_post,safe_{left})")
        add(f"term_b{i}", f"int.mul.checked(neg,safe_{right})")
        add(f"q{i}", f"int.add.checked(term_a{i},term_b{i})")
        flag(f"take{i}", f"compare.gt(q{i},{best})")
        if i < 4:
            best = add(f"value{i}", f"select(take{i},q{i},{best})")
        act = add(f"result{i}", f"select(take{i},a{i},{act})")
    add("answer", f"select({valid},{act},bad)")
    return ("\n".join(lines + ["  ret(answer)", "end"]) + "\n").encode("ascii")


def features(phase):
    """Unweighted moment differences. Sign uncertainty stays in the native program."""
    if type(phase) not in (float, int) or not -math.pi <= phase <= math.pi:
        raise ValueError("phase must lie in [-pi, pi]")
    def moment(x):
        return 1.08 - .8*math.exp(-.25)*math.cos(x) + .08*math.exp(-1)*math.cos(2*x)
    return tuple(round(S * (moment(phase) - math.exp(cost) * moment(phase - k/(8*math.sqrt(20)))))
                 for k, cost in ((4, 1/32), (-4, 1/32), (6, 1/16), (-6, 1/16)))


def allocate(call, blocks, phase, posterior):
    """Use after reserving all mandatory work and validating the four active heads."""
    if type(blocks) is not int or blocks != 8:
        raise ValueError("requires exactly 8 funded blocks")
    if type(posterior) not in (float, int) or not 0 <= posterior <= 1:
        raise ValueError("invalid posterior probability")
    raw = call(blocks, round(S * posterior), *features(phase))
    if raw not in ACTIONS:
        raise ValueError("invalid count code")
    return tuple(map(int, str(raw)))


def oracle(blocks, p, *gs):
    if blocks != 8 or not 0 <= p <= S or max(map(abs, gs)) > 4*S:
        return -1
    scores = [10*S] + [p*x + (S-p)*gs[i ^ 1] for i, x in enumerate(gs)]
    return ACTIONS[scores.index(max(scores))]


def exercise(call, interpret):
    stats = Counter()
    edge = (-(1 << 63), -4*S-1, -4*S, -1, 0, 1, 8, S-1, S, S+1, 4*S, 4*S+1, (1 << 63)-1)
    for i, z in product(range(6), edge):
        args = [8, S//3, 100, 7, -2, 0]
        args[i] = z
        if call(*args) != oracle(*args) or interpret(*args) != oracle(*args):
            raise AssertionError(args)
        stats["interpreted_edges"] += 1
    for args in product((8,), (0, 1, S//2, S-1, S), *[(-4*S, -1, 0, 9, 10, 11, 4*S)]*4):
        if call(*args) != oracle(*args):
            raise AssertionError(args)
        stats["integer_edges"] += 1
    rng = Random(381)
    for _ in range(8192):
        args = (8, rng.randint(0, S), *(rng.randint(-4*S, 4*S) for _ in range(4)))
        if call(*args) != oracle(*args):
            raise AssertionError(args)
        stats["random"] += 1
    for bad in ((7, 0., .5), (8., 0., .5), (8, 3.5, .5), (8, math.nan, .1),
                (8, 0., -.1), (8, 0., math.inf), (8, 0., False)):
        try:
            allocate(call, *bad)
        except ValueError:
            stats["rejected_host"] += 1
        else:
            raise AssertionError(bad)
    return dict(stats)


def compare_full_menu(call):
    """Exhaustive at each test input, independent of the analytic action reduction."""
    import numpy as np
    counts = np.array([x for x in product(range(9), repeat=4) if sum(x) == 8])
    assert len(counts) == 165
    delta = counts - 2
    cost = np.exp((delta*delta).sum(axis=1)/64)
    shifts = (counts @ [1, -1, 2, -2]) / (8*np.sqrt(20))
    codes = counts @ [1000, 100, 10, 1]
    indices = {code: k for k, code in enumerate(codes)}
    hist = Counter()
    errors = 0.
    for x in np.linspace(-np.pi, np.pi, 1025):
        x = float(x)
        scores = features(x)
        def total(z):
            # Equivalent Gaussian second moment via mean squared plus variance.
            mean = 1 - .4*np.exp(-.25)*np.cos(z)
            variance = .16*((1 + np.exp(-1)*np.cos(2*z))/2 - np.exp(-.5)*np.cos(z)**2)
            return cost * (mean**2 + variance)
        left, right = total(x-shifts), total(x+shifts)
        for u in range(65):
            p = u / 64
            expected = p*left + (1-p)*right
            code = call(8, round(S*p), *scores)
            hist[code] += 1
            diff = expected[indices[code]] - min(expected)
            if diff > 20/S or (code != 2222 and expected[indices[code]] >= expected[indices[2222]]):
                raise AssertionError((x, p, code, diff))
            errors = max(errors, float(diff))
    assert set(hist) == set(ACTIONS)
    return dict(inputs=sum(hist.values()), comparing_actions=len(counts), choices=dict(sorted(hist.items())),
                max_observed_moment_regret=errors, conditional_bound=20/S)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("backend", type=Path)
    args = parser.parse_args()
    with build(args.backend, program_path=PROGRAM, expected_bytes=source(), argc=6,
               entry="allocate") as (call, interpret, report):
        report.update(checks=exercise(call, interpret), menu=compare_full_menu(call))
        report["at_phase_1_2"] = [allocate(call, 8, 1.2, p) for p in (0., .5, 1.)]
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
