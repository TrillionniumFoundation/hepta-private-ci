"""Six packed weighted bytes per row, eight independent exact nonnegative accumulators."""

import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
from time import process_time
import numpy as np

HERE = Path(__file__).resolve().parent
OBJECT = "e27432c5033264d117efe16de1eb5ee09c748b668b1fd6273aa1b032b7d08b76"
BAD = 2**32 - 1
DEN = (15, 31, 63, 127, 251)


def library(obj):
    if sha256(obj.read_bytes()).hexdigest() != OBJECT:
        raise ValueError("unexpected HIA object")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "mix.so"
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-O3",
                "-fPIC",
                "-shared",
                "-Wall",
                "-Wextra",
                "-Werror",
                str(obj),
                str(HERE / "byte_mix.c"),
                "-o",
                str(path),
            ],
            check=True,
        )
        lib = ct.CDLL(str(path))
    src = np.ctypeslib.ndpointer(dtype=np.uint64, ndim=2, flags="C_CONTIGUOUS,ALIGNED")
    dst = np.ctypeslib.ndpointer(dtype=np.uint64, ndim=1, flags="C_CONTIGUOUS,ALIGNED,WRITEABLE")
    lib.run_mix.argtypes = [src, dst, ct.c_size_t, ct.c_int]
    lib.run_mix.restype = ct.c_int
    return lib


def batch(lib, p, h=True):
    if p.ndim != 2 or p.shape[1] != 6:
        raise ValueError("need six slots")
    out = np.empty(len(p), dtype=np.uint64)
    if lib.run_mix(p, out, len(p), int(h)):
        raise ValueError("empty or invalid batch")
    return out


def oracle(row):
    q = [int(t) >> 8 for t in row]
    if any(int(t) < 0 or int(t) > 65535 for t in row) or not 0 < sum(q) <= 251:
        return BAD
    return sum(
        (1 << (8 * k)) * sum(w * ((int(t) >> k) & 1) for t, w in zip(row, q)) for k in range(8)
    )


def stress(lib):
    rng = np.random.default_rng(32865)
    rows = [[0] * 6, [255] * 6, [0x8080] * 6, [0xAAAA] * 6]
    for j in range(6):
        for level in DEN:
            for x in range(256):
                v = [255] * 6
                v[j] = (level << 8) | x
                rows.append(v)
        for bad in (252 << 8, 65536, 2**64 - 1):
            v = [0] * 6
            v[j] = bad
            rows.append(v)
    for _ in range(16384):
        q = rng.multinomial(int(rng.integers(1, 252)), rng.dirichlet(np.ones(6)))
        v = (q << 8) | rng.integers(0, 256, 6)
        rows.append(v.tolist())
    p = np.array(rows, dtype=np.uint64)
    expected = np.array([oracle(v) for v in rows], dtype=np.uint64)
    for h in (False, True):
        out = batch(lib, p, h)
        assert np.array_equal(out, expected)
        assert np.array_equal(batch(lib, p[:, ::-1].copy(), h), out)
    v = np.tile(p[-16384:], (8, 1))
    times = []
    for _ in range(11):
        pair = [0.0, 0.0]
        for h in rng.permutation(2):
            start = process_time()
            y = batch(lib, v, h)
            pair[h] = process_time() - start
            assert np.array_equal(y.reshape(8, -1), np.broadcast_to(out[-16384:], (8, 16384)))
        times.append(pair)
    return dict(
        cases=len(rows),
        reject=int((expected == BAD).sum()),
        object=OBJECT,
        outputs=sha256(expected.tobytes()).hexdigest(),
        batch=len(v),
        seconds=times,
    )


def integer(p, q):
    z = np.asarray(p, dtype=np.float64)
    if (
        q not in DEN
        or z.shape[-1] != 6
        or (z < 0).any()
        or not np.allclose(z.sum(-1), 1, atol=1e-11, rtol=0)
    ):
        raise ValueError("probability rows and an allowed scale required")
    raw = (z / z.sum(-1, keepdims=True)) * q
    w = np.floor(raw).astype(np.int64)
    n = q - w.sum(-1, keepdims=True)
    rank = np.argsort(np.argsort(w - raw, axis=-1, kind="stable"), axis=-1)
    w += rank < n
    assert (w.sum(-1) == q).all() and (w >= 0).all()
    assert np.max(abs(w - raw).sum(-1)) <= 3 + 1e-11
    return w


