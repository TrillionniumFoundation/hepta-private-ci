"""Single first-tick absolute quote, 29 bits, with exact inequalities and packed replay."""
import argparse
import json
from fractions import Fraction as Q
from math import factorial
from pathlib import Path

import numpy as np
from scipy.linalg import hadamard
from distributed.fit import LAMBDA, N
from entropy.study import features
from flow.paired import load
from graded.refine import decimal
from implicit.cell import R0, prescribe, step
from implicit import tube as T
from implicit.certify import bern, grid
from onset.margin import ERR, NOISE, RATE, rounded


ROOT = Path(__file__).resolve().parent
BITS = 29
LEVELS = 2**BITS - 1
LOW, HIGH = Q("-.225"), Q("-.207")
HALF = (HIGH-LOW)/2
LIP = Q("2.67")
EXTRA = Q("1e-11")
HOP = LIP*(HALF/LEVELS + NOISE) + EXTRA
MONITOR = Q("1e-15")


def command(mid):
    c, r, _, _ = T.field(mid)
    return mid/T.A + c + T.MU/T.A*(r-T.R0)


def exponential_minus_one(x, degree):
    assert -1 < x < 0
    return sum(x**j/factorial(j) for j in range(1, degree+1))


def geometry():
    digest = T.certificate()["sha256"]
    T.smooth()
    assert T.A == Q(".225") and NOISE == Q("1e-13") and N == 1024
    assert RATE == 2**27 and ERR == Q(32, 2*RATE)
    a, b = Q("-.127"), Q("-.116")
    assert command(a) < Q("-.52") and command(b) > Q("-.48")
    # Alternating series for exp(2m)-1, with margins for a sensor offset.
    left = exponential_minus_one(2*a, 3) - NOISE
    right = exponential_minus_one(2*b, 4) + NOISE
    assert LOW < left < right < HIGH
    lo, hi = Q("-.15"), Q("-.09")
    assert exponential_minus_one(2*lo, 2) < LOW
    assert exponential_minus_one(2*hi, 1) > HIGH
    peak = max(1 + T.A*max(bern(dc)) + T.MU*max(bern(dr))
               for i, (_, _, dc, dr) in enumerate(T.POLY)
               if grid(i) <= hi and grid(i+1) >= lo)
    lip = peak/(2*T.A*(1+LOW))
    assert peak < Q(".930313") and lip < LIP
    assert HOP < Q("5.502637e-11")
    # Binary64 monitor only: product, addition, subtraction and final scale.
    # With |x|,|w| <= 8, |z|<16, alpha<.002, the absolute guard holds
    # irrespective of how libm or the solver produced the stored z.
    assert Q(".002")*(Q(1,2**47)+2*Q(1,2**46))+Q(1,2**54) < MONITOR
    return dict(table=digest, bits=BITS, quote_range=[str(LOW), str(HIGH)],
                noise=str(NOISE), extra=str(EXTRA), max_slope=decimal(peak),
                inverse_lipschitz=decimal(lip), max_hop_drive=decimal(HOP, places=24))


def bounds(row):
    x, w = row["x_units"], row["w_units"]
    assert x > 0 and w > 0 and 2*x*w < 2**63
    scale = Q(*row["scale_ratio"])
    assert scale > 0
    gap = Q(row["grid_margin"], RATE**2) - 2*((x+w)*ERR/RATE + ERR**2)
    radius = scale*(Q(x, RATE)+ERR)*(Q(w, RATE)+ERR) + N*HOP
    budget = N*HOP/scale
    allowance = gap*scale/(2*N)
    assert radius < Q(".02") and gap > 2*budget
    # Failure of this sufficient test at 28 bits says nothing about optimality.
    test28 = LIP*(HALF/(2**28-1) + NOISE) + EXTRA
    return dict(task=row["task"], rows=row["rows"], margin_lower=decimal(gap, True),
                max_radius=decimal(radius), score_error=decimal(budget),
                remaining_gap=decimal(gap-2*budget, True),
                hop_allowance=decimal(allowance, True, 24), test28=bool(test28 < allowance))


def pack(raw):
    assert np.min(raw) >= float(LOW) and np.max(raw) <= float(HIGH)
    levels = np.rint((raw-float(LOW))*(LEVELS/float(HIGH-LOW)))
    assert levels.min() >= 0 and levels.max() <= LEVELS
    words = levels.astype("<u4").reshape(-1, 1)
    bits = np.unpackbits(words.view(np.uint8), axis=1, bitorder="little")[:, :BITS]
    return np.packbits(bits, bitorder="little").tobytes()


def unpack(packet, shape):
    count = int(np.prod(shape))
    assert len(packet) == (count*BITS+7)//8
    bits = np.unpackbits(np.frombuffer(packet, np.uint8), bitorder="little")
    assert not np.any(bits[count*BITS:])
    words = np.zeros((count, 32), np.uint8)
    words[:, :BITS] = bits[:count*BITS].reshape(count, BITS)
    codes = np.packbits(words, axis=1, bitorder="little").view("<u4").reshape(shape)
    return float(LOW) + codes*(float(HIGH-LOW)/LEVELS)


