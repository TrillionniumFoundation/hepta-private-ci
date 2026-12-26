"""Build both HIA routes, replay complete splits and compare independent integer and FP64 rows."""

from pathlib import Path
import tempfile
import sys
import json
import hashlib
import numpy as np
import torch
from native_check import build
from packed_check import invoke
from phase_words import features, lookup
from relation_data import Corpus, sha
from relation_hia_src import make, book, BASE, WIDTH, LABELS, Q, LIMIT, CAP
from relation_tokens import prepare
from relation_fit import unique, ridge
from vocab_model import timer

I = "<i8"


def packet(ids):
    table = np.asarray(book()[0], dtype=I)
    shifts = np.arange(WIDTH - 1, -1, -1, dtype=I)
    bit = (ids[:, None] >> shifts) & 1
    pos = bit.copy()
    pos[1:] += 2 * bit[:-1]
    return table[pos]


def validate(model):
    if (
        model.dtype != np.dtype(I)
        or not model.flags.c_contiguous
        or model.ndim != 2
        or model.shape[1] != LABELS + 1
        or not 0 < len(model) <= CAP
    ):
        raise ValueError("size")
    key = model[:, 0]
    if not (
        key[0] >= 2
        and key[-1] < BASE**2
        and (key[1:] > key[:-1]).all()
        and (key % BASE >= 2).all()
        and (key // BASE != 1).all()
    ):
        raise ValueError("index")
    if model[:, 1:].min() < -LIMIT or model[:, 1:].max() > LIMIT:
        raise ValueError("weight")


def problem(c, mode, codes):
    seq, labels, seen = c.sample(mode)
    packet_ids, ix, _ = prepare(c, mode)
    assert packet_ids["vocabulary"] <= BASE and len(c.classes) == LABELS
    ids = [
        np.asarray(row, dtype=I)
        for row in packet_ids["train"] + [packet_ids["queries"][i] for i in ix]
    ]
    train_count = len(seq)
    f, z, meta = features(seq, c.test, codes, "directed")
    idx, y = unique(seq, labels, LABELS)
    w = ridge(f[idx], y)
    scores = np.vstack((f @ w, z @ w))
    vocab = {s: i + 2 for i, s in enumerate(sorted({w for t in seq for w in t}))}
    union = {(s,) for s in vocab} | {p for row in seq for p in zip(row, row[1:])}
    terms = sorted(union)
    keys = [(vocab[t[0]] * BASE if len(t) == 2 else 0) + vocab[t[-1]] for t in terms]
    assert len(keys) == meta["columns"] == len(set(keys))
    idf = 1 + np.log((1 + len(seq)) / (1 + f.getnnz(axis=0)))
    full = w * idf[:, None]
    q = np.rint(Q * full)
    assert np.abs(q).max() <= LIMIT
    model = np.column_stack((keys, q.astype(I)))[np.argsort(keys)].copy(order="C")
    validate(model)
    return ids, train_count, seen, model, scores, keys, full, packet_ids["vocabulary"]


def reference(ids, model, keys, full):
    by_key = dict(zip(keys, full, strict=True))
    quant = {row[0]: row[1:] for row in model}
    raw = np.zeros((len(ids), LABELS))
    integer = np.zeros_like(raw, dtype=I)
    for j, row in enumerate(ids):
        for key in list(row) + list(row[:-1] * BASE + row[1:]):
            if key in by_key:
                raw[j] += by_key[key]
                integer[j] += quant[key]
    return raw, integer


def predict(score):
    col = score.argmax(1)
    col[np.ptp(score, axis=1) == 0] = -1
    return col


def compare(c, mode, programs, codes):
    clock = {}
    with timer(clock, "train_prepare"):
        ids, n, seen, model, normal, keys, full, vocab = problem(c, mode, codes)
    with timer(clock, "encode"):
        prices = [packet(row) for row in ids]
    with timer(clock, "reference"):
        raw, ref = reference(ids, model, keys, full)
    lengths = np.array(list(map(len, ids)))
    delta = np.max(np.abs(raw - ref / Q), axis=1)
    tol = (2 * lengths - 1) / (2 * Q)
    assert np.all(delta <= tol + 1e-12)
    out = {}
    for tag, xs in [("ids", ids), ("prices", prices)]:
        f = programs[tag]
        values = [np.full(LABELS + len(x), -777, dtype=I) for x in xs]
        with timer(clock, tag):
            for x, y in zip(xs, values, strict=True):
                rc = invoke(f, x, model, y)
                if rc:
                    raise ArithmeticError((tag, rc))
        assert all(
            np.array_equal(y[LABELS:], x) for x, y in zip(ids, values, strict=True)
        )
        out[tag] = np.stack([v[:LABELS] for v in values])
        np.testing.assert_array_equal(ref, out[tag])
    chosen = predict(out["prices"])
    orig = predict(normal)
    before = predict(raw)
    order = np.sort(raw, axis=1)
    gap = order[:, -1] - order[:, -2]
    certified = gap > 2 * tol + 2e-12
    assert np.array_equal(before[certified], chosen[certified])
    expected = json.loads(Path("relation_fit.json").read_text())["modes"][mode]["arms"][
        "directed_ridge"
    ]
    assert c.measure(c.route(orig[n:]), seen) == expected
    actual = c.measure(c.route(chosen[n:]), seen)
    collision = int(np.count_nonzero(c.route(chosen[n:]) != c.route(orig[n:])))
    stats = {}
    for name, sl in (
        ("train", slice(0, n)),
        ("dev", slice(n, n + 1024)),
        ("test", slice(n + 1024, None)),
    ):
        l = lengths[sl]
        stats[name] = dict(
            rows=len(l),
            tokens=int(l.sum()),
            price_bytes=int(160 * l.sum()),
            id_bytes=int(8 * l.sum()),
            zero=int((orig[sl] == -1).sum()),
            fp_ties=int(
                ((normal[sl] == normal[sl].max(-1, keepdims=True)).sum(-1) > 1).sum()
            ),
            fixed_ties=int(
                ((ref[sl] == ref[sl].max(-1, keepdims=True)).sum(-1) > 1).sum()
            ),
            certified=int(certified[sl].sum()),
            normalize_change=int((before[sl] != orig[sl]).sum()),
            fixed_change=int((chosen[sl] != orig[sl]).sum()),
            max_err=float(delta[sl].max()),
        )
    checks = controls(programs, model)
    return dict(
        vocabulary=vocab,
        columns=len(model),
        model_bytes=model.nbytes,
        model_sha256=hashlib.sha256(model.tobytes()).hexdigest(),
        scores_sha256=hashlib.sha256(ref.tobytes()).hexdigest(),
        statistics=stats,
        clocks=clock,
        route_changes=collision,
        tests=checks,
        actual=actual,
    )


def controls(programs, model):
    words, r = book()
    x = np.asarray([2, 3, 1, 1023], dtype=I)
    y = np.empty(LABELS + len(x), dtype=I)
    ref = np.empty_like(y)
    quotes = packet(x)
    fp, fi = programs["prices"], programs["ids"]
    assert invoke(fi, x, model, ref) == 0
    rejected = 0
    accepted = 0
    for a in [-r, r]:
        for b in [-r, r]:
            v = quotes + np.asarray([a, b], dtype=I)
            assert invoke(fp, v, model, y) == 0 and np.array_equal(y, ref)
            accepted += 1
    for f, u in [(fp, quotes), (fi, x)]:
        for sizes in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]:
            assert invoke(f, u, model, y, sizes) == 255
            rejected += 1
        bad = model.copy()
        bad[0, 1] = LIMIT + 1
        assert bad[0, 0] == 2 and invoke(f, u, bad, y) == 255
        rejected += 1
        x26 = np.ones(26, dtype=I)
        assert (
            invoke(
                f,
                packet(x26) if f is fp else x26,
                model,
                np.empty(LABELS + 26, dtype=I),
            )
            == 255
        )
        rejected += 1
    for v in (0, -1, BASE):
        tmp = x.copy()
        tmp[0] = v
        assert invoke(fi, tmp, model, y) == 255
        rejected += 1
    for i in range(4):
        p = quotes.copy()
        if i == 0:
            p[0, 0] = 0
        elif i == 1:
            p[1, 0] = words[2]
        elif i == 2:
            p[0] = words[0]
        else:
            p[0, 0] = words[2]
        assert invoke(fp, p, model, y) == 255
        rejected += 1
    rejects = 0
    for v in [model[::-1].copy(), model[:, :2], bad, np.repeat(model[:1], 2, axis=0)]:
        try:
            validate(v)
        except ValueError:
            rejects += 1
        else:
            raise AssertionError("model")
    return dict(corners=accepted, native_rejections=rejected, layout_rejections=rejects)


