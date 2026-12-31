"""Exact score preservation proof for frozen HCSN feature matrices. CPU, no pickle."""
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
            X, y, W, T = (z[k] for k in ("train", "train_y", "W0", "text"))
    check(X.shape == (4984, 96) and X.dtype.str == "<f4")
    check(W.shape == (96, 256) and W.dtype.str == "<f4")
    check(y.shape == (4984,) and y.dtype.str == "<i8" and set(y) == set(range(72)))
    check(np.isfinite(X).all() and np.isfinite(W).all())
    check(T.shape == (72, 96) and T.dtype.str == "<f4" and np.isfinite(T).all())
    return X[y >= 36], W, T


def residue(x):
    u, v = float(x).as_integer_ratio()
    return u * pow(v, -1, P) % P


def residues(arr):
    return np.array([[residue(v) for v in row] for row in arr], dtype=np.int64)


def reduce(A, m=None):
    # Signed 64 bit intermediates. At most 300 terms below P**2 in any dot.
    X = A.copy() % P
    det = 1
    r = 0
    for j in range(X.shape[1] if m is None else m):
        k = np.flatnonzero(X[r:, j])
        if not k.size:
            det = 0
            continue
        i = r + k[-1]
        if i != r:
            X[[r, i]] = X[[i, r]]
            det = -det
        u = int(X[r, j])
        det = det * u % P
        X[r] = (X[r] * pow(u, -1, P)) % P
        v = X[:, j].copy()
        v[r] = 0
        X = (X - v[:, None] * X[r]) % P
        r += 1
    return det, r, X


def proof(seed, protected, W0, text):
    check(len(protected) >= 300)
    X = residues(protected[:300])
    W = residues(W0)
    T = residues(text)
    H = ((X @ W % P) @ (T @ W % P).T) % P
    d, sr, B = reduce(X[:98].T, 96)
    dt, tr, F = reduce(T, 72)
    if sr != 96 or tr != 72:
        return dict(seed=seed, rigid=False, inconclusive=True)
    R = B[:, 96:].T
    check(not ((R @ X[:96] - X[96:98]) % P).any())
    terms = []
    for a in range(2):
        L = np.zeros((72, 98), dtype=np.int64)
        L[:, :96] = H[:96].T * R[a]
        L[:, 96 + a] = -H[96 + a]
        check(not (L.sum(axis=1) % P).any())
        terms.append(L % P)
    _, s, _ = reduce(np.vstack(terms))
    visible = int(np.any(H, axis=1).sum())
    N = np.vstack((-F[:, 72:], np.eye(24, dtype=np.int64))) % P
    check(not (T @ N % P).any())
    V = X @ N % P
    i, j = np.triu_indices(24)
    Z = (V[:, i] * V[:, j] * np.where(i == j, 1, 2)) % P
    dz, z, _ = reduce(Z)
    return dict(seed=seed, prime=P, protected=len(protected), used=len(X),
                det_B=d, det_text72=dt, relative_scale_rank=s, visible=visible,
                norm_rank=z, det_norm=dz, rigid=bool(visible == 300 and z == 300 and s == 97))


def self_test():
    check(all(P % k for k in range(2, math.isqrt(P) + 1)))
    rng = np.random.default_rng(71)
    X, W, T = [rng.integers(-64, 65, shape).astype("<f4")
               for shape in ((300, 96), (96, 256), (72, 96))]
    check(proof(0, X, W, T)["rigid"])
    # Hidden directions can change under an output rotation.
    check(np.array_equal(W @ W.T, W[:, ::-1] @ W[:, ::-1].T))
    check(not np.array_equal(W, W[:, ::-1]))
    X[-1] = X[-2]
    check(not proof(0, X, W, T)["rigid"])
    X[96] = X[0]
    check(proof(0, X, W, T)["relative_scale_rank"] < 97)
    T[-1] = T[-2]
    check(proof(0, X, W, T)["inconclusive"])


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
        print("synthetic score proof, output rotation, rank deficiencies OK")
    else:
        parser.error("provide the parent directory, or --self-test alone")
