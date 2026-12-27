"""Tied-bank online terminal codes. Offline interval checks and raw-data replay."""
import argparse
from collections import Counter
from fractions import Fraction as Q
import json
from math import floor

import numpy as np
from threadpoolctl import threadpool_limits

from charge import bound as B, restart_bound as J
from charge.tied import (ROOT, FILE as TIED, TASKS, N, RATE, ERR, PREFIX, OVERHEAD,
                         iter_tied, quantized)
from graded.refine import decimal

FILE = ROOT/"adaptive.json"
FIRST, LAST = 19, 25
PHASE = 2**16
SEAM = Q("1e-6")
LOCAL = Q("4.45e-12")
STEP = Q(1, 2**48)
LIMIT = B.SINGLE
BASE = N*LOCAL+J.OFFSET+B.RAW/B.SLOPE_MIN+B.SENSOR/B.DT+B.DECODE
BITS = range(FIRST, LAST+1)


def physical(full=False):
    data = json.loads((ROOT/"restart_bound.json").read_text())["restart"]
    if full:
        from charge.prefix import dynamics
        assert J.invariant() == data
        assert Q(dynamics(data)["charge"]) == PREFIX
    # Sensitivity is bounded in J.invariant for |s| < .03. Observe the
    # difference between a bound on the raw drive and a bound on Q increments.
    obs = data["observer"]
    assert Q("1.065")*Q(obs["main_drive_error"])+B.RATIO*Q(obs["slow_update"]) < LOCAL
    assert LOCAL < B.LOCAL and Q(obs["terminal_drive_error"]) < B.RAW
    assert B.DT == Q(".45") and LIMIT == Q(".025") and Q(data["tail_s"])+B.SENSOR < LIMIT
    assert N*B.LOCAL+J.OFFSET == OVERHEAD and Q(data["primer_charge"]) < PREFIX
    assert Q(json.loads((ROOT/"prefix.json").read_text())["certificate"]["charge"]) == PREFIX


def scale(raw):
    """Return the exact rational value of the newly stored floating scale."""
    return Q(float(raw*15/16))


def width(b):
    return (2*LIMIT/B.DT)/(1 << b)


def error(b):
    return BASE+width(b)/2


def threshold(b, alpha):
    # A strict integer comparison code_gap > cutoff is implementable directly.
    return max(2*error(b), alpha*SEAM+2*B.DECODE)


def cutoff(b, alpha):
    return floor(threshold(b, alpha)/width(b))


def required(b, alpha, online):
    return (2*error(b)+(threshold(b, alpha) if online else alpha*SEAM))/alpha


def first_pass(gap, alpha, online):
    return next(b for b in range(1, 33) if gap > required(b, alpha, online))


def integer_gap(b, alpha, phase=0):
    # The rival's upper endpoint lies at least phase/PHASE into its bin.
    # At the same time the winner's lower endpoint is ahead by alpha*gap-2*BASE.
    return (2*BASE+(cutoff(b,alpha)+1-Q(phase,PHASE))*width(b))/alpha


def online_upper(gap, alpha, phase=0):
    return next(b for b in BITS if gap > integer_gap(b,alpha,phase if b==LAST else 0))


def exact_scores(row, w, m):
    """Fraction sum of products of the stored float64 arrays, in exact reals."""
    r = N//m
    x = [Q(float(v)) for v in row[:m]]
    return [r*sum(t*Q(float(v)) for t,v in zip(x,col[:m], strict=True)) for col in w.T]


def top_gap(z):
    order = sorted(range(len(z)), key=z.__getitem__, reverse=True)
    return order[0], z[order[0]]-z[order[1]]


def ends(z, raw):
    """Old endpoints, no sensor noise, exact rational rounding to nearest even."""
    codes = [round((B.DT*Q(raw)*s+LIMIT)*(2**19-1)/(2*LIMIT)) for s in z]
    assert min(codes) >= 0 and max(codes) < 2**19
    return top_gap(codes)[1]*(2*LIMIT)/(B.DT*Q(raw)*(2**19-1))


def decide(codes, alpha):
    """All categories use one nested code per held sample. No teacher or labels."""
    stop = np.zeros(len(codes), dtype=np.int64)
    win = np.full(len(codes), -1, dtype=np.int64)
    for b in BITS:
        pending = np.flatnonzero(stop == 0)
        if not len(pending):
            break
        code = codes[pending] >> (LAST-b)
        ordered = np.sort(code, axis=1)
        ok = ordered[:, -1]-ordered[:, -2] > cutoff(b, alpha)
        stop[pending[ok]] = b
        win[pending[ok]] = code[ok].argmax(1)
    return stop, win


