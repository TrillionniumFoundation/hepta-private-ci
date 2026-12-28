"""Offline UTC EURUSD BI5 to the seven non-PRICE fields of R13/control.

Inputs: one UTC date directory with HHh_ticks.bi5 (or YYYY-MM-DD-HH.bi5).
Outputs: private numeric NPZ plus an aggregate provenance receipt on stdout.
No quote download, PRICE logits, optimizer, model selection or execution.
"""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import date
from hashlib import sha256
import json
import lzma
import math
import os
from pathlib import Path
import struct

for _key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"
import numpy as np
from scipy.special import gammaincc

CLOCKS = dict(Y=(6, 15, 524000), W=(13, 14, 127000), X=(13, 14, 557000),
              Z=(6, 12, 173000), A=(6, 15, 450000))
LAGS = (1, 250, 1000)
HOUR = 3600000
RECORD = struct.Struct(">IIIff")


def require(cond, reason):
    if not cond:
        raise ValueError(reason)


def decode(raw, start):
    """Equivalent to public_tick_contract.decode_hour and group_timestamps.

    A conflict is represented by bid=ask=0. Invalid files abort the run.
    """
    require(0 < len(raw) <= 4 << 20 and start % HOUR == 0, "hour input")
    dec = lzma.LZMADecompressor(memlimit=64 << 20)
    limit = 32 << 20
    body = dec.decompress(raw, max_length=limit + 1)
    require(len(body) <= limit and dec.eof and not dec.unused_data, "BI5 framing")
    require(len(body) % RECORD.size == 0, "partial record")
    groups = []
    prev = -1
    for ms, a, b, va, vb in RECORD.iter_unpack(body):
        require(prev <= ms < HOUR and 0 < b <= a, "invalid offset or price")
        require(math.isfinite(va) and math.isfinite(vb) and min(va, vb) >= 0, "volume")
        if prev == ms:
            if groups[-1][1:] != (b, a):
                groups[-1] = (start + ms, 0, 0)
        else:
            groups.append((start + ms, b, a))
        prev = ms
    return groups, dict(sha256=sha256(raw).hexdigest(), bytes=len(raw),
                        records=len(body)//RECORD.size, groups=len(groups),
                        ambiguous=sum(b == 0 for _, b, _ in groups))


def history(prefix, q):
    """Scans only the closed causal prefix. No label-validity filtering."""
    require(not prefix or prefix[-1][0] <= q, "future in prefix")
    require(prefix, "NO_CAUSAL_ANCHOR")
    require(prefix[-1][1], "CONFLICTING_ANCHOR_TIMESTAMP")
    require(q - prefix[-1][0] <= 5000, "ANCHOR_NOT_FRESH")
    out = []
    previous = None
    for g in reversed(prefix):
        ts, b, _ = g
        require(b, "CONFLICTING_INPUT_TIMESTAMP")
        if previous is not None:
            require(previous - ts <= 30000, "RAW_INPUT_PATH_GAP")
            require(out[-1][0] - ts <= 30000, "SELECTED_INPUT_GAP")
        previous = ts
        if not out or out[-1][0] - ts >= 10000:
            out.append(g)
        if len(out) == 24:
            return out[::-1]
    raise ValueError("FEWER_THAN_24_CONTIGUOUS_HISTORY_QUOTES")


