"""Portable public-data worker. No filesystem access, sockets, devices, credentials or side effects."""
from base64 import b64decode, b64encode
from hashlib import sha256
import json
import struct
from time import process_time_ns
import zlib

D = 65
Q = 1 << 24
DOMAINS = {"airline": 15, "retail": 16}
VERSION = "hepta-public-replay-1"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(item):
    return json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def identifier(item):
    return sha256(canonical(item)).hexdigest()


def encode(raw):
    return b64encode(zlib.compress(raw, 6)).decode("ascii")


def decode(s, upper):
    check(isinstance(s, str) and len(s) <= 4*upper+128, "body length")
    reader = zlib.decompressobj()
    body = reader.decompress(b64decode(s, validate=True), upper+1)
    check(reader.eof and len(body) <= upper and not reader.unused_data and
          not reader.unconsumed_tail, "compressed body")
    return body


def moments(raw, c):
    check(c in DOMAINS.values() and 0 < len(raw) <= 9*65535 and len(raw) % 9 == 0, "samples")
    out = [[0]*(D+c) for _ in range(D)]
    for bits, label in struct.iter_unpack("<QB", raw):
        check(label < c, "unknown label")
        mask = bits | (1 << 64)
        active = []
        while mask:
            active.append((mask & -mask).bit_length()-1)
            mask &= mask-1
        for j in active:
            for k in active:
                out[j][k] += 1
            out[j][D+label] += 1
    return out


def frame(matrix, c):
    values = [t for j, row in enumerate(matrix) for t in row[:j+1]+row[D:]]
    check(len(values) == D*(D+1)//2+D*c and all(0 <= t < 65536 for t in values), "moment range")
    return encode(struct.pack("<%dH" % len(values), *values))


def unpack(entry, c):
    size = D*(D+1)//2+D*c
    raw = decode(entry["stats"], 2*size)
    data = struct.unpack("<%dH" % size, raw)
    out = [[0]*(D+c) for _ in range(D)]
    pos = 0
    for i in range(D):
        for j in range(i+1):
            out[i][j] = out[j][i] = data[pos]
            pos += 1
        out[i][D:] = list(data[pos:pos+c])
        pos += c
    check(pos == size and out[-1][D-1] == entry["n"] and
          all(sum(r[D:]) == r[D-1] == r[j] for j, r in enumerate(out)), "statistics")
    return out


def plus(a, b, sign=1):
    return [[x+sign*y for x, y in zip(xs, ys)] for xs, ys in zip(a, b)]


def exact(a, b):
    q, r = divmod(a, b)
    check(r == 0, "nonintegral elimination")
    return q


def nearest(num, den):
    check(den > 0, "denominator")
    q, r = divmod(num, den)
    return q+int(2*r > den or (2*r == den and q % 2))


def solve(system, width):
    """Fraction-free elimination with an integer solution scaled by the determinant."""
    m = [row.copy() for row in system]
    d = len(m)
    check(d > 0 and width > 0 and all(len(row) == d+width for row in m), "system shape")
    for i in range(d):
        m[i][i] += 4
    prior = 1
    for k in range(d-1):
        head = m[k]
        pivot = head[k]
        check(pivot > 0, "pivot")
        for i in range(k+1, d):
            row = m[i]
            a = row[k]
            for j in range(k+1, d+width):
                row[j] = exact(pivot*row[j]-a*head[j], prior)
            row[k] = 0
        prior = pivot
    det = m[-1][d-1]
    check(det > 0, "determinant")
    numerators = [[0]*width for i in range(d)]
    for i in reversed(range(d)):
        for j in range(width):
            t = det*m[i][d+j]-sum(m[i][k]*numerators[k][j] for k in range(i+1, d))
            numerators[i][j] = exact(t, m[i][i])
    for i, row in enumerate(system):
        for j in range(width):
            v = 4*numerators[i][j]+sum(row[k]*numerators[k][j] for k in range(d))
            check(v == det*row[d+j], "exact stationarity")
    rounded = [nearest(Q*a, det) for row in numerators for a in row]
    check(all(abs(x) <= 8*Q for x in rounded), "Q24 range")
    raw = struct.pack("<%di" % len(rounded), *rounded)
    return dict(model=encode(raw), determinant_bits=det.bit_length(),
                numerator_id=identifier(numerators), exact=True)


def compute(payload):
    check(payload["version"] == VERSION and payload["role"] in range(4), "identity")
    role, mode = payload["role"], payload["mode"]
    result = {}
    if mode == "summarize":
        check(set(payload["rows"]) == set(DOMAINS), "domains")
        for label, c in DOMAINS.items():
            raw = decode(payload["rows"][label], 9*65535)
            result[label] = dict(source=role, n=len(raw)//9, stats=frame(moments(raw, c), c))
    else:
        check(mode == "aggregate", "mode")
        for task in payload["tasks"]:
            held, drop, label = task["held"], task["drop"], task["domain"]
            c = DOMAINS[label]
            subset = sorted(set(range(4))-{held})
            check(len(subset) == 3 and role in subset and drop in subset and
                  [r["source"] for r in task["parts"]] == subset, "membership")
            items = [unpack(v, c) for v in task["parts"]]
            merged = plus(plus(*items[:2]), items[2])
            reduced = plus(merged, items[subset.index(drop)], -1)
            check(reduced == plus(*[v for i, v in zip(subset, items) if i != drop]), "withdrawal")
            key = label+"_"+str(held)
            check(key not in result, "duplicate")
            result[key] = dict(full=solve(merged, c), removed=solve(reduced, c),
                               n=merged[-1][D-1], retained=reduced[-1][D-1], drop=drop)
    return result


def execute(encoded):
    request = json.loads(b64decode(encoded, validate=True))
    start = process_time_ns()
    answer = compute(request)
    cpu = process_time_ns()-start
    return json.dumps(dict(input=identifier(request), role=request["role"], data=answer,
                           cpu_ns=cpu), sort_keys=True, separators=(",", ":"))