def replay(x, w, scale, labels, proof, bias):
    assert 0 < scale < .002 and x.dtype == w.dtype == np.dtype("float64")
    assert np.max(abs(x)) <= 8 and np.max(abs(w)) <= 8
    ref = x@w
    state = np.zeros_like(ref)
    peak, local, sent = 0., 0., 0
    for j in range(N):
        target = state + x[:, j, None]*w[j]
        p = -.5 + scale*target
        peak = max(peak, float(np.max(abs(p+.5))))
        assert peak < .02
        s, _ = step(0., R0, p, .45, 1.)
        packet = pack(np.expm1(s) + bias)
        sent += len(packet)
        raw = unpack(packet, state.shape)
        decoded, _ = prescribe(0., R0, np.log1p(raw), .45, 1.)
        state = (decoded+.5)/scale
        assert np.max(abs(state)) < 16
        local = max(local, float(scale*np.max(abs(state-target))))
    error = float(np.max(abs(state-ref)))
    winner = state.argmax(1)
    assert np.isfinite(state).all() and Q(local)+MONITOR < HOP
    assert error < float(proof["score_error"]) and np.array_equal(winner, ref.argmax(1))
    assert sent == N*((ref.size*BITS+7)//8)
    return dict(task=proof["task"], bias=bias, rows=len(state), lanes=ref.size,
                quotes=N*ref.size, packed_bytes=sent, max_radius=peak, max_hop_drive=local,
                max_score_error=error, correct=int(np.sum(winner == labels)), changed=0)


def trial(data, row, proof):
    task = row["task"]
    x, y, _, n, t = load(data, task, 13)
    f = features(x, n, task)
    a = f[:n]
    h = hadamard(N, dtype=float)[:a.shape[1]]/32
    w = h.T@np.linalg.solve(a.T@a/n + LAMBDA*np.eye(len(h)), a.T@y[:n]/n)
    scale = float(.017/np.sqrt(1.+25.*np.linalg.norm(w, axis=0).max()**2))
    z = f[t:]@h
    # Bind the margin proof to the actual binary64 matrices of this replay.
    p, u = rounded(z)
    q, v = rounded(w.T)
    assert u == row["x_units"] and v == row["w_units"] and 2*u*v < 2**63
    scores = p@q.T
    order = np.sort(scores, axis=1)
    assert int(np.min(order[:, -1]-order[:, -2])) == row["grid_margin"]
    assert len(z) == row["rows"]
    assert np.array_equal(scores.argmax(1), (z@w).argmax(1))
    # Some BLAS builds round the scalar norm differently. Recheck the exact
    # bounds with this run's binary scale before comparing to the stored one.
    current = bounds(dict(row, scale_ratio=list(scale.as_integer_ratio())))
    assert abs(float(current["score_error"])-float(proof["score_error"])) < 1.e-14
    records = [replay(z, w, scale, y[t:].argmax(1), current, b)
               for b in (0., float(NOISE))]
    print(task, records, flush=True)
    return records


def check(records, tests):
    assert len(records) == 6
    for b in (0., float(NOISE)):
        group = [r for r in records if r["bias"] == b]
        assert sum(r["rows"] for r in group) == 3847
        assert sum(r["quotes"] for r in group) == 24004608
        assert [r["correct"] for r in group] == [328, 2713, 327]
        for r, proof in zip(group, tests, strict=True):
            assert r["task"] == proof["task"] and r["rows"] == proof["rows"]
            assert r["max_radius"] < .02 and Q(r["max_hop_drive"])+MONITOR < HOP
            assert r["max_score_error"] < float(proof["score_error"]) and r["changed"] == 0
            assert r["packed_bytes"] == N*((r["lanes"]*BITS+7)//8)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Use Python without -O for all exact checks")
    parser = argparse.ArgumentParser()
    parser.add_argument("data", nargs="?")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    path = ROOT/"single.json"
    summaries = json.loads((ROOT/"margin.json").read_text())
    proof = geometry()
    tests = [bounds(row) for row in summaries]
    assert [r["test28"] for r in tests] == [False, True, True]
    print(proof, tests, flush=True)
    if args.data:
        records = [r for row, test in zip(summaries, tests, strict=True)
                   for r in trial(args.data, row, test)]
        check(records, tests)
    if args.write:
        if not args.data:
            parser.error("--write requires the data directory")
        path.write_text(json.dumps(dict(proof=proof, bounds=tests, replay=records), indent=2)+"\n")
    old = json.loads(path.read_text())
    assert proof == old["proof"] and tests == old["bounds"]
    check(old["replay"], tests)
    if args.data:
        for current, saved in zip(records, old["replay"], strict=True):
            assert all(current[k] == saved[k] for k in current if not k.startswith("max_"))
