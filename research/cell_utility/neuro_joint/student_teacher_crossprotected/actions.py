"""All 64 fixed protected sets on two incomplete states. No early or final labels here."""
from hashlib import sha256
from itertools import permutations
from struct import unpack
from pathlib import Path
import sys
import json
import numpy as np

from .invariance import ROOT, clock, contexts, digest, emit, quotient, require

POLICIES = np.arange(64, dtype=np.uint8)[:, None]
ORDERS = tuple(permutations(range(3)))
PANEL = ROOT.parent/"student_teacher_crossedits"/"input.json"
GROUPS = [np.array([i for i in range(64) if i.bit_count() == p]) for p in range(7)]


def receivers():
    table = {}
    classes = [quotient(p) for p in range(64)]
    for visible, gap in contexts():
        options = np.zeros((64, 64, 64), dtype=np.uint8)
        active = np.zeros_like(options, dtype=bool)
        for p, partition in enumerate(classes):
            for code, states in partition.items():
                for m in states:
                    key = p, code, m & visible
                    options[key] += 1
                    active[key] |= bool(m & gap)
        table[visible, gap] = options, active
    return table


def enrollment(all_keys, width):
    # An authorized registrar simulates each grant separately, returning no protected columns.
    membership = np.zeros((145, 6), dtype=np.uint8)
    for j, keys in enumerate(all_keys):
        membership[keys, j] = 1
    require(np.all(membership[1:width+1].any(axis=1)))
    letters = np.zeros((64, width), dtype=np.uint8)
    sizes = np.zeros(64, dtype=np.int64)
    digest_stream = sha256()
    for p, group in enumerate(GROUPS[:6]):
        cols = np.array([[j for j in range(6) if not (int(x) >> j & 1)] for x in group])
        visible = membership[1:width+1, cols].transpose(1, 0, 2)
        packed = np.packbits(visible.reshape(len(group), -1), axis=1, bitorder="little")
        digest_stream.update(packed)
        sizes[group] = packed.shape[1]
        values = np.unpackbits(packed, axis=1, bitorder="little", count=width*(6-p)).reshape(visible.shape)
        require(np.array_equal(values, visible))
        letters[group] = (values << cols[:, None, :]).sum(axis=2)
    require(not (letters & POLICIES).any())
    return letters, sizes, digest_stream.digest()


def infer(table, state, known, codes, demand, *, permission=False):
    if not permission or state not in table:
        return np.full((64, len(demand)), 2, dtype=np.uint8), None
    v, u = state
    require(sum(1<<k for k in known) == v and not v & u)
    width = codes.shape[1]
    existing = np.zeros(width+1, dtype=np.uint8)
    veto = np.zeros(width+1, dtype=bool)
    for k, rows in known.items():
        for row in rows:
            existing[row[:6]] |= 1<<k
            if row[6]:
                veto[row[:6]] = True
    count, active = table[state]
    key = POLICIES, codes, existing[None, 1:]
    possible = active[key]
    sizes = count[key]
    require(sizes.min() > 0)
    justified = (sizes == 1).sum(axis=1)
    answer = np.zeros((64, width+1), dtype=np.uint8)
    answer[:, 1:] = np.where(veto[1:], 1, np.where(possible, 3, np.where(existing[1:], 2, 0)))
    result = np.zeros((64, len(demand)), dtype=np.uint8)
    for column in demand.T:
        layer = answer[:, column]
        np.copyto(result, layer, where=layer != 0)
    return np.ascontiguousarray(np.maximum(1, result)-1), justified


def statistics(rows, freq):
    bins = (rows + 3*POLICIES).ravel()
    raw = np.bincount(bins, minlength=192)
    weights = np.bincount(bins, weights=np.tile(freq, 64), minlength=192)
    require((weights < 1<<53).all() and (weights == weights.astype(np.int64)).all())
    return np.hstack([raw.reshape(64, 3), weights.astype(np.int64).reshape(64, 3)])


def run(packet):
    meta = json.loads(PANEL.read_bytes())
    require(meta["packet"] == digest(packet))
    theory = json.loads((ROOT/"invariance.json").read_bytes())
    for filename, value in theory["files"].items():
        require(digest(ROOT/filename) == value)
    tables = receivers()
    labels = sha256()
    payload = sha256()
    totals = {}
    storage = np.zeros((64,), dtype=np.int64)
    rank = 0
    with packet.open("rb") as stream:
        require(stream.read(4) == b"HED1")
        for panel in meta["records"]:
            n, size, jobs = unpack("<IIH", stream.read(10))
            require((n, size, jobs) == (panel["opportunities"], panel["states"], 468))
            sequence = np.frombuffer(stream.read(4*n), dtype="<u2").reshape(2, n)
            freq = np.bincount(sequence[0], minlength=size)
            require(np.array_equal(freq, np.bincount(sequence[1], minlength=size)))
            for _ in range(jobs):
                width = stream.read(1)[0]
                rows = np.frombuffer(stream.read(168), dtype=np.uint8).reshape(6, 4, 7)
                demand = np.frombuffer(stream.read(size*6), dtype=np.uint8).reshape(size, 6)
                stream.seek(size, 1)
                codes, lengths, local = enrollment(rows[:, :, :6], width)
                storage += lengths
                payload.update(local)
                route, direction = ORDERS[rank%6], rank//6%2
                rank += 1
                for step, source in ((3, route[1]), (5, route[0])):
                    u = (3 if step == 3 else 1<<direction) << (source*2)
                    v = (42 >> direction) & ~u if step == 3 else 63 ^ u
                    seen = {j: rows[j].copy() for j in range(6) if v >> j & 1}
                    result, full = infer(tables, (v, u), seen, codes, demand, permission=True)
                    require((infer(tables, (v, u), {}, None, demand)[0] == 2).all())
                    require((infer(tables, (0, 1), {}, None, demand, permission=True)[0] == 2).all())
                    labels.update(result)
                    name = f"{panel['mode']}-{step}-{'ART'[source]}"
                    block = totals.setdefault(name, np.zeros((64, 8), dtype=np.int64))
                    block[:, :6] += statistics(result, freq)
                    block[:, 6] += width
                    block[:, 7] += full
        require(rank == 2808 and not stream.read(1))
    combined = np.sum(list(totals.values()), axis=0)
    require(np.all(combined[:, :3].sum(axis=1) == 7529184))
    require(np.all(combined[:, 3:6].sum(axis=1) == 19030752))
    return dict(packet=digest(packet),
                files={f:digest(ROOT/f) for f in ("actions.py", "invariance.json")},
                columns=["silent", "alert", "wait", "freq_silent", "freq_alert", "freq_wait",
                         "key_opportunities", "full_membership"],
                bytes=storage.tolist(), payload=payload.hexdigest(), decisions=labels.hexdigest(),
                totals=combined.tolist(), groups={k:v.tolist() for k, v in totals.items()})


if __name__ == "__main__":
    require(len(sys.argv) == 3)
    start = clock()
    emit(start, run(Path(sys.argv[2])))
