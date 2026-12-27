"""Trusted local peers only. Cleartext moments can reveal features and targets."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from math import comb
import multiprocessing as mp
from pathlib import Path
import struct
from time import perf_counter_ns

import numpy as np

from moments import contract, matrix, quantize, solve
from prefix import ACTIONS, DOMAINS, root, rows

HEADER = struct.Struct(">32sHHHH")
UPPER = np.triu_indices(65)


def blocks(steps, actions):
    parts = []
    for route in range(2):
        subset = [s for s in steps if s.x[0] == route]
        if not subset:
            parts.append(np.zeros(2145 + 65 * actions, dtype=np.int64))
        else:
            x, y = matrix(subset, actions)
            parts.append(np.r_[(x.T @ x)[UPPER], (x.T @ y).ravel()])
    return np.concatenate(parts)


def heads(data, actions):
    if data.shape != (2 * (2145 + 65 * actions),) or data.min() < 0 or data.max() > 32767:
        raise ValueError("invalid aggregate")
    result = []
    for chunk in np.split(data, 2):
        gram = np.zeros((65, 65), dtype=np.int64)
        gram[UPPER] = chunk[:2145]
        gram.T[UPPER] = chunk[:2145]
        rhs = chunk[2145:].reshape(65, actions)
        if not (np.array_equal(gram[:, -1], rhs.sum(axis=1)) and
                np.array_equal(gram[:, -1], gram.diagonal())):
            raise ValueError("binary/one-hot invariant")
        result.append(quantize(solve(gram, rhs)))
    return result


def decode(wire, tag, previous, phase, step, index, width):
    if (len(wire) != HEADER.size + 2 * width or
            HEADER.unpack_from(wire) != (tag, previous, phase, step, index)):
        raise ValueError("out-of-round chunk")
    return np.frombuffer(wire, offset=HEADER.size, dtype="<u2").astype(np.int64)


def peer(rank, size, parts, tag, action_count, incoming, outgoing, receipt):
    # Reduce-scatter followed by all-gather. Each rank sends only to rank+1.
    chunks = list(np.array_split(blocks(parts, action_count), size))
    sent = 0
    with ThreadPoolExecutor(max_workers=1) as writer:
        for phase in (0, 1):
            for step in range(size - 1):
                send = (rank + phase - step) % size
                take = (send - 1) % size
                wire = HEADER.pack(tag, rank, phase, step, send) + chunks[send].astype("<u2").tobytes()
                ticket = writer.submit(outgoing.send_bytes, wire)
                if not incoming.poll(30):
                    raise TimeoutError("missing neighbor")
                data = decode(incoming.recv_bytes(65536), tag, (rank-1) % size, phase, step, take,
                              len(chunks[take]))
                ticket.result(timeout=30)
                updated = data if phase else chunks[take] + data
                if updated.max() > 32767:
                    raise ValueError("count overflow")
                chunks[take] = updated
                sent += len(wire)
    aggregate = np.concatenate(chunks)
    receipt.send((rank, hashlib.sha256(aggregate.astype("<u2").tobytes()).hexdigest(),
                  root(heads(aggregate, action_count)), sent))
    incoming.close()
    outgoing.close()
    receipt.close()


def run_ring(domain, shards):
    """Trusted launcher owns the partition. No password, session or remote service is used."""
    n = len(shards)
    if n not in (2, 4, 8):
        raise ValueError("unsupported roster")
    flat = [s for part in shards for s in part]
    if not 0 < len(flat) <= 32767 or len({s.sample for s in flat}) != len(flat):
        raise ValueError("duplicate or invalid inventory")
    a = len(ACTIONS[domain])
    for s in flat:
        if (not s.success or s.teacher not in ("gpt", "claude") or not 0 <= s.y < a
                or len(s.x) != 64 or not set(s.x) <= {0, 1}):
            raise ValueError("outside training profile")
    tag = bytes.fromhex(root([contract(domain), [[s.sample for s in v] for v in shards]]))
    ctx = mp.get_context("spawn")
    links = [ctx.Pipe(duplex=False) for _ in shards]
    reports = [ctx.Pipe(duplex=False) for _ in shards]
    procs = []
    start = perf_counter_ns()
    try:
        for i, part in enumerate(shards):
            p = ctx.Process(target=peer, args=(i, n, part, tag, a, links[i][0],
                                              links[(i+1) % n][1], reports[i][1]))
            p.start()
            procs.append(p)
        for r, w in links:
            r.close()
            w.close()
        received = []
        for reader, writer in reports:
            writer.close()
            if not reader.poll(60):
                raise TimeoutError("missing receipt")
            received.append(reader.recv())
            reader.close()
        for p in procs:
            p.join(15)
            if p.exitcode != 0:
                raise RuntimeError("peer did not exit cleanly")
    finally:
        for p in procs:
            if p.is_alive():
                p.terminate()
                p.join(5)
        for r, w in reports + links:
            r.close()
            w.close()
    wall = perf_counter_ns() - start
    expected = blocks(flat, a)
    digest = hashlib.sha256(expected.astype("<u2").tobytes()).hexdigest()
    frozen = root(heads(expected, a))
    payload = 2 * len(expected)
    sent = sum(row[3] for row in received)
    if (sent != 2 * (n-1) * (payload + n * HEADER.size)
            or any(r[:3] != (i, digest, frozen) for i, r in enumerate(received))):
        raise ValueError("incomplete or inconsistent reduction")
    return dict(peers=n, rows=list(map(len, shards)), model=frozen, moments=digest,
                bytes_on_ring=sent, wall_ns_including_spawn=wall, tensor_bytes=payload)


def allocation(d, shards, test):
    """Exact coalition values on an exposed replay set. Never an economic score."""
    n, a = len(shards), len(ACTIONS[d])
    parts = [blocks(v, a) for v in shards]
    x, y = matrix(test, a)
    groups = np.unique([s.source for s in test], return_inverse=True)[1]
    counts = np.bincount(groups)
    weight = 1 / (len(counts) * counts[groups])
    values, ties = [], []
    for mask in range(1 << n):
        pred = np.zeros(len(test), dtype=int)  # reply baseline for empty coalition only
        if mask:
            joint = sum(v for i, v in enumerate(parts) if mask >> i & 1)
            for b, w in enumerate(heads(joint, a)):
                idx = x[:, 0] == b
                logits = x[idx] @ np.asarray(w).T
                unique = (logits == logits.max(1, keepdims=True)).sum(1) == 1
                pred[idx] = np.where(unique, logits.argmax(1), -1)
        ties.append(int((pred < 0).sum()))
        values.append(float(weight @ (pred == y.argmax(1))))
    phi = [sum((values[mask | 1 << i] - values[mask]) / (n * comb(n-1, mask.bit_count()))
               for mask in range(1 << n) if not (mask >> i & 1)) for i in range(n)]
    if abs(sum(phi) - (values[-1] - values[0])) > 1e-12:
        raise ValueError("allocation identity")
    return dict(nonempty_tie_rows=sum(ties), coalitions_with_ties=sum(t > 0 for t in ties),
                coalitions=len(values), empty=values[0], full=values[-1], shapley=phi,
                leave_out=[values[-1] - values[-1-(1 << i)] for i in range(n)])


def study(d, archive):
    from transfer import training
    _, gpt, claude = training(archive, d)
    _, test = rows(archive, d, "o4", False)
    results = []
    for n in (2, 4, 8):
        shards = [[s for s in part if int(s.source[:8], 16) % (n//2) == i]
                  for part in (gpt, claude) for i in range(n//2)]
        results.append(run_ring(d, shards))
    if len({r["model"] for r in results}) != 1:
        raise ValueError("partition dependence")
    return dict(reductions=results, allocation=allocation(d, shards, test))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    w = json.loads((args.cache / "weights.json").read_bytes())
    if root(w) != json.loads(Path(__file__).with_name("freeze.json").read_bytes())["weights"]:
        raise ValueError("frozen artifact mismatch")
    report = {d: study(d, args.archive) for d in DOMAINS}
    for d, v in report.items():
        if root([w[d]["after_user"], w[d]["after_tool"]]) != v["reductions"][0]["model"]:
            raise ValueError("native training disagreement")
    print(json.dumps(report, indent=2, sort_keys=True))
