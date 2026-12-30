"""Synthetic capacity, ordering, batching and HIA checks on the original development panel."""
import argparse
import json
from pathlib import Path
import sys
import time
import numpy as np

import batch as model
HERE, ROOT = model.HERE, model.ROOT
sys.path.insert(0, str(ROOT))
from tier_check.audit import by_length, read_validation, drive, MODEL, digest, check


def blocks(seq):
    for i in range(0, len(seq), 97):
        yield seq[i:i+97]


def synthetic():
    g = np.random.default_rng(20261230)
    lengths = g.integers(1, 20, size=13765)
    rows = [g.integers(0, 17, size=(n, 7), dtype="i2") for n in lengths]
    for j in range(0, len(rows), 29):
        rows[j] = g.uniform(0., 16., (len(rows[j]), 7))[:, ::-1]
    for j in range(7, len(rows), 277):
        rows[j] = np.zeros((len(rows[j]), 7))
    start = time.perf_counter()
    u = model.score_batch(iter(rows))
    print("13,765 numeric synthetic inputs in %.3f s" % (time.perf_counter()-start), flush=True)
    check(u.shape==(13765, 7) and u.dtype==np.float64 and np.isfinite(u).all(), "output schema")
    check(not u[7::277].any(), "zero guarantee")
    permutation = g.permutation(len(rows))
    v = np.vstack([model.score_batch(rows[j] for j in block) for block in blocks(permutation)])
    check(u[permutation].tobytes()==v.tobytes(), "batch or order dependence")
    extreme = [g.random((512, 7))*16, np.zeros((1, 7)), g.random((511, 7))*16, np.full((2, 7), 16.)]
    a = model.score_batch(extreme+extreme)
    b = np.vstack([model.score_batch([arr]) for arr in extreme])
    check(a.tobytes()==b.tobytes()*2, "duplication or length dependence")
    check(model.score_batch([]).shape==(0, 7), "empty batch")
    def reused():
        buf = np.zeros((1, 7))
        for j in range(7):
            buf.fill(0.)
            buf[0, j] = 1
            yield buf
    c = model.score_batch(reused())
    check(c.tobytes()==model.score_batch([r[None] for r in np.eye(7)]).tobytes(), "input alias")
    invalid = [np.zeros((0, 7)), np.empty((513, 7)), np.zeros((3, 6)),
               np.ones((1, 7), bool), np.ones((1, 7), object),
               *[np.full((1, 7), x) for x in (-1, 17, np.nan, np.inf)]]
    for x in invalid:
        try:
            model.score_batch([x])
        except ValueError:
            continue
        raise ValueError("bad numeric input accepted")
    return dict(sentences=len(u), tokens=int(sum(map(len, rows))), exact_zero=int((u==0).all(1).sum()),
                permuted_and_reblocked=bool(np.array_equal(u[permutation], v)), invalid_rejected=len(invalid),
                duplicate_boundaries=[1, 2, 511, 512], output=digest(u.astype("<f8").tobytes()))


def development(folder):
    raw = [drive(text, MODEL) for text, _ in read_validation(folder)]
    q, counts, inv = model._pack(raw)
    out = {}
    for tier in model.P["presets"]:
        y = model._project(q, counts, tier)
        reference, calls = by_length(y, [np.arange(n) for n in counts])
        host = model._pool(y, counts)
        api = model.score_batch(raw, tier)
        check(reference.tobytes()==host.tobytes(), "host and HIA projected theta disagree")
        check(reference[inv].tobytes()==api.tobytes(), "development dispatch mismatch")
        out[tier] = {"calls": calls, "matched_coordinates": int(api.size),
                     "max_abs": float(np.max(abs(host-reference))),
                     "api_sha256": digest(api.astype("<f8").tobytes())}
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    report = dict(version=model.VERSION, source={f: digest((HERE/f).read_bytes()) for f in
                  ("batch.py", "check_batch.py")}, development=development(args.data), synthetic=synthetic())
    text = json.dumps(report, allow_nan=False, sort_keys=True, indent=2)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(text)
    else:
        check((HERE/"BATCH.json").read_text()==text, "API replay")
    print("Verified pure NumPy interface, input independence and development HIA identity.")