def features(path):
    """R12 observed/reset and orientation use different denominators."""
    ts, bids, asks = zip(*path)
    mid2 = [b + a for b, a in zip(bids, asks)]
    first = signed = total = 0
    center = repeat = False
    for u in mid2[1:]:
        v = (u - mid2[0]) * 10000
        sign = int(v >= mid2[0]) - int(v <= -mid2[0])
        if not first and sign:
            first = sign
        if first and not sign:
            center = True
        if center and sign == first:
            repeat = True
        r = v - signed * mid2[0]
        k = (abs(r) // mid2[0]) * (1 if r > 0 else -1)
        signed += k
        total += abs(k)
    reset = repeat or total > abs(signed)
    # Match quality/ingest.py and holdout/evaluate_extra.py binary64 order.
    mid = (np.asarray(path, float)[:, 1:] / 100000.).mean(1)
    m = (mid - mid[-1]) * (1e4 / mid[-1])
    hits = np.flatnonzero(np.abs(m - m[0]) >= 1)
    up = m[hits[0]] > m[0] if len(hits) else m[0] < 0
    code = int(up) + 2 * int(reset)
    dt = np.diff(ts) / 1000.
    y = np.diff(np.asarray(mid2, float)) * 1e4 / mid2[-1]
    b = 9 + 150 * np.sum(y * y / dt)
    lo, hi = gammaincc(2 + len(dt)/2, b / np.array([3., 27.]))
    post = [lo, hi - lo, 1 - hi]
    # Preserve the archived add/subtract roundoff. No fee in the returned cost.
    cost = (2e4 * (asks[-1] - bids[-1]) / mid2[-1] + .1) - .1
    return code, post, cost


def inputs(groups, times, marks):
    rows, invalid = [], Counter()
    for slot, q in enumerate(marks):
        prefix = groups[bisect_left(times, q-900000):bisect_right(times, q)]
        try:
            path = history(prefix, q)
        except ValueError as exc:
            invalid[str(exc)] += 1
            continue
        code, post, cost = features(path)
        rows.append((slot, q - path[-1][0], code, post, cost))
    keys = ("ix", "age", "code", "post", "cost")
    panel = {k: np.asarray([r[j] for r in rows], dtype="i8" if j < 3 else "f8")
             for j, k in enumerate(keys)}
    panel["post"] = panel["post"].reshape(-1, 3)
    panel["t"] = np.asarray(marks, dtype="i8")
    return panel, dict(invalid)


def payment(groups, times, q, lag):
    """Cash endpoint relative to entry. Anchor+300s is a different label."""
    i = bisect_left(times, q+lag)
    if i == len(times) or times[i] > q+lag+5000:
        return "entry_wait"
    j = bisect_left(times, times[i]+300000)
    if j == len(times) or times[j] > times[i]+305000:
        return "exit_wait"
    if (any(not g[1] for g in groups[i:j+1]) or
            any(v-u > 30000 for u, v in zip(times[i:j], times[i+1:j+1]))):
        return "path_gap_or_conflict"
    _, b, a = groups[i]
    _, d, h = groups[j]
    return 10000*(d+h-b-a)/(a+b), 10000*(a-b+h-d)/(a+b)


def build(daydir, day="2026-12-14", *, partial=False):
    zero = (date.fromisoformat(day) - date(1970, 1, 1)).days * 86400000
    groups, hours, absent = [], {}, []
    for hour in range(5, 16):
        names = [f"{hour:02}h_ticks.bi5", f"{day}-{hour:02}.bi5"]
        files = [Path(daydir)/n for n in names if (Path(daydir)/n).is_file()]
        if not files:
            absent.append(hour)
            continue
        require(len(files) == 1, "duplicate hour name")
        with files[0].open("rb") as f:
            block, receipt = decode(f.read((4 << 20) + 1), zero+hour*HOUR)
        groups.extend(block)
        hours[str(hour)] = receipt
    require(partial or not absent, f"missing UTC hours {absent}")
    times = [g[0] for g in groups]
    panels, reports = {}, {}
    for name, (begin, end, offset) in CLOCKS.items():
        marks = [zero+h*HOUR+offset+slot*900000
                 for h in range(begin, end+1) for slot in range(4)]
        p, invalid = inputs(groups, times, marks)
        panels[name] = p
        reports[name] = dict(slots=len(marks), states=len(p["ix"]), invalid=invalid,
                             inputs_sha256=sha256(b"".join(p[k].tobytes()
                                 for k in sorted(p))).hexdigest())
    # Freeze input construction for all clocks before scoring any future path.
    for name, p in panels.items():
        pay = np.full((len(p["t"]), 3, 2), np.nan)
        bad = [Counter() for _ in LAGS]
        for s in p["ix"]:
            for j, lag in enumerate(LAGS):
                result = payment(groups, times, int(p["t"][s]), lag)
                if isinstance(result, str):
                    bad[j][result] += 1
                else:
                    pay[s, j] = result
        p["pay"] = pay
        reports[name].update(payment_missing_by_lag=bad,
                             pay_sha256=sha256(pay.tobytes()).hexdigest())
    return panels, dict(utc=day, hours=hours, missing_hours=absent, lag_ms=LAGS,
                        panels=reports, provider_available_at_ms=None)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("daydir")
    ap.add_argument("npz")
    ap.add_argument("--date", default="2026-12-14")
    ap.add_argument("--partial", action="store_true", help="disclose missing hours and keep holes")
    args = ap.parse_args()
    os.umask(0o077)
    panels, receipt = build(args.daydir, args.date, partial=args.partial)
    arrays = {n+"_"+k: v for n, p in panels.items() for k, v in p.items()}
    with Path(args.npz).open("xb") as f:
        np.savez_compressed(f, **arrays)
    receipt.update(npz_sha256=sha256(Path(args.npz).read_bytes()).hexdigest(),
                   source_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
