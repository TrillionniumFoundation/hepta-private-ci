"""Cross-check row identities, the byte budget, fitted contents and a direct causal replay."""

import argparse
import json
from pathlib import Path
from hashlib import sha256
import numpy as np
import restart_sparse as s
from check_restart_char import check_scores


def kl(p, q):
    return float(p @ np.log(p / q))


def geometry():
    rng = np.random.default_rng(21119)
    for _ in range(128):
        q = rng.uniform(0.001, 1.0, s.V)
        q /= q.sum()
        n = rng.integers(0, 36, s.V)
        n[rng.random(s.V) < 0.6] = 0
        lam = float(rng.choice(s.SCALES))
        total = n.sum()
        p = (n + lam * q) / (total + lam)
        written = n * (rng.random(s.V) > 0.6)
        v = s.project(q[None], written[None], np.array([total]), lam)[0]
        mask = written > 0
        assert abs(v.sum() - 1) < 1.0e-13 and np.max(np.abs(p[mask] - v[mask]), initial=0) < 1.0e-13
        alt = q.copy()
        alt[mask] *= rng.uniform(0.1, 5.0, mask.sum())
        alt /= alt.sum()
        assert abs(kl(p, alt) - kl(p, v) - kl(v, alt)) < 1.0e-12
        assert abs(kl(p, q) - kl(p, v) - kl(v, q)) < 1.0e-12
        left, route, merit, charge = s.choices(n[None], np.array([total]), q[None], p[None])
        prev = 0.0
        for j in range(int(left[0])):
            a = route[0, : j + 1]
            b = np.zeros_like(n)
            b[a] = n[a]
            r = s.project(q[None], b[None], np.array([total]), lam)[0]
            value = kl(r, q) * (total + s.PROXY)
            assert abs(value - merit[0, j]) < 1.0e-9 and value >= prev - 1.0e-9
            prev = value
        hull = s.hull(charge[0] + 9, merit[0])
        slope = np.diff([r[2] for r in hull]) / np.diff([r[1] for r in hull])
        assert np.all(np.diff(slope) <= 0)
    for x in (0, 1, 127, 128, 16383, 16384, 2097151, 2097152, 268435455, 268435456, 2**30 - 1):
        z = s.put(x)
        assert len(z) == s.code_len(np.array(x))
        assert s.get(z, 0) == (x, len(z))


def causal(raw, x, y, archive):
    # Rebuild each queried vector by suffix recursion with no batched address plan.
    model, lam = s.decode(raw)
    levels = [
        {int(k): (b, int(a)) for k, b, a in zip(keys, n, total, strict=True)}
        for keys, n, total in model
    ]
    cache = {}

    def read(key):
        if key in cache:
            return cache[key]
        h = len(key)
        code = 0
        for x in key:
            code = code * 65 + int(x)
        if not h:
            n, total = levels[0][0]
            v = (n + 0.5) / (total + 32.5)
        else:
            prior = read(key[1:])
            if code not in levels[h]:
                v = prior
            else:
                n, total = levels[h][code]
                fixed = n > 0
                v = prior.copy()
                v[fixed] = (n[fixed] + lam * prior[fixed]) / (total + lam)
                if np.any(~fixed):
                    v[~fixed] *= (lam + (total - n.sum()) / prior[~fixed].sum()) / (total + lam)
        assert abs(v.sum() - 1) < 1.0e-12 and min(v) > 0
        cache[key] = v
        return v

    ll = np.zeros(x.shape)
    pred = np.zeros(x.shape, dtype=np.uint8)
    for r, row in enumerate(x):
        for j in range(x.shape[1]):
            v = read(tuple(row[max(j - 3, 0) : j + 1].tolist()))
            pred[r, j] = v.argmax()
            ll[r, j] = -np.log2(v[y[r, j]])
    assert sha256(pred.tobytes()).hexdigest() == archive["pred"]
    assert np.max(np.abs(ll.mean(0) - archive["positions"])) < 1.0e-12
    assert (pred == y).sum() == archive["right"]


def verify(file):
    original = json.loads(Path("char_sparse.json").read_text())
    rows = original["results"]
    assert tuple(rows) == s.POLICIES
    assert original["winner"] == min(rows, key=lambda k: min(rows[k]["grid"])) == "edit"
    for k, b in rows.items():
        assert 0 < b["size"] <= s.LIMIT
        assert len(b["grid"]) == len(s.SCALES) and b["scale"] == s.SCALES[np.argmin(b["grid"])]
        assert all(b[f] > 0 for f in ("fit", "select", "test_time"))
        assert len(bytes.fromhex(b["sha"])) == 32
        check_scores(b["test"])
        metadata = b["stats"]
        assert len(metadata) == 5
        assert (sum(a["partial"] for a in metadata) > 0) == k.startswith("edit")
        print(
            k,
            b["size"],
            sum(a["symbols"] for a in metadata),
            min(b["grid"]),
            b["test"]["bpc"],
            100 * b["test"]["right"] / b["test"]["n"],
        )
    if file:
        (x, y), valid, test = s.data(file)
        options = s.prepare(s.count(x, y))
        for k, b in rows.items():
            raw, info = s.pack(options, k, s.SCALES.index(b["scale"]))
            assert (
                info == b["stats"] and sha256(raw).hexdigest() == b["sha"] and len(raw) == b["size"]
            )
            model, _ = s.decode(raw)
            plan = s.compile_score(model, s.prepare_score(*valid))
            scores = np.array([s.score(plan, lam) for lam in s.SCALES])
            assert np.max(np.abs(scores - b["grid"])) < 1.0e-12
            causal(raw, *test, b["test"])
            print(k, "replayed", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--file")
    args = p.parse_args()
    geometry()
    verify(args.file)