def run(assembler, small, path):
    torch.set_num_threads(1)
    progs = {}
    binaries = {}
    clock = {}
    with tempfile.TemporaryDirectory() as tmp:
        for kind, priced, name in [
            ("prices", True, "routeprice"),
            ("ids", False, "routeids"),
        ]:
            folder = Path(tmp) / name
            folder.mkdir()
            with timer(clock, "build_" + kind):
                progs[kind], binaries[kind] = build(
                    assembler,
                    folder,
                    name + ".hepta",
                    lambda priced=priced: make(priced),
                    name,
                )
        with timer(clock, "data"):
            c = Corpus(small, path)
            codes, _ = lookup()
        modes = {}
        for mode in ("full", "half"):
            modes[mode] = compare(c, mode, progs, codes)
            print(
                mode,
                modes[mode]["statistics"],
                modes[mode]["route_changes"],
                file=sys.stderr,
            )
    files = [
        "relation_hia_src.py",
        "relation_hia_check.py",
        "relation_data.py",
        "relation_tokens.py",
        "relation_fit.py",
        "phase_words.py",
        "native_check.py",
        "native_src.py",
        "learned_src.py",
        "packed_check.py",
        "pair_clock.json",
        "routeprice.hepta",
        "routeids.hepta",
        "relation_fit.json",
    ]
    return dict(
        sources={f: sha(f) for f in files},
        weight_scale=Q,
        binaries=binaries,
        clocks=clock,
        modes=modes,
    )


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=1, allow_nan=False))
