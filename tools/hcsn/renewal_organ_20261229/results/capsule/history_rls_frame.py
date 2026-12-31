"""Exact projective-frame proof for frozen HCSN feature matrices. CPU, no pickle."""
import argparse, hashlib, io, json, math, os, pathlib, tarfile
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np

REFS = {"137":["basis-parent-137.tar","1890c242a54b4f96446828edbe8d947e2af9ebed",6205440,"012de46ecaf47d330e32b44ad8792b8189777cf58d2cd93c3156d0f9396ddb35"],"311":["basis-parent-311.tar","170630c661eab3bfa3781576a47c93c59017aec0",6205440,"341d3596e6c02d79909438912031ffa5c6ef27c6ee4234453ca64d6e7e6e16b0"],"557":["basis-parent-557.tar","c1b6a7549bce70b17ae8d2ff8c8093f6f25e6a94",6205440,"43a2a786bd26291f092e43a12e60341ae2eede5c59f9a5b3aecfb1c8d210aa74"]}
P = 65521


def check(ok, label="verification"):
    if not ok:
        raise ValueError(label)


def load(root, key):
    name, oid, n, digest = REFS[key]
    p = root / name
    check(not p.is_symlink() and p.is_file() and p.stat().st_size == n)
    raw = p.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == digest)
    check(hashlib.sha1(("blob %d\0" % n).encode() + raw).hexdigest() == oid)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as t:
        picks = [m for m in t if pathlib.PurePosixPath(m.name).name == "basis.npz"]
        check(len(picks) == 1)
        m, = picks
        check(m.isfile() and not m.sparse and 0 < m.size < 3000000)
        payload = t.extractfile(m).read(m.size + 1)
        check(len(payload) == m.size)
        with np.load(io.BytesIO(payload), allow_pickle=False) as z:
            X, y, W = (z[k] for k in ("train", "train_y", "W0"))
    check(X.shape == (4984, 96) and X.dtype.str == "<f4")
    check(W.shape == (96, 256) and W.dtype.str == "<f4")
    check(y.shape == (4984,) and y.dtype.str == "<i8" and set(y) == set(range(72)))
    check(np.isfinite(X).all() and np.isfinite(W).all())
    return X[y >= 36], W


def residue(x):
    u, v = float(x).as_integer_ratio()
    return u * pow(v, -1, P) % P


def eliminate(matrix):
    # Independent forward elimination; back substitution done separately.
    a = [[residue(v) for v in row] for row in matrix]
    n = len(a)
    det = 1
    for j in range(n):
        k = next((i for i in range(j, n) if a[i][j]), None)
        if k is None:
            return 0, []
        if k != j:
            a[k], a[j] = a[j], a[k]
            det = -det
        det = det * a[j][j] % P
        inv = pow(a[j][j], -1, P)
        for i in range(j + 1, n):
            scale = a[i][j] * inv % P
            a[i] = [(u - scale * v) % P for u, v in zip(a[i], a[j])]
    if len(a[0]) == n:
        return det, []
    check(len(a[0]) == n + 1)
    sol = [0] * n
    for j in reversed(range(n)):
        t = a[j][-1] - sum(sol[k] * a[j][k] for k in range(j + 1, n))
        sol[j] = t * pow(a[j][j], -1, P) % P
    for row in matrix:
        check((sum(r * residue(v) for r, v in zip(sol, row)) - residue(row[n])) % P == 0)
    return det, sol


def proof(seed, protected, W):
    n = W.shape[0]
    check(len(protected) > n and protected.shape[1] == n and W.shape[1] >= n)
    d, sol = eliminate(protected[:n + 1].T)
    w, _ = eliminate(W[:, :n])
    nz = sum(bool(v) for v in sol)
    return dict(seed=seed, prime=P, train_protected=len(protected), det_protected=d,
                det_W_first_columns=w, nonzero_coordinates=nz, frame=bool(d and w and nz == n))


def self_test():
    check(all(P % k for k in range(2, math.isqrt(P) + 1)))
    check(residue(np.float32(-0.125)) * 8 % P == P - 1)
    check(residue(np.float32(2.0 ** -149)) * pow(2, 149, P) % P == 1)
    B = np.eye(96, dtype="<f4")
    X = np.vstack([B, np.ones(96, dtype="<f4")])
    W = np.pad(B, ((0, 0), (0, 160)))
    q = proof(0, X, W)
    check(q["frame"] and q["det_protected"] == q["det_W_first_columns"] == 1)
    Wbad = W.copy()
    Wbad[1] = Wbad[0]
    check(not proof(0, X, Wbad)["frame"])
    X[-1, -1] = 0
    check(not proof(0, X, W)["frame"])
    # Counterexample when a coordinate is missing.
    W1 = W.copy()
    W1[-1] *= 2
    def normalize(a):
        return a / np.linalg.norm(a, axis=1)[:, None]
    check(np.array_equal(normalize(X @ W1), normalize(X @ W)))
    t = (B[0] + B[-1])[None, :]
    check(not np.allclose(normalize(t @ W1), normalize(t @ W)))
    X[0] = X[1]
    check(not proof(0, X, W)["frame"])
    check(eliminate([[0, 1], [1, 0]]) == (P - 1, []))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=pathlib.Path, nargs="?")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    self_test()
    if args.root is not None:
        results = [proof(int(key), *load(args.root, key)) for key in REFS]
        if args.check:
            receipt = pathlib.Path(__file__).with_suffix(".json")
            check(results == json.loads(receipt.read_bytes()), "receipt")
        print(json.dumps(results, separators=(",", ":")))
    elif args.self_test and not args.check:
        print("synthetic frame, missing coordinate, duplicate rows, sign, subnormal OK")
    else:
        parser.error("provide the parent directory, or --self-test alone")