def histogram(bits):
    return [int((bits == b).sum()) for b in BITS]


def replay(item):
    x, w, m, grid = (item[k] for k in ("x", "w", "m", "grid"))
    u = item["xgrid"][1]
    a = scale(grid["scale"])
    z = x@w
    winner = z.argmax(1)
    assert quantized(item["xgrid"], w, winner, m) == grid
    # A separate numerical check of the receiver on noiseless float64 scores.
    # The proof below uses the exact integer inequalities, not these float codes.
    code = np.floor((float(B.DT)*float(a)*z+float(LIMIT))*
                    ((1 << LAST)/float(2*LIMIT))).astype(np.int64)
    assert code.min() >= 0 and code.max() < 1 << LAST
    err = (u+grid["w"])*ERR/RATE+ERR**2
    unresolved = item["unresolved"]
    ok = np.ones(len(x), dtype=bool)
    ok[unresolved] = False
    ordered_gaps = item["gaps"]
    ordinary = int(ordered_gaps[ok].min())
    worst = np.zeros(len(x), dtype=np.int64)
    for b in BITS:
        limit = floor(RATE**2*(integer_gap(b,a)+2*err))
        worst[(worst == 0) & ok & (ordered_gaps > limit)] = b
    exact_lowers, phases, extreme = [], [], []
    old_fails, old_seam = 0, 0
    for i in unresolved:
        exact = exact_scores(x[i], w, m)
        true, gap = top_gap(exact)
        assert true == winner[i]
        old_gap = ends(exact, grid["scale"])
        assert old_gap == 0 or old_gap > Q("1e-5")
        old_fails += int(old_gap == 0)
        old_seam += int(gap < Q("1e-5"))
        code[i] = [floor((B.DT*a*s+LIMIT)*(1 << LAST)/(2*LIMIT)) for s in exact]
        # Same extreme signed disturbance before quantization for all bit levels.
        # This is a test of the abstract envelope, not a physical trajectory.
        rails = np.array([floor((a*s+(BASE-B.DECODE)*(-1 if j==true else 1))/width(LAST))
                          +(1 << (LAST-1)) for j,s in enumerate(exact)], dtype=np.int64)
        assert 0 <= rails.min() and rails.max() < 1 << LAST
        stress, noisy = decide(rails[None, :], a)
        assert noisy[0] == true
        extreme.append(int(stress[0]))
        lo = floor(gap/STEP)
        assert lo*STEP <= gap < (lo+1)*STEP
        exact_lowers.append(lo)
        if lo*STEP <= integer_gap(LAST,a):
            # Need only a fractional bin index, not the scores or their class.
            runner = sorted(exact)[-2]
            phase = floor(PHASE*(((a*runner+BASE)/width(LAST)) % 1))
            phases.append(phase)
        else:
            phase = 0
        worst[i] = online_upper(lo*STEP, a, phase)
        assert FIRST <= stress[0] <= worst[i]
    assert not phases or len(unresolved) == 1
    assert np.all(worst > 0)
    stop, pred = decide(code, a)
    assert np.array_equal(pred, winner)
    assert np.all((FIRST <= stop) & (stop <= worst))
    return dict(ordinary=ordinary, exact_min=min(exact_lowers, default=None),
                phase=min(phases, default=0),
                old_ideal_fail=old_fails, old_ideal_seam=old_seam,
                nominal=histogram(stop), upper=histogram(worst), extreme=histogram(np.array(extreme)))


