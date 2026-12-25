"""Load the HIA update kernel, build an independent C++ reference, and retain causal scores."""

import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
from time import process_time_ns
import numpy as np
import restart_online as lm

HERE = Path(__file__).resolve().parent
OBJECT = "6aa37967aea74a13b57d7a5858f13e87ea94c11ab95943367a8343b273ff13e8"
SCALE = 1 << 44
CAP = 262144
STEP = 8


def interface(obj):
    if sha256(Path(obj).read_bytes()).hexdigest() != OBJECT:
        raise ValueError("Unexpected HIA object")
    with tempfile.TemporaryDirectory() as root:
        dest = Path(root) / "history.so"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-shared",
                "-fPIC",
                str(obj),
                str(HERE / "online_cdf.cpp"),
                "-o",
                str(dest),
            ],
            check=True,
        )
        lib = ct.CDLL(str(dest))

    def arg(typ, nd, write=False):
        return np.ctypeslib.ndpointer(
            dtype=typ, ndim=nd, flags="C_CONTIGUOUS,ALIGNED" + (",WRITEABLE" if write else "")
        )

    lib.verify_rows.argtypes = [arg(np.uint64, 2), arg(np.uint64, 1, True), ct.c_size_t, ct.c_int]
    lib.verify_rows.restype = ct.c_int
    lib.prefix_cdf.argtypes = [
        arg(np.uint8, 2),
        arg(np.float64, 2),
        arg(np.uint64, 2, True),
        arg(np.uint64, 1, True),
        ct.c_size_t,
        ct.c_int,
        ct.c_int,
        ct.c_int,
        ct.c_int,
    ]
    lib.prefix_cdf.restype = ct.c_int
    return lib


