"""Validate both rounding paths and record all decisions with A/B feedback only."""
import ctypes
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from check_trace import H, MAX, link
from eligibility import BASE, HERE, NAMES, Q, bounds, continuous, losses, validated
from swap import check


def scalar(lib):
    f = ctypes.CDLL(str(lib.resolve())).eligibility_q24
    f.argtypes = [ctypes.c_uint64]*3
    f.restype = ctypes.c_uint64
    return f


def reference(e, r, m):
    num = m*(1024*e+(1024-m)*r)
    return (1 if num >= 0 else -1)*(abs(num)//(1024*1024))


def edge_cases(op):
    calls = 0
    values = (-H, -H+1, -1, 0, 1, H-1, H)
    for e, r, m in product(values, values, range(32, 993)):
        check(op(e+H, r+H, m)-H == reference(e, r, m), "edge")
        calls += 1
    for args in ((2*H+1, 0, 32), (0, 2*H+1, 32), (0, 0, 31), (0, 0, 993),
                 (MAX, H, 512), (H, MAX, 512), (H, H, MAX)):
        check(op(*args) == MAX, "out of range")
    return dict(valid=calls, invalid=7)


def compare(train, m, old, fused):
    a = m/1024
    bx, be, _ = bounds(m)
    initial_limit = bx+a*(bx+1/Q)
    single_limit = bx+a*bx
    x, two, one, g = train[0], 0, 0, 0
    y, e = x/Q, 0.
    failures = []
    peak = [0., 0., 0.]
    for t, u in enumerate(train[1:], 1):
        residual = x-u
        g += residual*one
        target = y-u/Q
        diff = abs(residual*one/(Q*Q) - target*e)
        impulse = old(residual+H, H, m, 1024-m)-H
        two = old(two+H, impulse+H, m, 1024-m)-H
        actual = fused(one+H, residual+H, m)-H
        check(actual == reference(one, residual, m), "one round")
        one = actual
        x = old(x+H, u+H, m, 1024-m)-H
        e = a*e+a*(1-a)*target
        y = a*y+(1-a)*u/Q
        err1, err2 = abs(e-one/Q), abs(e-two/Q)
        if err2 > initial_limit+1e-14:
            failures.append([t, m, err2, initial_limit])
        check(err1 <= single_limit+1e-14 and err2 <= be+1e-14 and
              diff <= 8*(bx+single_limit)+1e-13, "repaired bound")
        peak = [max(x, y) for x, y in zip(peak, (err1, err2, diff), strict=True)]
    return g/(Q*Q*(len(train)-1)), failures, peak


def run(folder, temporal, eligibility):
    old = link(temporal)
    fused = scalar(eligibility)
    checkset = edge_cases(fused)
    initial = json.loads((HERE/"initial_eligibility.json").read_bytes())
    output = {}
    n_clear = 0
    violations = 0
    for name in sorted(NAMES):
        seq, info = validated(folder, name)
        a, b = info["a"], info["b"]
        train = seq[:a]
        fwd = continuous(train)[1]
        bad, stats, clear, max_error, point = [], [0., 0., 0.], 0, 0., None
        for m in range(32, 993):
            g, failures, peak = compare(train, m, old, fused)
            stats = [max(x, y) for x, y in zip(stats, peak, strict=True)]
            bad.extend(failures)
            bx, _, _ = bounds(m)
            threshold = 8*bx*(2+m/1024)
            diff = abs(fwd[m-32]-g)
            max_error = max(max_error, float(diff))
            check(diff <= threshold+1e-13, "averaged direction")
            if abs(g) > threshold:
                check(g*fwd[m-32] > 0, "sign")
                clear += 1
            if m == BASE:
                choice = BASE if abs(g) <= threshold else 512 if g > 0 else 992
                wins = losses(seq[:b], a, choice, old) < losses(seq[:b], a, BASE, old)
                point = [choice, choice if wins else BASE]
        original = initial["rows"][name]["decisions"]["hia"]
        output[name] = dict(initial_bound_violations=len(bad), first=bad[0] if bad else None,
                            peak_abs_one_two_gradient=stats, max_mean_gradient_error=max_error,
                            clear=clear, fused_action=point, original_action=original)
        violations += len(bad)
        n_clear += clear
    return dict(scope="A and B only", cases=checkset, sources=output,
                initial_violations=violations, clear=n_clear, combinations=9610,
                altered=[k for k, v in output.items() if v["original_action"] != v["fused_action"]],
                temporal_sha256=sha256(temporal.read_bytes()).hexdigest(),
                eligibility_sha256=sha256(eligibility.read_bytes()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
