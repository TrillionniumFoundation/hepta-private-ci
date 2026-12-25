"""Train sparse language edits in HIA. Decode only the returned words, independently verify."""

import json, sys, time, tempfile
from pathlib import Path
import mpmath as mp
import numpy as np
from native_edit_src import (
    N,
    DEN,
    P,
    BIG,
    TRI,
    BIAS,
    W1,
    W2,
    END,
    OFFSET,
    M,
    FRAC,
    write_program,
)
from native_check import build, digest
from native_src import Q
from packed_check import invoke
from sparse_write import Table
from book_transfer import books, adapt, neural, sparse, evaluate, as_panel
from boundary_lm import AgeModel
from byte_net import raw
import torch


def constants():
    freq = np.arange(N + 1, dtype=float)
    bias = np.rint(np.log((2 * freq + 1) / DEN) * Q).astype("<i8")
    with mp.workdps(70):
        cutoff = [mp.expm1((mp.mpf(j) + 0.5) / 16) * FRAC for j in range(128)]
        levels = np.array([int(mp.floor(t)) for t in cutoff], dtype="<i8")
        if min(abs(t - mp.nint(t)) for t in cutoff) < mp.mpf("1e-30"):
            raise ArithmeticError("unresolved constant")
    c = np.r_[bias, levels]
    assert len(c) == M and (np.diff(levels) > 0).all()
    return c


def assemble_reference(y):
    # Only native occupancy and native weights are used for this reconstruction.
    one = np.flatnonzero(y[BIG:TRI] > 0)
    tri = np.flatnonzero(y[TRI:BIAS] > 0)
    raw = (y[TRI + tri] >> 16) - 1
    keys = np.r_[(1 << 28) + (one >> 7), (2 << 28) + (raw >> 7)]
    labels = np.r_[one & 127, raw & 127]
    weights = np.r_[y[W1 + one], y[W2 + tri]]
    perm = np.lexsort((labels, keys))
    contexts, offsets = np.unique(keys[perm], return_index=True)
    if not np.all((weights >= 0) & (weights <= 128)):
        raise ArithmeticError("layout")
    return Table(
        y[BIAS:W1].astype(float) / Q,
        contexts.astype("u4"),
        np.r_[offsets, len(perm)],
        labels[perm].astype("u1"),
        weights[perm].astype(float) / 16,
    )