def mixing(lib, w, signs, q):
    b = np.packbits(signs > 0, axis=-1).squeeze(-1)
    codes = (w << 8) | b[..., None, :]
    result = batch(lib, np.ascontiguousarray(codes.reshape(-1, 6), dtype=np.uint64))
    assert (result != BAD).all()
    h = (result[:, None] >> (8 * np.arange(7, -1, -1, dtype=np.uint64))) & 255
    expected = w @ ((signs > 0).astype(np.int64))
    assert np.array_equal(h, expected.reshape(-1, 8))
    return 2 * h.astype(float).reshape(expected.shape) / q - 1


def sources(name):
    import roll_switch as sw

    if name == "tower":
        from roll_decision import selected

        p, t = selected()
        return p, t, sw.read("roll_distant")
    if name != "field":
        raise ValueError("source")
    from roll_fisher import deployed
    from roll_address import identities
    from retrieval import inputs
    from torch import arange

    x, g, _, ref = inputs()
    rec = sw.read("roll_field")
    assert rec["source"] == ref
    group, _, truth = sw.seed_data()
    obs = [
        z[g > 0][arange(len(idx))[:, None], idx].numpy()
        for z, idx in zip(x, identities(len(group)))
    ]
    score = deployed(rec, obs)[group > 1]
    assert sha256(score.tobytes()).hexdigest() == rec["scores"]
    p = sw.router(score, 1, "set")
    return np.stack([p, p.swapaxes(-1, -2)]), truth[:, group > 1], sw.read("roll_field_delay")


def simulate(first, second, delays):
    import roll_phase as ph

    # Same noise field as the unquantized panel, including both four-frame writes.
    rng = np.random.default_rng(3648)
    blank = np.zeros_like(first)
    z = (blank, blank + ph.constants()[-1], blank + ph.constants()[-1], blank)

    def step(a):
        nonlocal z
        obs, z = ph.array_step(a + rng.uniform(-0.2, 0.2, a.shape[1:]), z, gain=9.0)
        return obs

    for v in (first, second):
        for _ in range(4):
            step(7 * np.tanh(10 * v))
    reports = {0: second > 0}
    for j in range(1, max(delays) + 1):
        val = step(blank)
        if j in delays:
            reports[j] = val > 0
    return reports


def trial(name, lib):
    from roll_switch import DIRECTIONS, payload
    from roll_decision import sharpen

    p, t, gold = sources(name)
    p = np.stack([sharpen(p, k) for k in (1, 64)])
    old, new = payload(t.shape[1])
    target = (t @ new) > 0
    covered = (p * t).sum(-1) >= 0.65
    truth = [p @ symbols for symbols in (old, new)]
    base = simulate(*truth, (512, 4096))
    tab = {}

    def counts(ok):
        return ok.sum(axis=(-1, -2)).tolist()

    for delay, val in base.items():
        key = f"strong_{delay}" if delay else "immediate"
        result = (val == target).all(-1)
        for i, k in enumerate(("1", "64")):
            for j, d in enumerate(DIRECTIONS):
                assert gold[k][d][key] == result[i, j].sum(-1).tolist()
    for q in DEN:
        a = integer(p, q)
        flip = integer(p[..., ::-1], q)[..., ::-1]
        reordered = max(np.max(abs((a - flip) @ s)) / q for s in (old, new))
        drive = [mixing(lib, a, s, q) for s in (old, new)]
        errors = [float(np.max(np.abs(x - y))) for x, y in zip(truth, drive)]
        assert max(errors) <= 3 / q + 1e-11
        for sig, val in zip((old, new), drive):
            if q >= 127:
                assert ((7 * np.tanh(10 * val) * (t @ sig))[covered] >= 6.95).all()
        reports = simulate(*drive, (512, 4096) if q == 251 else (512,))
        item = {}
        for delay, y in reports.items():
            orig = base[delay]
            ok = (y == target).all(-1)
            was = (orig == target).all(-1)
            if q >= 127:
                assert ok[covered].all()
            item[str(delay)] = dict(
                hit=counts(ok),
                was=counts(was),
                covered=counts(covered),
                lost=counts(was & ~ok),
                gained=counts(~was & ok),
                change=counts((y != orig).any(-1)),
                bits=(y == target).sum(axis=(-1, -2, -3)).tolist(),
            )
        tab[str(q)] = dict(
            errors=errors,
            permute=float(reordered),
            rows=item,
            tie=int((a != flip).any(-1).sum()),
            codes=sha256(a.tobytes()).hexdigest(),
        )
    return tab


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("stress", "field", "tower"))
    ap.add_argument("--object", required=True, type=Path)
    args = ap.parse_args()
    lib = library(args.object)
    data = stress(lib) if args.mode == "stress" else trial(args.mode, lib)
    Path("byte_mix_" + args.mode + ".json").write_text(
        json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n"
    )
