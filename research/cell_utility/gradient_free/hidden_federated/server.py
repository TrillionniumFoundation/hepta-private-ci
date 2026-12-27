"""Parameter-server implementations and byte models for a star topology."""
from itertools import permutations
from time import perf_counter_ns

import numpy as np
from scipy.linalg import cho_factor, cho_solve

import hybrid as h
from .. import g1
from ..hidden_fit import projection as p
from . import wire as w

TRI_X = w.D*(w.D+1)//2
TRI_Z = (w.H+1)*(w.H+2)//2
PAIR = TRI_Z+(w.H+1)*w.K
P_MODES = {"full": w.FULL, "short": w.SHORT, "sparse": w.SPARSE}


def unpack_upper(values, width):
    i, j = np.triu_indices(width)
    gram = np.empty((width, width))
    gram[i, j] = gram[j, i] = values
    return gram


def assignments(x, y, seed):
    signs, _ = p.codes(x, y, seed)
    labels = y.argmax(axis=1)
    blocks = signs[:, 10:40].reshape(-1, 10, 3)
    clusters = blocks[np.arange(len(x)), labels].argmax(axis=1).astype(np.uint8)
    book = signs[[np.flatnonzero(labels == j)[0] for j in range(10)], 40:].astype(np.int8)
    if not np.array_equal(book[labels], signs[:, 40:]):
        raise ValueError("ambiguous balanced split")
    return clusters, book


def assign_change(x, y, seed, keep):
    old, before = assignments(x, y, seed)
    refreshed, after = assignments(x[keep], y[keep], seed)
    current = old[keep]
    domain = y[keep].argmax(axis=1)
    changes = []
    for j in range(10):
        a, b = current[domain == j], refreshed[domain == j]
        changes.append(min(int((np.asarray(order)[a] != b).sum()) for order in permutations(range(3))))
    return dict(changed=sum(changes), affected=sum(v > 0 for v in changes),
                balanced_columns=int(np.any(before != after, axis=0).sum()), remaining=len(current))


def consume(output, cached, sparse, update):
    scalar = float(np.frombuffer(output, w.F8, count=1)[0])
    offset = 8
    if update:
        if sparse:
            indices = np.frombuffer(output, w.U2, count=w.TOP, offset=offset)
            offset += 2*w.TOP
            values = np.frombuffer(output, w.F8, count=w.TOP, offset=offset)
            offset += 8*w.TOP
            if indices.max() >= w.ROWS or len(np.unique(indices)) != w.TOP:
                raise ValueError("malformed sparse indices")
            cached[indices] = values
        else:
            cached[:] = np.frombuffer(output, w.F8, count=w.ROWS, offset=offset)
            offset += 8*w.ROWS
    return scalar, np.frombuffer(output, dtype=w.F8, offset=offset)


def project(pool, x, y, shards, method, seed):
    mode = P_MODES[method]
    length = 48 if mode == w.FULL else 8
    start = perf_counter_ns()
    clusters, book = assignments(x, y, seed)
    init = [book.tobytes()+clusters[ids].tobytes() for ids in shards]
    code_ms = p.elapsed(start)
    data = pool.call(mode, 0, seed, init)
    grams = [np.frombuffer(body, dtype=w.F8) for body in data]
    if any(len(values) != TRI_X+w.ROWS for values in grams):
        raise ValueError("wrong initial moments")
    gram = unpack_upper(sum(values[:TRI_X] for values in grams), w.D)
    factor = cho_factor(gram+np.eye(w.D), lower=True)
    cache = [values[TRI_X:].copy() for values in grams]
    hidden, surrogate, candidates = [], [], []
    model, best, selected = None, np.inf, None
    for step in range(length+1):
        b = cho_solve(factor, sum(cache).reshape(w.D, w.H))
        hidden.append(b)
        responses = pool.call(w.PROJECT, step, seed, w.binary(b))
        stats = [consume(result, local, mode == w.SPARSE, step < length)
                 for result, local in zip(responses, cache, strict=True)]
        surrogate.append(float((sum(v for v, _ in stats)+np.sum(b*b))/(2*len(x))))
        expected = PAIR*len(p.SCALES) if step in p.ROUNDS else 0
        if any(len(extra) != expected for _, extra in stats):
            raise ValueError("unexpected candidate payload")
        if not expected:
            continue
        summary = sum(extra for _, extra in stats).reshape(len(p.SCALES), PAIR)
        for scale, values in zip(p.SCALES, summary, strict=True):
            adjusted = b*scale
            z_gram = unpack_upper(values[:TRI_Z], w.H+1)
            rhs = values[TRI_Z:].reshape(w.H+1, w.K)
            head = np.linalg.solve(z_gram+np.eye(w.H+1), rhs)
            loss = float((len(x)-np.sum(rhs*head)+np.sum(adjusted*adjusted))/(2*len(x)))
            if not np.isfinite(loss):
                raise ArithmeticError("bad candidate")
            if loss < best:
                best, selected, model = loss, len(candidates), (adjusted, head)
            candidates.append((step, scale, loss, head))
    return model, dict(hidden=hidden, surrogate=surrogate, candidates=candidates, selected=selected,
                       code_ms=code_ms)


def gradients(pool, n, counts, method, seed):
    dummy_x, dummy_y = np.empty((0, w.D)), np.empty((0, w.K))
    _, b, head = g1.init(dummy_x, dummy_y, seed)
    local = method == "local_bp"
    opt = [(np.zeros_like(v), np.zeros_like(v)) for v in (b, head)]
    trace = []
    for step in range(15 if local else 120):
        updates = pool.call(w.LOCAL if local else w.SYNC, step, seed, w.binary(b)+w.binary(head))
        by_client = [w.attributes(packet) for packet in updates]
        if local:
            b, head = tuple(sum(pair[i]*(count/n) for pair, count in zip(by_client, counts, strict=True))
                            for i in (0, 1))
        else:
            grad = tuple((sum(pair[i] for pair in by_client)+v)/n for i, v in enumerate((b, head)))
            h.adam((b, head), grad, opt, step+1)
        trace.append((b.copy(), head.copy()))
    return (b, head), trace


def budget(method, rows, clients):
    frame = w.HEAD.size
    if method in ("sync_bp", "local_bp"):
        calls = 120 if method == "sync_bp" else 15
        nb = calls*clients*(frame+8*w.WEIGHTS)
        return dict(exchanges=calls, up=nb, down=nb)
    if method not in P_MODES:
        return dict(exchanges=0, up=0, down=0)
    last = 48 if method == "full" else 8
    discoveries = sum(i <= last for i in p.ROUNDS)*len(p.SCALES)
    core = w.TOP*10 if method == "sparse" else w.ROWS*8
    calls = last+2
    down = rows+clients*(80+(last+1)*w.ROWS*8+calls*frame)
    up = clients*((TRI_X+w.ROWS)*8+last*core+(last+1)*8+PAIR*8*discoveries+calls*frame)
    return dict(exchanges=calls, up=up, down=down)