def integer(p, k, n, w):
    if not (0 <= p <= SCALE and 0 <= k <= n <= 8192 and 1 <= w <= CAP):
        return SCALE + 1
    den = w + 8 * n
    return (p * w + 8 * k * SCALE + den // 2) // den


def stress(lib):
    cases = []
    for p in (0, 1, SCALE // 2, SCALE - 1, SCALE, SCALE + 1):
        for n in (0, 1, 31, 1024, 8192, 8193):
            for k in (0, n // 2, n, n + 1):
                for w in (0, 1, 3, 2048, CAP, CAP + 1):
                    cases.append((p, k, n, w))
    rng = np.random.default_rng(210614)
    for i in range(24000):
        n = int(rng.integers(0, 8193))
        cases.append(
            (
                int(rng.integers(0, SCALE + 1)),
                int(rng.integers(n + 1)),
                n,
                int(rng.integers(1, CAP + 1)),
            )
        )
    for i in range(4):
        args = [SCALE // 3, 80, 160, 256]
        args[i] = 2**64 - 1
        cases.append(tuple(args))
    a = np.array(cases, np.uint64)
    truth = np.array([integer(*q) for q in cases], np.uint64)
    out = np.empty_like(truth)
    for op in (0, 1):
        assert lib.verify_rows(a, out, len(out), op) == 0 and np.array_equal(out, truth)
    return dict(
        rows=len(out), rejected=int((truth > SCALE).sum()), result=sha256(out.tobytes()).hexdigest()
    )


def invoke(lib, x, p, offset, out, kind):
    x = np.ascontiguousarray(x, dtype=np.uint8)
    p = np.ascontiguousarray(p, dtype=np.float64)
    n, t = x.shape
    v = p.shape[-1]
    stats = np.zeros(4, np.uint64)
    assert p.shape == out.shape == (n * t, v)
    start = process_time_ns()
    status = lib.prefix_cdf(x, p, out, stats, n, t, v, offset, kind)
    elapsed = (process_time_ns() - start) * 1.0e-9
    if status != 0:
        raise ValueError(f"input or state rejected: {status}")
    return stats, elapsed


def reference(p, c, offset):
    # The validation panels are deliberately small enough to use Python integers.
    n, v = p.shape
    total = c.sum(-1, dtype=np.int64)
    result = np.zeros_like(p, dtype=np.uint64)
    for i in range(n):
        prefix = 0.0
        part = [0] * 8
        for j in range(v):
            prefix += float(p[i, j])
            current = min(SCALE, int(prefix * SCALE + 0.5)) if j < v - 1 else SCALE
            for h in range(8):
                part[h] += int(c[h, i, j])
                current = integer(current, part[h], int(total[h, i]), 1 << max(0, offset + 5 - h))
            result[i, j] = current
    return result


def small(lib):
    rng = np.random.default_rng(12719)
    size = 0
    for v in (1, 2, 65, 97):
        for width in (1, 8, 19, 64):
            x = rng.integers(0, v, (2, width))
            x[0] = np.arange(width) % min(v, 2)
            p = rng.uniform(size=(x.size, v))
            p /= p.sum(1, keepdims=True)
            c, _ = lm.counts(x, v)
            out = np.empty(p.shape, np.uint64)
            for off in (-3, 2, 6, 13):
                truth = reference(p, c, off)
                for op in (0, 1):
                    stats, _ = invoke(lib, x, p, off, out, op)
                    assert np.array_equal(truth, out)
                    assert stats[2] == c.sum()
                size += out.size
    return size


def replay(lib, root, key):
    vocab, parts = lm.load(root, key)
    v = len(vocab)
    raw, meta = lm.fit(v, parts)
    doc = json.loads(Path(f"online_{key}.json").read_text())
    assert doc["setup"]["sha"] == meta["sha"]
    rows = []
    for ref in doc["cases"]:
        spec = ref["validation"]
        x, y = lm.cut(parts[2], ref["t"])
        p, b, w, detail = lm.forecast(raw, x, v, spec)
        got = np.empty_like(b, np.uint64)
        other = np.empty_like(got)
        stats, tm = invoke(lib, x, p, spec["offset"], got, 1)
        rep, _ = invoke(lib, x, p, spec["offset"], other, 0)
        assert np.array_equal(stats, rep) and np.array_equal(got, other)
        times = np.zeros((5, 2))
        for i in range(5):
            for j in (i % 2, 1 - i % 2):
                data, elapsed = invoke(lib, x, p, spec["offset"], other if j == 0 else got, j)
                times[i, j] = elapsed
                assert np.array_equal(data, stats)
        assert np.array_equal(other, got) and np.all(got[:, -1] == SCALE)
        assert np.all(got[:, 1:] >= got[:, :-1])
        zero = np.zeros((len(got), 1), np.uint64)
        quant = np.diff(got, axis=1, prepend=zero)
        assert np.all(quant.sum(1) == SCALE)
        error = np.max(np.abs(quant.astype(float) / SCALE - b))
        # Unit pseudocount on the integer lattice makes log scores finite for all inputs.
        fixed = (quant.astype(float) + 1.0) / (SCALE + v)
        rawdiff = float(np.max(abs(fixed - b)))
        assert error <= 10.0 / SCALE and rawdiff <= (10.0 + v) / SCALE
        mix = lm.mix_weights(x, p, fixed, spec)
        result, _ = lm.evaluate(x, y, p, fixed, mix)

        def compare(name):
            old = w[name][:, None]
            new = mix[name][:, None]
            a = p * (1 - old) + b * old
            u = p * (1 - new) + fixed * new
            first = np.argmax(a, axis=1)
            second = np.argmax(u, axis=1)
            delta = np.max(abs(a - u), axis=1)
            top = np.partition(a, -2, axis=1)[:, -2:]
            locked = top[:, 1] - top[:, 0] > 2 * delta
            assert not np.any((first != second) & locked)
            ref0 = ref["results"][name]
            assert lm.digest(first.astype(np.uint8).tobytes()) == ref0["digest"]
            return dict(
                changes=int((first != second).sum()),
                ties=int((top[:, 0] == top[:, 1]).sum()),
                unguaranteed=int((~locked).sum()),
                error=float(delta.max()),
                old=ref0["bpc"],
                bpc=result[name]["bpc"],
                right=result[name]["right"],
                ref=ref0["right"],
                digest=result[name]["digest"],
            )

        res = dict(
            key=key,
            t=ref["t"],
            v=v,
            n=y.size,
            offset=spec["offset"],
            calls=int(stats[0]),
            nonempty=int(stats[1]),
            matched=int(stats[2]),
            workspace=int(stats[3]),
            timing=times.tolist(),
            cdf=lm.digest(got.tobytes()),
            elements=got.size,
            zero=int((quant == 0).sum()),
            raw=float(error),
            safe=rawdiff,
            results={a: compare(a) for a in ("online", "z", "hedge")},
        )
        print(
            key,
            ref["t"],
            stats.tolist(),
            np.median(times, axis=0),
            error,
            rawdiff,
            [
                (k, a["changes"], a["right"] - a["ref"], a["bpc"] - a["old"])
                for k, a in res["results"].items()
            ],
            flush=True,
        )
        rows.append(res)
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("object", type=Path)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    lm.torch.set_num_threads(1)
    lib = interface(a.object)
    meta = dict(object=OBJECT, integer=stress(lib), cells=small(lib))
    print(meta, flush=True)
    meta["runs"] = [z for k in lm.HOME for z in replay(lib, a.root, k)]
    Path("cdf_validation.json").write_text(json.dumps(meta, indent=2, allow_nan=False) + "\n")
