"""Public numerical projection worker. Standard library only. No persistent state."""
from base64 import b64encode, b64decode
from hashlib import sha256
import json
import struct
from time import process_time_ns

R = 16
WIDTH = {"airline": 14, "retail": 15}
Q = 1 << 24
VERSION = "story-last-public-q14-v1"


def check(condition, name):
    if not condition:
        raise ValueError(name)


def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(v):
    return sha256(canonical(v)).hexdigest()


def encode(a, fmt):
    return b64encode(struct.pack("<%d%s" % (len(a), fmt), *a)).decode("ascii")


def decode(v, fmt, count):
    size = struct.calcsize("<"+fmt)*count
    check(type(v) is str and len(v) == 4*((size+2)//3), "encoded size")
    buf = b64decode(v, validate=True)
    check(len(buf) == size, "decoded size")
    return struct.unpack("<%d%s" % (count, fmt), buf)


def products(raw, width, n):
    d = R + width
    data = decode(raw, "i", n*d)
    check(max(map(abs, data)) < (1 << 24), "magnitude")
    rows = [data[i:i+d] for i in range(0, len(data), d)]
    return [sum(v[i]*v[j] for v in rows) for i in range(R)
            for j in (*range(i+1), *range(R, d))]


def unpack(raw, width, count):
    a = decode(raw, "q", R*(R+1)//2+R*width)
    check(max(map(abs, a)) <= count*(1 << 48), "moment bounds")
    result = [[0]*(R+width) for _ in range(R)]
    pos = 0
    for i in range(R):
        for j in range(i+1):
            result[i][j] = result[j][i] = a[pos]
            pos += 1
        result[i][R:] = a[pos:pos+width]
        pos += width
        check(result[i][i] >= 0, "diagonal")
    return result


def combine(a, b, sign=1):
    return [[x+sign*y for x, y in zip(s, t)] for s, t in zip(a, b)]


def equations(train, n, protect, m):
    trace = sum(train[i][i] for i in range(R))
    check(trace > 0 and m > 0 and n > 0, "nonzero training scale")
    return [[R*m*v+(R*n*protect[i][j] if j < R else 0)+int(i == j)*m*trace
             for j, v in enumerate(row)] for i, row in enumerate(train)]


def exact(a, b):
    q, r = divmod(a, b)
    check(not r, "nonintegral step")
    return q


def nearest(a, b):
    q, r = divmod(a, b)
    return q+int(2*r > b or 2*r == b and q % 2 == 1)


def solve(train, n, z, m):
    original = equations(train, n, z, m)
    mat = [row.copy() for row in original]
    prior = 1
    for k in range(R-1):
        pivot = mat[k][k]
        check(pivot > 0, "positive pivot")
        for i in range(k+1, R):
            multiplier = mat[i][k]
            for j in range(k+1, len(mat[i])):
                mat[i][j] = exact(pivot*mat[i][j]-multiplier*mat[k][j], prior)
            mat[i][k] = 0
        prior = pivot
    det = mat[-1][R-1]
    check(det > 0, "positive determinant")
    width = len(mat[0])-R
    num = [[0]*width for _ in range(R)]
    for i in reversed(range(R)):
        for j in range(width):
            s = sum(mat[i][k]*num[k][j] for k in range(i+1, R))
            num[i][j] = exact(det*mat[i][R+j]-s, mat[i][i])
    for row in original:
        for j in range(width):
            check(sum(row[k]*num[k][j] for k in range(R)) == det*row[R+j], "normal equations")
    flat = [nearest(Q*v, det) for line in num for v in line]
    check(max(map(abs, flat)) < 2**31, "Q24 overflow")
    return dict(n=n, det_bits=det.bit_length(), solution=digest([num, det]), q24=encode(flat, "i"))


def aggregate(entries, held, drop, contract, width, z):
    members = [i for i in range(4) if i != held]
    check(held in range(4) and drop in members, "invalid withdrawal")
    check([e["role"] for e in entries] == members, "wrong source set or duplicate")
    check(all(e["contract"] == contract and e["n"] == 64 for e in entries), "source version")
    a = [unpack(e["moments"], width, 64) for e in entries]
    all_parts = combine(combine(a[0], a[1]), a[2])
    less = combine(all_parts, a[members.index(drop)], -1)
    check(less == combine(*[x for i, x in zip(members, a) if i != drop]), "withdrawal")
    return dict(full=solve(all_parts, 192, z, 345), removed=solve(less, 128, z, 345))


def compute(job):
    role, mode = job["role"], job["mode"]
    check(job["version"] == VERSION and type(role) is int and role in range(4), "version or role")
    check(mode in ("source", "merge") and set(job["domains"]) == set(WIDTH), "mode or domain")
    out = {}
    for name, width in WIDTH.items():
        d = job["domains"][name]
        tag = d["contract"]
        check(isinstance(tag, str) and len(tag) == 64, "contract")
        if mode == "source":
            stats = products(d["rows"], width, 64)
            out[name] = dict(role=role, n=64, contract=tag, moments=encode(stats, "q"))
        else:
            z = unpack(d["protect"], 0, 345)
            check(len(d["jobs"]) == 2, "task count")
            for task in d["jobs"]:
                held = task["held"]
                key = name+"_"+str(held)
                check(role in ((held+1) % 4, (held+2) % 4) and key not in out, "assignment")
                out[key] = aggregate(task["parts"], held, (held+3) % 4, tag, width, z)
    return out


def execute(payload):
    job = json.loads(b64decode(payload, validate=True))
    start = process_time_ns()
    out = compute(job)
    cpu = process_time_ns()-start
    return canonical(dict(role=job["role"], request=digest(job), cpu_ns=cpu, result=out)).decode()
