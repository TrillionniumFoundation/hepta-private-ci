"""Issue one concealed 24-row diagnostic. Keep the seed separate until scoring."""
from fractions import Fraction
from hashlib import sha256, shake_256
import json
import math
import os
from pathlib import Path
import secrets
import sys

N, Q, S = 151, 1 << 48, 1 << 61
GEOMETRY = "0813aed66fe2c02d2a7d139ad4cc6adab22577e5f430ce0480f2e2275edbd557"


def need(ok, name):
    if not ok:
        raise ValueError(name)


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def save(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def geometry(path):
    raw = Path(path).read_bytes()
    need(digest(raw) == GEOMETRY, "geometry")
    return json.loads(raw)


def feature(rates, t):
    return [round(S * math.exp(-v * t)) for v in rates]


def prior_row(g):
    total, previous, out = Fraction(), 0, []
    for i, v in enumerate(g["prior"]):
        total += Fraction.from_float(v)
        current = Q if i == N - 1 else round(total * Q)
        out.append(current - previous)
        previous = current
    need(len(out) == N and sum(out) == Q and min(out) > 0, "prior")
    return out


def dot(q, x):
    return round(Fraction(sum(a * b for a, b in zip(q, x, strict=True)), Q))


def secret_row(g, seed, index):
    # Two disjoint group means remove the two anchor offsets.
    raw = shake_256(b"theta-hidden-1" + seed + bytes([index])).digest(4 * N)
    z = [int.from_bytes(raw[i:i+4], "big") - (1 << 31) for i in range(0, len(raw), 4)]
    if index < 12:
        z = [sum(z[(j + i) % N] for i in range(-5, 6)) for j in range(N)]
    p = prior_row(g)
    h = feature(g["rates"], g["retained_dates"][1])
    lo = sum(p[:75])
    hi = sum(p[75:])
    ph = [a * b for a, b in zip(p, h)]
    loh = sum(ph[:75])
    hih = sum(ph[75:])
    m = sum(a * b for a, b in zip(p, z))
    v = sum(a * b for a, b in zip(ph, z))
    det = lo * hih - hi * loh
    a, b = Fraction(m * hih - v * hi, det), Fraction(v * lo - m * loh, det)
    u = [x - (a if i < 75 else b) for i, x in enumerate(z)]
    scale = Fraction(7, 20) / max(map(abs, u))
    total, last, q = Fraction(), 0, []
    for x, coeff in zip(p, u):
        total += x * (1 + scale * coeff)
        now = round(total)
        q.append(now - last)
        last = now
    need(total == Q and sum(q) == Q and min(q) > 0, "target row")
    need(abs(dot(p, h) - dot(q, h)) <= S // (10 ** 12), "target anchor")
    return q


def issue(g, seed):
    need(len(seed) == 32, "seed")
    rows = [secret_row(g, seed, i) for i in range(24)]
    need(len(set(map(tuple, rows))) == 24, "distinct targets")
    x = [feature(g["rates"], t) for t in g["train_dates"]]
    return dict(schema="theta-hidden-v1", geometry=GEOMETRY,
                seed_sha256=digest(seed), rows_sha256=digest(canonical(rows)),
                responses=[[dot(q, v) for v in x] for q in rows])


def test_dates(rows_digest):
    # 32 stratified dates per decade. Row commitment precedes prediction.
    raw = shake_256(b"dates-v1" + bytes.fromhex(rows_digest)).digest(4 * 192)
    u = [(int.from_bytes(raw[i:i+4], "big") + 0.5) / (1 << 32) for i in range(0, len(raw), 4)]
    return [10 ** (-3 + (i + v) / 32) for i, v in enumerate(u)]


if __name__ == "__main__":
    g = geometry(sys.argv[1])
    seed = secrets.token_bytes(32)
    feed = canonical(issue(g, seed))
    save(sys.argv[3], (seed.hex() + "\n").encode())
    save(sys.argv[2], feed)
    print("observation SHA256", digest(feed))
