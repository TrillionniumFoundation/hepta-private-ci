"""Prefix-only drivers, actual sparse_tick output, and independent amplitude checks."""
from pathlib import Path
import json
from time import perf_counter_ns

import numpy as np

from moments import native
from prefix import DOMAINS, Q, read, root, split, task_root
from transfer_domain.freeze import TEACHERS
from transfer_domain.score import read_target
from ..adaptive import compare as earlier

HERE = Path(__file__).parent
STATES = ("learned_home", "learned_home_mask", "trace", "home", "learned", "ring_home", "ema", "lag")
MAIN = STATES[0]


def check(ok):
    if not ok:
        raise ArithmeticError("unexpected input, stream, or score")


def ms(start):
    return (perf_counter_ns()-start)/1e6


def source(archive):
    seq, labels, tasks, spans = [], [], [], []
    for domain in DOMAINS:
        for teacher in TEACHERS:
            ids, eps = read(archive, domain, teacher)
            allowed = set(split(ids)[0])
            keep = [e for e in eps if task_root(domain, e["task_id"]) in allowed and e["reward_info"]["reward"] == 1]
            items, y, keys = earlier.rows(keep, domain, teacher)
            seq.extend(items)
            labels.extend(y)
            tasks.extend(keys)
            spans.append(len(y))
    check(len(labels) == 7725 and len(labels) == sum(spans))
    return seq, np.array(labels), np.array(tasks), spans


def target(folder, teacher):
    episodes, _ = read_target(folder, teacher)
    seq, y, keys = earlier.rows(episodes, "telecom", teacher)
    check(len(y) == dict(gpt=7785, o4=8070)[teacher])
    return seq, np.array(y), np.array(keys)


def simple(seq):
    current = np.array([row for episode in seq for row in episode["features"]], dtype=np.int32)
    length = [len(e["features"]) for e in seq]
    starts = np.cumsum(length)-length
    lag = np.roll(current, 1, axis=0)
    lag[starts] = 0
    ema = np.zeros_like(current)
    for start, n in zip(starts, length, strict=True):
        row = np.zeros(64)
        for j in range(start, start+n):
            row = np.rint(.5*row)+(Q//2)*current[j]
            ema[j] = row
    return dict(raw=current*Q, lag=lag*Q, ema=ema, priority=earlier.new_first(seq).astype(np.int32)*Q)


def portions(seq, limit=1024):
    pack, count = [], 0
    for episode in seq:
        n = len(episode["features"])
        if count+n > limit:
            yield pack
            count, pack = 0, []
        check(0 < n <= limit)
        pack.append(episode)
        count += n
    if pack:
        yield pack


def decode(binary, seq, edges):
    out = {k: [] for k in earlier.VARIANTS}
    audit = {k: dict(projections=0, terminal=0) for k in out}
    elapsed = 0.
    for portion in portions(seq):
        start = perf_counter_ns()
        result = native(binary, dict(encoder=root("visible-64-v1"), episodes=portion, sources=edges))
        elapsed += ms(start)
        for name, chunks in out.items():
            record = result[name]
            audit[name].setdefault("config", record["config"])
            check(audit[name]["config"] == record["config"] and len(record["terminal"]) == len(portion))
            audit[name]["terminal"] += len(record["terminal"])
            values = np.asarray(record["activations"])
            projections = np.asarray(record["projections"])
            reference, counts = earlier.recurrence(portion, edges, name)
            check(np.array_equal(values, reference) and np.array_equal(projections, counts))
            check(values.min() >= 0 and values.max() <= Q and np.max(np.count_nonzero(values, axis=1)) <= 12)
            audit[name]["projections"] += int(projections.sum())
            chunks.append(values.astype(np.int32))
        del result
    return {k: np.concatenate(v) for k, v in out.items()}, audit, elapsed


def signals(binary, seq, edges, tag):
    prior = json.loads((HERE/"../adaptive/results.json").read_bytes())
    frozen = prior["training"] if tag == "train" else prior["panels"][tag]["audit"]
    start = perf_counter_ns()
    values = simple(seq)
    simple_ms = ms(start)
    rust, receipts, rust_ms = decode(binary, seq, edges)
    values.update(rust)
    positions = np.argsort(-values["ema"], axis=1, kind="stable")[:, :12]
    exact = np.zeros_like(values["ema"])
    np.put_along_axis(exact, positions, np.take_along_axis(values["ema"], positions, axis=1), axis=1)
    check(np.array_equal(exact, values["trace"]))
    shortened, keep, offset = [], [], 0
    for packet in seq:
        n = len(packet["features"])
        m = (n+1)//2
        shortened.append(dict(packet, features=packet["features"][:m]))
        keep.extend(range(offset, offset+m))
        offset += n
    clipped, _, clipped_ms = decode(binary, shortened, edges)
    for k, x in rust.items():
        check(np.array_equal(x[keep], clipped[k]))
        check(receipts[k]["config"] == frozen["receipt"][k]["config"])
        check(receipts[k]["projections"] == frozen["receipt"][k]["projection_count"])
        check(int(np.count_nonzero(x)) == frozen["profile"][k]["active"])
        values[k+"_mask"] = (x > 0).astype(np.int32)*Q
        receipts[k].update(nonzero=int(np.count_nonzero(x)), fractional=int(((x > 0) & (x < Q)).sum()),
                           distinct_positive=int(len(np.unique(x[x > 0]))))
    return values, dict(episodes=len(seq), rows=offset, truncated=len(keep), receipts=receipts,
                        native_ms=rust_ms, truncated_ms=clipped_ms, simple_ms=simple_ms,
                        exact_simple_trace=True, future_invariant=True)


def replay(binary, h, w):
    """Score [zero, signed readout] on the Q24 host representation with native CellHeadV1."""
    check(h.shape[1] == 64 and w.shape == (65,) and np.max(np.abs(w)) <= 8.)
    x = np.rint(Q*h).astype(np.int64)
    weights = np.rint(Q*w).astype(np.int64)
    out = []
    for j in range(0, len(x), 1024):
        block = x[j:j+1024]
        packet = dict(encoder=root("sparse-amplitude-v1"), features=block.tolist(),
                      rows=[np.zeros_like(weights).tolist(), weights.tolist()])
        actual = np.asarray(native(binary, packet)["logits"])
        numer = block @ weights[:-1]+Q*weights[-1]
        expected = np.sign(numer)*(np.abs(numer)//Q)
        check(np.all(actual[:, 0] == 0) and np.array_equal(actual[:, 1], expected))
        out.extend(expected)
    logits = np.asarray(out)
    exact = h @ w[:-1]+w[-1]
    return dict(n=len(x), changed=int((np.sign(logits) != np.sign(exact)).sum()),
                gap=float(np.max(np.abs(logits/Q-exact))), ties=int(np.sum(logits == 0)))
