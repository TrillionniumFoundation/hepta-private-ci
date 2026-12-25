"""Aggregate model and centroid messages. The only trainer inputs are active socketpairs."""
import json
import socket
import sys
from time import perf_counter_ns

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from threadpoolctl import threadpool_info

import hybrid as h
from ..hidden_federated import wire as w, server
from ..hidden_fit import projection as p
from . import protocol as a


def initial(pool, seed, counts, owners, rng):
    """Recover the original global domain order from rotated contiguous blocks."""
    order = [sorted(range(len(owners)), key=lambda i: (owners[i]-d) % 4) for d in range(a.K)]
    take = np.full((len(owners), a.K), -1, int)
    for d, slots in enumerate(order):
        population = int(counts[:, d].sum())
        if population < a.M:
            raise ValueError("too few domain examples")
        rank = int(rng.integers(population))
        for slot in slots:
            if rank < counts[slot, d]:
                take[slot, d] = rank
                break
            rank -= counts[slot, d]
    centers = np.empty((a.K, a.M, a.V))
    for k in range(a.M):
        if k:
            body = w.binary(centers[:, :k])
            reply = pool.call(w.HELLO, a.RANK, seed, body)
            score = np.stack([np.frombuffer(r, w.F8, count=a.K) for r in reply])
            rank = np.stack([np.frombuffer(r, a.I4, offset=8*a.K) for r in reply])
            take.fill(-1)
            for d, slots in enumerate(order):
                slot = min(slots, key=lambda i: score[i, d])
                if not np.isfinite(score[slot, d]) or not 0 <= rank[slot, d] < counts[slot, d]:
                    raise ValueError("invalid winner")
                take[slot, d] = rank[slot, d]
        if not np.all((take >= 0).sum(axis=0) == 1):
            raise ValueError("nonunique winner")
        reply = pool.call(w.HELLO, a.SELECT, seed, [a.i4(v) for v in take])
        for slots, packet in zip(take, reply, strict=True):
            chosen = np.flatnonzero(slots >= 0)
            centers[chosen, k] = np.frombuffer(packet, w.F8).reshape(len(chosen), a.V)
    return centers


def cluster(pool, seed, rule, counts, owners):
    raw = rule == "exact"
    if raw:
        rng = np.random.default_rng(seed)
        centers = initial(pool, seed, counts, owners, rng)
        book = a.signs(rng)
    else:
        centers = a.dirs(seed)
        book = a.public_signs(seed)
    active = np.ones(a.K, bool)
    receipts = dict(atomic_centers=a.K*a.M if raw else 0, singleton_sums=0, rounds=0,
                    min_upload=None, included_rows=[])
    for step in range(0 if rule == "static" else 8):
        if not active.any():
            break
        body = w.binary(centers) if raw or step else b""
        if raw:
            body = active.astype(np.uint8).tobytes()+body
        replies = pool.call(w.HELLO, a.LLOYD, seed, body)
        receipts["rounds"] += 1
        if raw:
            changed = [np.frombuffer(r, np.uint8, count=a.K) for r in replies]
            replies = [r[a.K:] for r in replies]
        sizes = np.stack([np.frombuffer(r, a.I4, count=a.K*a.M) for r in replies])
        totals = np.stack([np.frombuffer(r, w.F8, offset=a.K*a.M*4).reshape(a.K*a.M, a.V)
                           for r in replies])
        if ((sizes < 0).any() or not np.isfinite(totals).all() or np.any(totals[sizes == 0])
                or (not raw and np.any((sizes > 0) & (sizes < a.THRESHOLD)))):
            raise ValueError("suppression violation")
        receipts["singleton_sums"] += int((sizes == 1).sum())
        receipts["included_rows"].append(int(sizes.sum()))
        if np.any(sizes):
            small = int(sizes[sizes > 0].min())
            receipts["min_upload"] = min(small, receipts["min_upload"] or small)
        count = sizes.sum(axis=0).reshape(a.K, a.M)
        if raw and np.any(count[active] == 0):
            raise ArithmeticError("empty exact cluster requires centralized reassignment")
        present = count > 0
        updated = totals.sum(axis=0).reshape(centers.shape)
        centers[present] = p.unit(updated[present]/count[present, None])
        if raw:
            active &= np.any(changed, axis=0)
    packet = w.binary(centers) if rule == "restricted" else b""
    checks = pool.call(w.HELLO, a.FINAL, seed, packet)
    if not all(len(result) == 32 for result in checks):
        raise ValueError("bad assignment receipt")
    return book, receipts, [v.hex() for v in checks]