def verify(x, y, m):
    x = x.astype(np.int64)
    unigram = np.bincount(x[1:], minlength=128)
    first = np.bincount(x[:-1], minlength=128)
    pairs = x[:-1] * 128 + x[1:]
    count = np.bincount(pairs, minlength=N)
    triples, amount = np.unique(pairs[:-1] * 128 + x[2:], return_counts=True)
    keys = y[TRI:BIAS]
    valid = keys > 0
    vals = np.sort(keys[valid])
    for a, b in [
        (unigram, y[:P]),
        (first, y[P:BIG]),
        (count, y[BIG:TRI]),
        (triples, (vals >> 16) - 1),
        (amount, vals & 65535),
        (m[unigram], y[BIAS:W1]),
    ]:
        np.testing.assert_array_equal(a, b)
    assert (y[W1:W2][count == 0] == 0).all() and (y[W2:][~valid] == 0).all()
    # Independent rational reference uses Python arbitrary-precision integers.
    lower = 1 << 60
    for second in [False, True]:
        if second:
            i = np.flatnonzero(valid)
            edge = (keys[i] >> 16) - 1
            mass = keys[i] & 65535
            written = y[W2 + i]
        else:
            i = np.flatnonzero(count)
            edge = i
            mass = count[i]
            written = y[W1 + i]
        for code, n, w in zip(
            edge.tolist(), mass.tolist(), written.tolist(), strict=True
        ):
            j = code % 128
            denominator = 8 * (2 * int(unigram[j]) + 1)
            numerator = DEN * n
            if second:
                numerator *= int(first[(code // 128) % 128]) + 8
                denominator = 8 * (DEN * int(count[code % N]) + denominator)
            f = numerator * FRAC // denominator
            a = m[OFFSET + w - 1] if w > 0 else -1
            b = m[OFFSET + w] if w < 128 else 1 << 61
            if not a < f < b:
                if not (w == 0 and f == 0 and b > 0):
                    raise ArithmeticError("quantized interval")
            lower = min(lower, int(b) - f, f - int(a) if w else lower)
    return dict(
        unigrams=int(unigram.sum()),
        pairs=int(count.sum()),
        triples=int(amount.sum()),
        occupied=len(triples),
        closest_bucket_gap=lower,
    )


def convert(x):
    features, target = x
    return np.r_[features.numpy().ravel(), int(target[-1, -1])].astype("u1")


def perform(f, m, support, name):
    x = convert(support)
    assert x.size == N + 1
    result = np.full(END, 9, dtype="<i8")
    times = []
    last = None
    for j in range(4):
        t = time.perf_counter_ns()
        status = invoke(f, x, m, result)
        times.append(time.perf_counter_ns() - t)
        if status != 0:
            raise ValueError((name, status))
        if last is not None:
            np.testing.assert_array_equal(last, result)
        last = result.copy()
    details = verify(x, result, m)
    t = time.perf_counter_ns()
    net = assemble_reference(result)
    assembly = time.perf_counter_ns() - t
    ref, stats = adapt(support)
    for field in ["labels", "codes", "ptr", "values"]:
        np.testing.assert_array_equal(getattr(ref, field), getattr(net, field))
    true = np.bincount(x[1:], minlength=128)
    err = float(abs(net.bias - np.log((true + 0.5) / (N + 64))).max())
    if err > 0.50000001 / Q:
        raise ArithmeticError("bias")
    details.update(
        tag=name,
        words=END,
        workspace=digest(result.tobytes()),
        trial_ns=times,
        repack_ns=assembly,
        items=len(net.labels),
        max_bias=err,
        bias_vs_fp32=float(abs(net.bias - ref.bias).max()),
        table=stats["sha256"],
        native=digest(net.pack()),
    )
    return details, net, ref


def run(source, archive, src):
    torch.set_num_threads(1)
    t = time.perf_counter()
    c = constants()
    out = dict(
        constants=digest(c.tobytes()),
        bytes=c.nbytes,
        precompute=time.perf_counter() - t,
        workspace_bytes=END * 8,
        examples=[],
        records=[],
    )
    with tempfile.TemporaryDirectory() as tmp:
        f, meta = build(src, Path(tmp), "adapt.hepta", write_program, "adapt")
        out["object"] = meta
        z = np.zeros(N + 1, dtype="u1")
        buf = np.zeros(END, dtype="<i8")
        for k in [(0, 1, 0), (1, 0, 0), (0, 0, 1)]:
            assert invoke(f, z, c, buf, k) == 255
        for at in [0, N // 2, N]:
            bad = z.copy()
            bad[at] = 128
            assert invoke(f, bad, c, buf) == 255
        out["rejections"] = 6
        g = np.random.default_rng(4182)
        samples = {
            "same": z,
            "bookends": np.r_[20, z[1:-1], 43],
            "alternate": np.arange(N + 1) % 2,
            "random": g.integers(0, 128, size=N + 1),
            "last": np.r_[z[:-1], 64],
        }
        for tag, v in samples.items():
            d, _, _ = perform(f, c, as_panel(v.astype("u1").tobytes()), tag)
            out["examples"].append(d)
        net = AgeModel.read()
        for info, support, test in books(archive, raw(source)[:262145]):
            d, model, ref = perform(f, c, support, info["book"])
            a, ap = sparse(model, test)
            b, bp = sparse(ref, test)
            old = neural(net, test)[0]
            newmix = np.logaddexp(a, old) - np.log(2)
            refmix = np.logaddexp(b, old) - np.log(2)
            d.update(
                max_log=float(abs(a - b).max()),
                max_mix=float(abs(newmix - refmix).max()),
                bpb=ap["bpb"],
                reference=bp["bpb"],
                mixed=evaluate(newmix, test)["bpb"],
                mixed_ref=evaluate(refmix, test)["bpb"],
                changed=int((a.argmax(1) != b.argmax(1)).sum()),
                changed_mix=int((newmix.argmax(1) != refmix.argmax(1)).sum()),
            )
            out["records"].append(d)
            print(info["book"], d["items"], d["max_log"], d["changed"], flush=True)
    return out


if __name__ == "__main__":
    stats = run(*sys.argv[1:])
    Path("native_edit.json").write_text(
        json.dumps(stats, indent=1, allow_nan=False) + "\n"
    )