def verify(items, data, verbose=True):
    assert [row["task"] for row in data] == list(TASKS)
    assert len(items) == len(TASKS)
    totals = Counter()
    minima = []
    for batch, task in zip(items, data, strict=True):
        label, u, c, n = (task[k] for k in ("task", "x_units", "classes", "test"))
        assert len(batch) == len(task["streams"])
        count = Counter()
        lower, peak, on_slack, off_slack, ideal = [], [], [], [], []
        for stream, src in zip(batch, task["streams"], strict=True):
            assert stream["seed"] == src["seed"]
            for record, grid in zip(stream["rows"], src["grid"], strict=True):
                a = scale(grid["scale"])
                assert 0 < a <= Q(grid["scale"])
                assert 0 < 2*u*grid["w"] < 2**63 and Q(u,RATE)+ERR <= 5
                assert a*5*(Q(grid["w"],RATE)+ERR) < B.CAP
                err = (u+grid["w"])*ERR/RATE+ERR**2
                peak.append(a*(Q(grid["peak"],RATE**2)+err)+OVERHEAD)
                assert peak[-1] < PREFIX
                gap = Q(record["ordinary"], RATE**2)-2*err
                q = record["exact_min"]
                bad = grid["unresolved"]
                assert 0 <= record["old_ideal_fail"] <= bad and 0 <= record["old_ideal_seam"] <= bad
                assert (q is None) == (bad == 0)
                if q is None:
                    assert record["ordinary"] == grid["gap"]
                else:
                    assert 0 < q and (q+1)*STEP > Q(grid["gap"],RATE**2)-2*err
                    assert q*STEP <= Q(grid["gap"],RATE**2)+2*err
                    assert record["ordinary"] >= grid["gap"]
                    gap = min(gap, q*STEP)
                lower.append(gap)
                ideal.append(gap-2*BASE/a)
                phase = record["phase"]
                assert 0 <= phase < PHASE
                if phase:
                    assert bad == 1 and gap == q*STEP and gap <= integer_gap(LAST,a)
                on_slack.append(gap-integer_gap(LAST,a,phase))
                off_slack.append(gap-required(24,a,False))
                assert on_slack[-1] > 0 and off_slack[-1] > 0
                continuous = first_pass(gap, a, True)
                integer = next(b for b in range(1,33) if gap > integer_gap(b,a))
                online = online_upper(gap, a, phase)
                offline = first_pass(gap, a, False)
                assert offline <= online <= LAST and integer <= continuous
                for kind in ("nominal", "upper"):
                    hist = record[kind]
                    assert len(hist) == len(BITS) and min(hist) >= 0 and sum(hist) == n
                    for b, freq in zip(BITS, hist, strict=True):
                        count[kind+"_bits"] += b*c*freq
                        count[kind+"_extra"] += freq if b > FIRST else 0
                        count[kind+"_b"+str(b)] += freq
                assert sum(record["extreme"]) == bad
                for b, freq in zip(BITS, record["extreme"], strict=True):
                    assert freq >= 0
                    count["extreme_b"+str(b)] += freq
                for j in range(len(BITS)):
                    assert sum(record["nominal"][:j]) >= sum(record["upper"][:j])
                assert max(b for b,num in zip(BITS,record["upper"],strict=True) if num) == max(FIRST, online)
                count["offline_"+str(offline)] += 1
                count["online_"+str(online)] += 1
                count["phase_used"] += int(phase != 0)
                count["continuous_peak"] = max(count["continuous_peak"],continuous)
                count["integer_peak"] = max(count["integer_peak"],integer)
                count["rounds"] += 1
                count["cases"] += n
                count["old_pending"] += bad
                count["old_ideal_fail"] += record["old_ideal_fail"]
                count["old_ideal_seam"] += record["old_ideal_seam"]
                count["channels"] += n*c
                count["offline_bits"] += offline*n*c
        info = dict(min_gap=decimal(min(lower),True,18),
                    peak=decimal(max(peak),places=18),
                    analog_remaining=decimal(min(ideal),True,18),
                    online_slack=decimal(min(on_slack),True,18),
                    offline24_slack=decimal(min(off_slack),True,18),
                    continuous_peak=count.pop("continuous_peak"),
                    integer_peak=count.pop("integer_peak"))
        minima.append(info)
        if verbose:
            print(label, info, dict(sorted(count.items())))
        totals.update(count)
    assert totals["old_pending"] == 51 and totals["rounds"] == 384
    assert totals["cases"] == 492416 and totals["channels"] == 23442*128
    if verbose:
        print("total", dict(sorted(totals.items())))
    return dict(bounds=minima, totals=dict(totals))


def main():
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", nargs="?")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    if args.write and not args.data:
        parser.error("--write requires data")
    physical(args.full)
    data = json.loads(TIED.read_text())
    if args.data:
        batches = []
        for task in TASKS:
            streams = []
            for item in iter_tied(args.data, task):
                if item["step"] == 1:
                    streams.append(dict(seed=item["seed"],rows=[]))
                streams[-1]["rows"].append(replay(item))
            batches.append(streams)
            print(task, "recomputed", flush=True)
        generated = dict(rows=batches, **verify(batches, data, False))
        if args.write:
            FILE.write_text(json.dumps(generated, indent=1)+"\n")
    saved = json.loads(FILE.read_text())
    assert saved == dict(rows=saved["rows"], **verify(saved["rows"], data))
    if args.data:
        assert generated == saved


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
