"""Exact continuous forward/reverse traces, fixed-point HIA, and a locked one-step decision."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from check_trace import H, link
from eligibility_sources import NAMES, read
from swap import Q, check, encode

HERE = Path(__file__).resolve().parent
COARSE = (32, 128, 256, 512, 768, 896, 992)
BASE = 768


def direct(seq, a):
    x = seq[0]
    cost = 0
    for u in seq[1:]:
        cost = cost + 0.5*(x-u)**2
        x = a*x+(1-a)*u
    return cost/(len(seq)-1)


def continuous(train):
    seq = np.asarray(train, dtype=np.float64)/Q
    a = np.arange(32, 993, dtype=np.float64)/1024
    init = np.full_like(a, seq[0])
    x, e = init, np.zeros_like(a)
    loss, fwd, trunc, recent = [np.zeros_like(a) for _ in range(4)]
    tape = []
    for u in seq[1:]:
        residual = x-u
        tape.append(residual)
        loss += 0.5*residual**2
        fwd += residual*e
        trunc += residual*recent
        recent = a*(1-a)*residual
        e = a*e+recent
        x = a*x+(1-a)*u
    # Differentiate through the complete history, from the last scored error.
    adj = np.zeros_like(a)
    reverse = np.zeros_like(a)
    for residual in reversed(tape):
        reverse += adj*a*(1-a)*residual
        adj = residual+a*adj
    eta = np.log(a/(1-a))
    h = 1e-5
    fd = (direct(seq, 1/(1+np.exp(-eta-h)))-direct(seq, 1/(1+np.exp(-eta+h))))/(2*h)
    n = len(tape)
    return loss/n, fwd/n, reverse/n, fd, trunc/n


def bounds(m):
    a = m/1024
    bx = 1/(Q*(1-a))
    be = bx+a*(bx+1/Q)
    return bx, be, 8*(bx+be)


def fixed(seq, m, api):
    # Use three calls to the same offset-Q24 primitive. First compute
    # trunc(a*(x-u)) as a low-pass step from x-u toward zero.
    x, e, g = seq[0], 0, 0
    xx, ee = x/Q, 0.
    a = m/1024
    bx, be, bg = bounds(m)
    high = [0., 0., 0.]
    for u in seq[1:]:
        r = x-u
        g += r*e
        real = xx-u/Q
        dg = abs(real*ee-r*e/(Q*Q))
        impulse = api(r+H, H, m, 1024-m)-H
        e = api(e+H, impulse+H, m, 1024-m)-H
        x = api(x+H, u+H, m, 1024-m)-H
        ee = a*ee+a*(1-a)*real
        xx = a*xx+(1-a)*(u/Q)
        dx, de = abs(x/Q-xx), abs(e/Q-ee)
        if dx > bx+1e-14 or de > be+1e-14 or dg > bg+1e-13:
            raise ArithmeticError((m, dx, de, dg))
        high[0] = max(high[0], dx)
        high[1] = max(high[1], de)
        high[2] = max(high[2], dg)
    return g/(Q*Q*(len(seq)-1)), high


def losses(seq, start, m, api):
    x = seq[0]
    total = 0
    for i, u in enumerate(seq[1:], 1):
        if i >= start:
            total += (x-u)**2
        x = u if m == 0 else api(x+H, u+H, m, 1024-m)-H
        check(-4*Q <= x <= 4*Q, "prediction")
    return total


def propose(g):
    if abs(g) <= bounds(BASE)[2]:
        return BASE
    return 512 if g > 0 else 992


def select(seq, a, b, api):
    train = seq[:a]
    _, forward, backward, _, truncated = continuous(train)
    g, _ = fixed(train, BASE, api)
    grad = dict(hia=g, reverse=float(backward[BASE-32]),
                short=float(truncated[BASE-32]), forward=float(forward[BASE-32]))
    costs = {m: losses(seq[:b], a, m, api) for m in COARSE}
    decisions = {}
    for name, value in grad.items():
        m = propose(value)
        decisions[name] = [m, m if costs[m] < costs[BASE] else BASE]
    return dict(gradients=grad, decisions=decisions, tuned=min(COARSE, key=costs.get))


def validated(folder, name):
    seq, info = read(folder, name)
    expect = json.loads((HERE/"eligibility_sources.json").read_bytes())["files"][name]
    check(info == expect, "source or split")
    return seq, info


def freeze(folder, library, out):
    api = link(library)
    payload = {}
    for name in NAMES:
        seq, info = validated(folder, name)
        payload[name] = select(seq[:info["b"]], info["a"], info["b"], api)
    raw = encode(dict(library=sha256(library.read_bytes()).hexdigest(), rows=payload))
    with out.open("xb") as f:
        f.write(raw)
    print(sha256(raw).hexdigest())


def examine(folder, lib, gpu=None):
    api = link(lib)
    if gpu is not None:
        matrix = np.load(gpu, allow_pickle=False)
        check(matrix.shape == (10, 961, 2) and np.isfinite(matrix).all(), "CUDA array")
    names = sorted(NAMES)
    report = {}
    comparisons = 0
    steps = 0
    for i, name in enumerate(names):
        seq, info = validated(folder, name)
        train = seq[:info["a"]]
        loss, forward, reverse, fd, truncated = continuous(train)
        backerr = float(np.max(abs(forward-reverse)))
        fderr = float(np.max(abs(forward-fd)))
        check(backerr < 1e-11 and fderr < 1e-7, "continuous gradient")
        full, maxima = zip(*(fixed(train, m, api) for m in range(32, 993)), strict=True)
        gap = np.abs(forward-full)
        bound = np.array([bounds(m)[2] for m in range(32, 993)])
        check(bool(np.all(gap <= bound+1e-13)), "gradient bound")
        clear = np.abs(full) > bound
        check(np.all(np.sign(forward)[clear] == np.sign(full)[clear]), "direction")
        row = dict(reverse_error=backerr, finite_difference_error=fderr,
                   fixed_gradient_error=float(gap.max()), peak_step_error=np.max(maxima, axis=0).tolist(),
                   clear_directions=int(sum(clear)), ambiguous=int(sum(~clear)),
                   short_sign_changes=int(sum(np.sign(truncated) != np.sign(forward))))
        if gpu is not None:
            err = np.max(np.abs(matrix[i]-np.stack([loss, forward], axis=-1)), axis=0)
            row["autograd_error"] = err.tolist()
            check(np.max(err) < 1e-11, "GPU versus eligibility")
        report[name] = row
        comparisons += len(full)
        steps += (len(train)-1)*len(full)
    return dict(sources=report, combinations=comparisons, steps=steps, calls=3*steps,
                clear=sum(r["clear_directions"] for r in report.values()),
                short_sign_changes=sum(r["short_sign_changes"] for r in report.values()))


def report(folder, library, locked, pin):
    api = link(library)
    raw = locked.read_bytes()
    check(sha256(raw).hexdigest() == pin, "action binding")
    data = json.loads(raw)
    check(data["library"] == sha256(library.read_bytes()).hexdigest(), "binary")
    out = {}
    for name in NAMES:
        seq, info = validated(folder, name)
        a, b = info["a"], info["b"]
        row = data["rows"][name]
        check(select(seq[:b], a, b, api) == row, "frozen choice")
        chosen = {k: v[1] for k, v in row["decisions"].items()}
        chosen.update(parent=BASE, tuned=row["tuned"], previous=0)
        n = len(seq)-b
        errors = {k: losses(seq, b, m, api) for k, m in chosen.items()}
        from fractions import Fraction
        unit = float(Fraction(info["units_per_q24_unit"]))
        scores = {k: err/(2*n*Q*Q) for k, err in errors.items()}
        out[name] = dict(n=n, selected=chosen, losses=scores,
                         raw_rmse={k: (2*v)**0.5*unit for k, v in scores.items()},
                         passed=all(errors["hia"] < errors[k] for k in ("parent","tuned","previous")))
    means = {k: sum(r["losses"][k] for r in out.values())/len(NAMES) for k in out[NAMES[0]]["losses"]}
    return dict(choices_sha256=pin, by_source=out, mean=means, n=sum(r["n"] for r in out.values()),
                passed=sum(r["passed"] for r in out.values()))


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        freeze(*map(Path, sys.argv[2:]))
    elif sys.argv[1] == "check":
        print(json.dumps(examine(*map(Path, sys.argv[2:])), sort_keys=True, indent=2))
    elif sys.argv[1] == "report":
        print(json.dumps(report(*map(Path, sys.argv[2:5]), sys.argv[5]), sort_keys=True, indent=2))
    else:
        raise SystemExit("freeze, check or report")
