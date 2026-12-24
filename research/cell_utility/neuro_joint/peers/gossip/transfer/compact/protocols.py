"""Binary serialization and independent local solves for each communication policy."""
import numpy as np

from ..selector import check
from ..scaling.optimize import fit_weights, full, grouped
from ..scaling.sketch import Replay, quantize, split
from .fields import (D, N, SLOTS, bucket, contribution, deserialize, mean_table,
                     pack, peers, prediction, quantized, serialize, unpack)


TREE = {"tree6": (6, 8), "tree4": (4, 8), "tree8": (8, 8),
        "tree16": (16, 8), "tree6x16": (6, 16)}
MODES = ("direct", *TREE, "star", "central16", "central8", "previous")


def priors(results):
    return np.stack([x.prior for x in results])


def short_report(results):
    return dict(max_steps=max(x.steps for x in results), max_gap=max(x.gap for x in results))


def direct(local, traffic):
    raw = [pack(quantized(item[0], 16), 16) for item in local]
    out = []
    for i, item in enumerate(local):
        candidates = []
        for j, value in enumerate(raw):
            if i != j:
                received = traffic.exchange(b"B", (j, i), value)
                candidates.append(unpack(received, 16) / 65535.)
        out.append(fit_weights(item, np.ones(N-1), np.stack(candidates)))
    return priors(out), dict(**short_report(out), wire=traffic.end())


def central_upload(item, bits):
    p, u, b = item
    active = (u != 0) | (b != 0)
    moments = np.column_stack((u[active], b[active])).astype("<f8" if bits == 16 else "<f2")
    return pack(quantized(p, bits), bits) + pack(active.astype(int), 1) + moments.tobytes()


def central_decode(raw, bits):
    stop = D * bits // 8
    end = stop + D // 8
    check(bits in (16, 8) and len(raw) >= end, "central packet")
    p = unpack(raw[:stop], bits) / (2**bits - 1)
    mask = unpack(raw[stop:end], 1).astype(bool)
    uv = np.zeros((D, 2))
    data = np.frombuffer(raw[end:], dtype="<f8" if bits == 16 else "<f2")
    check(len(data) == 2 * int(mask.sum()), "masked length")
    uv[mask] = data.reshape(-1, 2)
    check(np.isfinite(uv).all() and (uv[:, 1] >= 0).all(), "validation moments")
    return p, uv[:, 0], uv[:, 1]


def central(local, bits, traffic):
    items = [central_decode(traffic.exchange(b"U", i, central_upload(item, bits)), bits)
             for i, item in enumerate(local)]
    results = full(items)
    received = []
    for i, item in enumerate(results):
        body = pack(quantized(np.clip(item.prior, 0, 1), bits), bits)
        received.append(unpack(traffic.exchange(b"D", i, body), bits) / (2**bits - 1))
    return np.stack(received), dict(**short_report(results), wire=traffic.end())


def tree(local, bits, groups, traffic):
    totals = [contribution(p, bits, groups) for p, _, _ in local]
    for i in range(N-1, 0, -1):
        raw = traffic.exchange(b"U", i, serialize(totals[i], bits, False))
        totals[(i-1)//2] += deserialize(raw, bits, groups, False)
    tables = [mean_table(totals[0], bits)]
    for i in range(1, N):
        raw = traffic.exchange(b"D", i, serialize(tables[(i-1)//2], bits, True))
        tables.append(deserialize(raw, bits, groups, True))
    return tables


def star(local, traffic):
    total = np.zeros((8, D+1), dtype=np.int64)
    for i, (p, _, _) in enumerate(local):
        data = bytes([bucket(p, 8)]) + pack(quantized(p, 6), 6)
        raw = traffic.exchange(b"U", i, data)
        check(len(raw) == D * 6 // 8 + 1 and raw[0] < 8, "star input")
        total[raw[0], 0] += 1
        total[raw[0], 1:] += unpack(raw[1:], 6)
    response = serialize(mean_table(total, 6), 6, True)
    return [deserialize(traffic.exchange(b"D", i, response), 6, 8, True) for i in range(N)]


def audit(local, tables, bits):
    # Offline only. No access to this uncompressed reference in the protocol.
    groups = len(tables[0])
    p = np.stack([item[0] for item in local])
    index = np.array([bucket(row, groups) for row in p])
    raw = np.zeros((groups, D))
    np.add.at(raw, index, p)
    max_error = 0.
    upper = 0.
    for i, table in enumerate(tables):
        member = np.arange(groups) == index[i]
        original = table[:, 0]
        m = original - member
        sums = raw - member[:, None] * p[i]
        counts, estimated = peers(p[i], table, bits)
        check(np.array_equal(counts, m[m > 0]), "receiver membership")
        observed = np.abs(estimated - sums[m > 0] / counts[:, None]).max(axis=1)
        factor = np.where(original > 1, original, 0)[m > 0] / counts
        bound = (int(bits < 16) + factor) / (2 * (2**bits - 1))
        check((observed <= bound + 1e-12).all(), "mean radius")
        max_error = max(max_error, float(observed.max()))
        upper = max(upper, float(bound.max()))
    return dict(max_mean_error=max_error, rounding_bound=upper, counts=tables[0][:, 0].tolist())


def fixed(local, mode, traffic):
    if mode == "star":
        bits, tables = 6, star(local, traffic)
    else:
        bits, groups = TREE[mode]
        tables = tree(local, bits, groups, traffic)
    check(all(np.array_equal(t, tables[0]) for t in tables), "public bucket disagreement")
    results = [prediction(item, table, bits) for item, table in zip(local, tables, strict=True)]
    return priors(results), dict(**short_report(results), **audit(local, tables, bits), wire=traffic.end())


def previous(wide):
    p = np.stack([x[0] for x in wide])
    q = quantize(p, 16)
    replay = Replay(N, 16)
    table, index = split(q, 16, replay)
    results = grouped(wide, q, 16, table, index)
    cost = replay.report()
    wire = dict(up=cost["bytes"]//2, down=cost["bytes"]//2, cold=cost["bytes"],
                bytes=cost["bytes"], fresh=cost["frames"], frames=cost["frames"])
    return priors(results)[:, SLOTS], dict(**short_report(results), wire=wire)
