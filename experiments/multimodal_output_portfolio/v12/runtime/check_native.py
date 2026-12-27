"""Differential checks against arbitrary precision, HIA interpreter and MP1 traces."""
import argparse
from hashlib import sha256
import importlib.util
from itertools import product
import json
from pathlib import Path
from random import Random

from guard import I64_MIN, I64_MAX, Decision, bounds, checked, decide
from native import build

MP1_SHA = "93f020f9f0d06c15e84f2d9591ea446d270c73fafe17a36d6582355b9efbeec0"


def oracle(*args):
    remaining, reserve, query, mask, *rest = args
    if min(args[:8]) < 0 or reserve > remaining or mask >= 16:
        return -1
    costs, values = rest[:4], rest[4:]
    feasible = [i for i in range(4) if mask & 2**i and costs[i] + query + reserve <= remaining]
    winner = max([0] + [i + 1 for i in feasible], key=values.__getitem__)
    return 8 * sum(2**i for i in feasible) + winner


def exercise(call, interpret):
    counts = dict(exhaustive=0, extreme=0, random=0, interpreter=0, malformed=0)

    def compare(args, group, vm):
        expected = oracle(*args)
        if call(*args) != expected:
            raise AssertionError(("machine", args, expected))
        counts[group] += 1
        if vm:
            if interpret(*args) != expected:
                raise AssertionError(("interpreter", args, expected))
            counts["interpreter"] += 1

    for mask, eligible in product(range(16), repeat=2):
        costs = tuple(2 if eligible & 2**i else 3 for i in range(4))
        for scores in product((-1, 0, 1), repeat=5):
            compare((8, 5, 1, mask, *costs, *scores), "exhaustive",
                    mask == eligible and scores == (0, 0, 0, 0, 1))
    edge = (I64_MIN, -1, 0, 1, 15, 16, I64_MAX - 1, I64_MAX)
    for i, x in product(range(13), edge):
        args = [I64_MAX, 0, 0, 15, I64_MAX, 2, 1, 0, I64_MIN, 0, I64_MAX, 1, -1]
        args[i] = x
        compare(args, "extreme", True)
    rng = Random(127)
    for _ in range(8192):
        args = [rng.choice(edge) for _ in range(13)]
        if rng.randrange(2):
            args[:8] = [rng.getrandbits(63) for _ in range(8)]
            args[3] = rng.randrange(16)
        compare(args, "random", False)
    for x in (False, 0.1, I64_MIN - 1, I64_MAX + 1):
        try:
            checked(call, (x, *([0] * 12)))
        except ValueError:
            counts["malformed"] += 1
        else:
            raise AssertionError("unsafe ABI conversion")
    for x in (float("inf"), float("nan"), -1., True, 1e100):
        try:
            bounds([0] * 5, [x] * 5)
        except ValueError:
            counts["malformed"] += 1
        else:
            raise AssertionError("invalid radius")

    def fail(live):
        raise AssertionError(f"unnecessary query with mask {live}")

    def interval(live):
        if live != 3:
            raise AssertionError("wrong subset")
        return [1., 3., 2.5, 9., 9.], [.25, 2., .25, 0., 0.]

    if decide(call, 10, 7, 3, 15, [1]*4, fail) != Decision(0, 0, False, 7, 3):
        raise AssertionError("preflight")
    if decide(call, 10, 6, 3, 15, [1, 1, 2, 2], interval) != Decision(3, 2, True, 4, 6):
        raise AssertionError("overlapping intervals")
    tiny = lambda _: ([0., 2**-34, 0., 0., 0.], [0.]*5)
    if decide(call, 10, 6, 3, 15, [1]*4, tiny) != Decision(15, 0, True, 9, 1):
        raise AssertionError("outward rounding")
    return counts


def replay_mp1(call, path, binary=None):
    path = Path(path)
    if sha256(path.read_bytes()).hexdigest() != MP1_SHA:
        raise ValueError("expected MP1 bridge at e9baf6fc")
    spec = importlib.util.spec_from_file_location("mp1", path)
    mp1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mp1)
    combined = sha256()
    n = decisions = 0
    for depth in range(3):
        for plan in product(range(1, 5), repeat=depth):
            n += 1
            latents = [mp1.digest(f"start {m}".encode()) for m in range(4)]
            trace = mp1.Trace(n, 0, mp1.digest(b"preference"), latents)
            for index, expected in enumerate((*plan, 0)):
                # Use the point indicator only for wire transport and fixtures.
                scores = [int(i == expected) for i in range(5)]
                d = decide(call, trace.remaining, mp1.EMIT, 0, 15 if index < 2 else 0,
                           mp1.COSTS[1:], lambda _: (scores, [0]*5))
                if (d.action != expected or trace.choose(scores) != d.action
                        or trace.remaining != d.remaining):
                    raise AssertionError("MP1 action or cost disagreement")
                decisions += 1
                if d.action:
                    latents[d.action - 1] = mp1.digest(f"{n} {index}".encode())
                    trace.refined(latents)
                else:
                    trace.emitted([mp1.digest(f"out {x}".encode()) for x in latents])
            combined.update(trace.tsv().encode())
            if binary:
                trace.replay(binary)
    return dict(sessions=n, decisions=decisions, rust=bool(binary), tsv_sha256=combined.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("backend")
    parser.add_argument("--mp1", default=Path(__file__).resolve().parents[2] / "v9/mp1.py")
    parser.add_argument("--binary")
    args = parser.parse_args()
    with build(args.backend) as (call, vm, report):
        print(json.dumps(dict(build=report, differential=exercise(call, vm),
                              mp1=replay_mp1(call, args.mp1, args.binary)), indent=2))
