"""Thin task wrapper. CUDA performs every learned operation, including all optimizer steps."""

import numpy as np
import sys, hashlib, json, ctypes, math, time
from pathlib import Path

TRIALS = [2017, 2027, 2039]
P = 25568
BATCH = 1024
TEXT = "5ae4212bb0bb1ec1fdb726e993f206a5cadc972350e69579e18565c0d70d0d75"
CURVE_HASH = "87ce94b0d27c38a26c5c0fbfb9bfe7ee01c90817a6b618b26a7a4c028345fae6"
SOURCE = "c99f3dc52db68924afb1622282df2019bc83d1c77e1e4eeb0bbc3d0f0f1ef786"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def initialize(seed):
    g = np.random.RandomState(seed)
    group = [g.standard_normal((128, 48)).ravel()]
    for fan, units in [(48, 48), (96, 48), (96, 128)]:
        bound = 1 / math.sqrt(fan)
        group.append(g.uniform(-bound, bound, (units, fan)).ravel())
        group.append(g.uniform(-bound, bound, (units,)))
    v = np.concatenate(group).astype("<f4")
    assert v.shape == (P,)
    i = (
        np.random.RandomState(seed + 3900)
        .randint(262145 - 64, size=(300, 16))
        .astype("<i4")
    )
    return v, i


def train(so, curve, payload, output, expected_arch):
    if digest(curve) != CURVE_HASH or digest(payload) != TEXT:
        raise ValueError("input hashes")
    lib = ctypes.CDLL(str(Path(so).resolve()))
    name = ctypes.create_string_buffer(256)
    ver = ctypes.c_int()
    arch = lib.gpu(name, ctypes.byref(ver))
    if arch != expected_arch:
        raise ValueError((arch, expected_arch))
    spec = dict(
        arch=arch,
        version=ver.value,
        gpu=name.value.decode("ascii"),
        source=SOURCE,
        table=CURVE_HASH,
        text=TEXT,
        binary=digest(Path(so).read_bytes()),
        numpy=np.__version__,
        records=[],
    )
    fit = lib.fit
    fit.argtypes = [ctypes.c_void_p] * 8
    fit.restype = ctypes.c_int
    chars = np.frombuffer(payload, dtype=np.uint8)
    tab = np.array(json.loads(curve)["pieces"], dtype="<f4")
    arrays = {}
    for seed in TRIALS:
        start = time.perf_counter()
        init, indices = initialize(seed)
        prep = time.perf_counter() - start
        audit = np.zeros(128 * BATCH + 2 * P, dtype="<f4")
        chosen = np.zeros(P, dtype="<f4")
        diag = np.zeros(28, dtype="<f8")
        argmax = np.zeros(65536, dtype="<i4")
        start = time.perf_counter()
        status = fit(
            *(
                a.ctypes.data
                for a in (chars, tab, init, indices, audit, chosen, diag, argmax)
            )
        )
        elapsed = time.perf_counter() - start
        if (
            status
            or not all(np.isfinite(a).all() for a in (audit, chosen, diag))
            or not (0 <= argmax.min() <= argmax.max() < 128)
        ):
            raise ArithmeticError((seed, status))
        logits, grad, after = np.split(audit, [BATCH * 128, BATCH * 128 + P])
        record = dict(
            seed=seed,
            sample=prep,
            fit_call=elapsed,
            loss=float(diag[0]),
            norm=float(diag[1]),
            init=float(diag[2]),
            step1=float(diag[3]),
            evaluation=float(diag[4]),
            total=float(diag[5]),
            at=int(diag[6]),
            val=float(diag[7]),
            test=float(diag[8]),
            replay=float(diag[9]),
            history=diag[10:].reshape(6, 3).tolist(),
            start=digest(init.tobytes()),
            index=digest(indices.tobytes()),
            params=digest(chosen.tobytes()),
            correct=[
                int(
                    (
                        argmax[j * 32768 : (j + 1) * 32768]
                        == chars[pos + 1 : pos + 32769]
                    ).sum()
                )
                for j, pos in enumerate([262145, 294914])
            ],
        )
        spec["records"].append(record)
        for key, value in [
            ("logits", logits),
            ("grad", grad),
            ("after", after),
            ("chosen", chosen),
            ("argmax", argmax.astype("u1")),
        ]:
            arrays[key + str(seed)] = value
        print(seed, record["at"], record["test"], record["total"], flush=True)
    arrays["meta"] = np.frombuffer(
        json.dumps(spec, separators=(",", ":"), allow_nan=False).encode(), dtype="u1"
    )
    with open(output, "xb") as f:
        np.savez_compressed(f, **arrays)
    print(
        "complete", len(spec["records"]), digest(Path(output).read_bytes()), flush=True
    )


if __name__ == "__main__":
    train(
        sys.argv[1],
        Path(sys.argv[2]).read_bytes(),
        Path(sys.argv[3]).read_bytes(),
        sys.argv[4],
        int(sys.argv[5]),
    )