def project(pool, seed, method, book, n):
    mode = server.P_MODES.get(method, w.FULL)
    last = 48 if mode == w.FULL else 8
    data = pool.call(mode, 0, seed, book.tobytes())
    summaries = [np.frombuffer(packet, w.F8) for packet in data]
    if any(len(values) != server.TRI_X+w.ROWS for values in summaries):
        raise ValueError("wrong input dimensions")
    gram = server.unpack_upper(sum(v[:server.TRI_X] for v in summaries), w.D)
    factor = cho_factor(gram+np.eye(w.D), lower=True)
    cache = [v[server.TRI_X:].copy() for v in summaries]
    best = np.inf
    for step in range(last+1):
        b = cho_solve(factor, sum(cache).reshape(w.D, w.H))
        packets = pool.call(w.PROJECT, step, seed, w.binary(b))
        summaries = [server.consume(r, local, mode == w.SPARSE, step < last)[1]
                     for r, local in zip(packets, cache, strict=True)]
        expected = len(p.SCALES)*server.PAIR if step in p.ROUNDS else 0
        if any(len(v) != expected for v in summaries):
            raise ValueError("bad candidate packet")
        if expected:
            values = sum(summaries).reshape(len(p.SCALES), server.PAIR)
            for scale, z in zip(p.SCALES, values, strict=True):
                corr = z[server.TRI_Z:].reshape(w.H+1, w.K)
                normal = server.unpack_upper(z[:server.TRI_Z], w.H+1)+np.eye(w.H+1)
                head = np.linalg.solve(normal, corr)
                hidden = b*scale
                objective = float((n-np.sum(corr*head)+np.sum(hidden*hidden))/(2*n))
                if not np.isfinite(objective):
                    raise ArithmeticError("invalid fit")
                if objective < best:
                    model, best, choice = (hidden, head), objective, [step, scale]
    return model, dict(choice=choice, objective=best)


def train(pool, owners, seed, method):
    total_start = perf_counter_ns()
    pool.reset()
    rule = a.rule(method)
    replies = pool.call(w.HELLO, a.START, seed, bytes([a.METHODS.index(method)]))
    rows = [a.U.unpack_from(r)[0] for r in replies]
    n = sum(rows)
    if any(pool.call(w.HELLO, a.SET_TOTAL, seed, a.U.pack(n))):
        raise ValueError("bad population receipt")
    header = dict(bootstrap=pool.traffic.copy(), bootstrap_ms=p.elapsed(total_start))
    pool.reset()
    start = perf_counter_ns()
    if method not in a.BP:
        counts = np.stack([np.frombuffer(r, dtype=a.I4, offset=4) for r in replies]) if rule == "exact" else None
        book, header["centroids"], header["receipts"] = cluster(pool, seed, rule, counts, owners)
    header.update(cluster=pool.traffic.copy(), cluster_ms=p.elapsed(start))
    pool.reset()
    start = perf_counter_ns()
    if method in a.BP:
        model, _ = server.gradients(pool, n, rows, method, seed)
    else:
        model, choice = project(pool, seed, method, book, n)
        header.update(choice)
    header.update(model=pool.traffic.copy(), model_ms=p.elapsed(start), total_ms=p.elapsed(total_start))
    header["traffic"] = {k: sum(header[m][k] for m in ("bootstrap", "cluster", "model"))
                         for k in pool.traffic}
    return model, header


def main(pairs):
    if any(t["num_threads"] != 1 for t in threadpool_info()):
        raise RuntimeError("coordinator thread budget")
    pool = w.Pool(len(pairs))
    pool.endpoints = [socket.socket(fileno=fd) for _, fd in pairs]
    owners = [i for i, _ in pairs]
    for endpoint in pool.endpoints:
        endpoint.settimeout(120.)
    out = sys.stdout.buffer
    out.write(b"R")
    out.flush()
    try:
        for seed in h.SEEDS:
            order = np.random.default_rng(17200+seed).permutation(a.METHODS).tolist()
            for name in order:
                model, info = train(pool, owners, seed, name)
                raw = json.dumps(info, allow_nan=False, sort_keys=True).encode()
                out.write(a.U.pack(len(raw))+raw+w.binary(model[0])+w.binary(model[1]))
        out.flush()
    finally:
        pool.close()


if __name__ == "__main__":
    main([tuple(map(int, token.split(","))) for token in sys.argv[1:]])
