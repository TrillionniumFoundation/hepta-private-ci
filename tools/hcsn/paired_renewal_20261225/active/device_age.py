"""No training data. A NumPy fp64 oracle for a real fused C++ or CUDA executable."""

from pathlib import Path
import ctypes, json, sys, hashlib
import numpy as np

SHAPES = [(8, 1), (8, 3), (64, 16), (128, 64), (8, 257), (4, 1024)]
ROOT = Path(__file__).resolve().parent


def inputs(batch, n):
    rng = np.random.RandomState(60311 + n)
    u = rng.randint(-32768, 32768, size=(batch, n, 48)).astype("f4") / np.float32(16384)
    u[:, :, 0] = -2.0
    u[:, :, 1] = 2.0
    u[:, :, 2] = 0
    u[:, :, 3] = (0.121 - 0.28047628870187924) / 0.086
    u[:, :, 4] = 0.121 / 0.086
    g = rng.randint(-32768, 32768, size=(batch, n, 96)).astype("f4") / np.float32(32768)
    return u, g


def lag(x):
    return np.concatenate((np.zeros_like(x[:, :1]), x[:, :-1]), axis=1)


def oracle(x, g, table):
    q = ((0.121 - 0.086 * x.astype(float)) * 200).clip(0, 60)
    i = np.minimum(59, q.astype(int))
    f = q - i

    def field(j):
        a, b, c, d = (table[i, k + j].astype(float) for k in range(4))
        return a + f * (b + f * (c + f * d)), b + f * (2 * c + 3 * f * d)

    call, dc = field(0)
    put, dp = field(4)
    z = (put - call).clip(min=0)
    v = z * z
    slope = -34.4 * z * (dp - dc)
    slope[(q == 0) | (q == 60)] = 0
    u, w = np.split(g.astype(float), 2, -1)
    old = np.zeros_like(v)
    for t in range(1, v.shape[1]):
        old[:, t] = old[:, t - 1] / 2 + v[:, t - 1] - 0.5
    a = 0.0
    dv = 2 * (u + w * old)
    memory = 0.0
    for t in reversed(range(v.shape[1])):
        dv[:, t] += memory
        memory = memory * 0.5 + 2 * v[:, t] * w[:, t]
    s = np.zeros_like(v)
    for age in range(3):
        if age:
            s += lag(v) if age == 1 else lag(lag(v))
        r = 2 * np.pi * (s + v)
        p = 2 * np.pi * s
        a = a + (0.85 / (3 * np.pi)) * (np.sin(r) - np.sin(p))
        dr = (2 * 0.85 / 3) * np.cos(r) * w
        dp = (2 * 0.85 / 3) * np.cos(p) * w
        dv += dr
        for k in range(1, age + 1):
            dv[:, :-k] += dr[:, k:] - dp[:, k:]
    return np.concatenate((2 * v - 1, 2 * old * v + a), axis=2), dv * slope


def compare(a, b):
    d = a - b
    if not np.isfinite(d).all():
        raise ValueError("non-finite")
    return dict(max=float(abs(d).max()), rms=float(np.sqrt(np.mean(d * d))))


def run(mode, lib, curve):
    rt = ctypes.CDLL(str(Path(lib).resolve()))
    data = dict(
        device=mode,
        numpy=np.__version__,
        binary=hashlib.sha256(Path(lib).read_bytes()).hexdigest(),
        table=hashlib.sha256(Path(curve).read_bytes()).hexdigest(),
        records=[],
    )
    if mode == "cuda":
        name = ctypes.create_string_buffer(256)
        version = ctypes.c_int()
        arch = rt.gpu(name, ctypes.byref(version))
        if arch not in [75, 89]:
            raise ValueError("GPU")
        data.update(gpu=name.value.decode(), arch=arch, cuda_runtime=version.value)
    else:
        assert mode == "cpu"
    coeff = np.array(json.loads(Path(curve).read_text())["pieces"], dtype="f4")
    assert coeff.shape == (60, 8)
    f = rt.compute
    f.restype = ctypes.c_int
    f.argtypes = (
        [ctypes.c_int] * 2 + [ctypes.c_void_p] * 5 + [ctypes.c_int, ctypes.c_void_p]
    )
    for b, n in SHAPES:
        x, g = inputs(b, n)
        y, dx = np.empty_like(g), np.empty_like(x)
        times = np.zeros((7, 2), dtype=np.float32)
        steps = 50 if n == 64 else 5
        rc = f(
            b,
            n,
            x.ctypes.data,
            coeff.ctypes.data,
            g.ctypes.data,
            y.ctypes.data,
            dx.ctypes.data,
            steps,
            times.ctypes.data,
        )
        if rc:
            raise ArithmeticError(("native", rc))
        ref, dref = oracle(x, g, coeff)
        z = dict(
            batch=b,
            n=n,
            active=b * n * 48,
            primal=compare(y, ref),
            adjoint=compare(dx, dref),
            tape_bytes=3 * x.nbytes,
            x=hashlib.sha256(x.tobytes() + g.tobytes()).hexdigest(),
            answer=hashlib.sha256(y.tobytes() + dx.tobytes()).hexdigest(),
            zero=float(abs(dx[:, :, :2]).max()),
            edge=float(abs(dx[:, :, 3:5]).max()),
        )
        z["ok"] = (
            z["primal"]["max"] < 0.001
            and z["adjoint"]["max"] < 0.005
            and z["zero"] == 0
        )
        if mode == "cuda":
            if not np.all(times > 0):
                raise ArithmeticError("device events")
            z.update(
                repeats=steps,
                forward_backward_ms=(times / steps).tolist(),
                median_ms=np.median(times / steps, axis=0).tolist(),
            )
        data["records"].append(z)
    data["ok"] = all(r["ok"] for r in data["records"])
    return data


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), separators=(",", ":"), allow_nan=False))
