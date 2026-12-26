"""Generate a causal ticket from a preloaded schedule. Restart uses 32 bytes of residue."""

import argparse
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

import dispatcher as dp
import numpy as np
import select_portfolio as select

import carry as c
import fund_native as fn
import schedule6 as sch

HERE = Path(__file__).resolve().parent
FORMAT = struct.Struct("<8I")


def pack(state):
    return FORMAT.pack(*(v for row in state for v in row))


def unpack(blob):
    words = FORMAT.unpack(blob)
    return list(zip(words[::2], words[1::2], strict=True))


def shift(library, payments, state, roots):
    run = fn.open_advance(library)
    ids = []
    for b in roots:
        state[b], i = fn.shift(run, state[b], payments[b])
        ids.append(i)
    return bytes(ids), state


def restored(directory, name, roots, payments):
    library = directory / "advance.so"
    zero = [(0, 0)] * 4
    pivot = len(roots) // 2
    first, state = shift(library, payments, zero.copy(), roots[:pivot])
    token = pack(state)
    cmd = [sys.executable, "-B", str(Path(__file__).resolve()), str(library), name]
    result = subprocess.run(
        cmd, input=token + bytes(roots[pivot:]), stdout=subprocess.PIPE, check=True
    ).stdout
    actual = first + result[32:]
    expected, terminal = shift(library, payments, zero, roots)
    if actual != expected or result[:32] != pack(terminal):
        raise ArithmeticError("cold allocation replay")
    for b, p in enumerate(payments):
        if terminal[b] != p.totals(roots.count(b), (0, 0))[0]:
            raise ArithmeticError("residue")
    return list(actual), hashlib.sha256(token + result[:32]).hexdigest()


def material(seed, stage, n):
    entropy = [0xF051C, seed, int(stage == "rav")]
    rng = np.random.default_rng(entropy)
    order = rng.permutation(n)
    outages = rng.integers(8, size=(n, 2), dtype=np.uint8) == 0
    iid = rng.integers(c.D, size=n, dtype=np.uint64)
    return order, outages, iid


def phased(directory, payments, roots, seed, stage):
    rng = np.random.default_rng([119481, seed, int(stage == "rav")])
    state = [(int(rng.integers(c.D)), int(rng.integers(q.first))) for q in payments]
    return list(shift(directory / "advance.so", payments, state, roots)[0])


def audit(items, ids, roots):
    if len(items) != 4 or len(ids) != len(roots):
        raise ValueError("selection")
    total = np.zeros(4, dtype=np.int64)
    maximum = total.copy()
    minimum = total.copy()
    window = total.copy()
    count = total.copy()
    excess = 0
    violations = 0
    for b, i in zip(roots, ids, strict=True):
        amount = c.pr.valid("joint", items[b][i][0])
        total[b] += amount - 73
        maximum[b] = max(maximum[b], total[b])
        minimum[b] = min(minimum[b], total[b])
        window[b] = max(window[b], total[b] - minimum[b])
        count[b] += 1
        excess = max(excess, int(total.sum()))
        violations += int(total.sum() > 0)
    return {
        "count": count.tolist(),
        "residual": (-total).tolist(),
        "root_prefix": maximum.tolist(),
        "root_window": window.tolist(),
        "prefix": excess,
        "negative_count": violations,
        "digest": hashlib.sha256(bytes(ids)).hexdigest(),
    }


def dispatch(directory, name, rows, roots, table, run, iid, seed, stage):
    payments = [c.Payment.parse(x) for x in rows]
    funded, receipt = restored(directory, name, roots, payments)
    phase = phased(directory, payments, roots, seed, stage)
    independent = [
        sch.read(dp.call(run, table, b, int(t), 0))[0]
        for b, t in zip(roots, iid, strict=True)
    ]
    routes = {"zero": funded, "phase": phase, "iid": independent}
    records = {k: audit(rows, ids, roots) for k, ids in routes.items()}
    for b, payment in enumerate(payments):
        if records["zero"]["root_prefix"][b] or any(
            records[k]["root_window"][b] > payment.capacity()[0]
            for k in ("zero", "phase")
        ):
            raise ArithmeticError("unexpected unfunded arrival")
    return routes, records, receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("library", type=Path)
    parser.add_argument("name")
    args = parser.parse_args()
    raw = sys.stdin.buffer.read()
    state = unpack(raw[:32])
    if any(x >= 4 for x in raw[32:]):
        raise ValueError("unknown root")
    rows = sch.rows(select.verified()["models"][args.name])
    ids, after = shift(
        args.library, [c.Payment.parse(row) for row in rows], state, list(raw[32:])
    )
    sys.stdout.buffer.write(pack(after) + ids)
