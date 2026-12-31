"""Build portable coefficient records from *logical* streams, never from physical chunks."""
import argparse
import base64
import json
import math
from pathlib import Path
import zlib
import numpy as np

from kernels import SIZES, canon, check, sha, MANIFEST


def basis(d):
    r = np.arange(d, dtype="i8")[:, None]
    c = np.arange(60, dtype="i8")[None, :]
    q = np.cos((math.pi / d) * (r + .5) * c)
    q *= math.sqrt(2. / d)
    q[((2 * r + 1) * c) % (2 * d) == d] = 0
    q[:, 0] = 1. / math.sqrt(d)
    return np.ascontiguousarray(q, dtype="<f8")


def pack(tier, streams, descriptions):
    doc = json.loads((descriptions / ("WRITE_" + tier + ".json")).read_bytes())
    check(doc["manifest"] == MANIFEST[tier], "wrong upstream")
    m = doc["metadata"]
    geometry = json.loads((descriptions / "GEOMETRY.json").read_bytes())[tier]
    layers, d = SIZES[tier]
    n = d // 128
    k = len(geometry["tags"])
    check(geometry["dimensions"] == [layers, d] and k == (5 if n == 16 else 6), "shape")
    data = np.fromfile(streams / ("read" + tier + ".u8"), "u1")
    check(sha(data) == m["target"] and len(data) == layers*d*28 and data.max() <= 1, "stream")
    q = basis(d)
    check(sha(q) == m["basis"], "different cosine rounding, use distributed seeds")
    # The low bits of evaluated cosines need not respect the analytic symmetry.
    index, _ = canon(d)
    bits = np.abs(q).view("<i8")
    table = np.zeros(d + 2, dtype="<i8")
    np.maximum.at(table, index, bits)
    delta = bits - table[index]
    check(np.max(np.abs(delta)) < 2**31, "residual range")
    delta = delta.astype("<i4").view("u1").reshape(-1, 4).T.copy()
    a, b, c = (geometry["response"][i] for i in [0, 1, -1])
    U = np.full((n, n), b)
    np.fill_diagonal(U, a)
    U[0, -1] = U[-1, 0] = c
    inv = np.linalg.solve(U, np.eye(n)).astype("<f8")
    err = abs(inv @ U - np.eye(n)).max()
    check(err < 1e-12, "source response")
    rq = math.sqrt((k + 7) / d + 1e-6)
    coeff = np.array([.8 * math.sqrt(1/d + 1e-6), rq * 14, rq * math.log(128),
                      2.**-12 * math.sqrt(layers) * 129 / 128, math.log(.30/.65),
                      -6*math.log(128) - 14*k], dtype="<f8")
    parts = dict(packed=np.packbits(data, bitorder="little"), base=table, residual=delta,
                 inverse=inv, coeff=coeff)
    payload = b"".join(x.tobytes() for x in parts.values())
    encoded = base64.b64encode(zlib.compress(payload, 9)) + b"\n"
    return encoded, dict(metadata=m, parts={k:sha(v.tobytes()) for k,v in parts.items()},
                         raw=sha(payload), encoded=sha(encoded))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("streams", type=Path)
    p.add_argument("descriptions", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir(exist_ok=False)
    specs = {}
    for k in SIZES:
        b, specs[k] = pack(k, args.streams, args.descriptions)
        (args.output / (k + ".b64")).write_bytes(b)
    (args.output / "SEEDS.json").write_text(json.dumps(specs, sort_keys=True, indent=2) + "\n")
