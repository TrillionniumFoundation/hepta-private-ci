"""Exact fixed-coefficient readout and optional local differential against the Rust CLI."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import subprocess

ROOT = Path(__file__).resolve().parent
PIN = "32972227651d7a8075b15d3a101569d8a42d8645dae8ad410fd7c1f8471ee09c"
PREFIX = "0f30bdcd96495dd1da2b0a91cc11dec3cf74c902221af023b265d1e0e9f3d113"
S, U, H = 1 << 102, 1 << 48, 1 << 27
C = H * U
SPANS = [(1757336878966648154435781817106, 1, 1, 2),
         (220152716199, 1 << 24, 16, 177781701445853)]
COMMON = 3514673757933278294473054152192


def check(ok, desc):
    if not ok:
        raise ValueError(desc)


def sha(b):
    return sha256(b).hexdigest()


@lru_cache(maxsize=256)
def keep(r, dt):
    """Existing Q102 range reduction and order-20 polynomial via rational arithmetic."""
    check(0 <= r < 2**128 and 0 < dt < 2**64, "rate and elapsed")
    x = F(r*dt, S)
    if x > 64:
        return 0
    n = 0
    while x > F(1, 4):
        x /= 2
        n += 1
    reduced = F(round(x*S), S)
    a = S
    for k in range(20, 0, -1):
        a = round(S - reduced * a / k)
    for _ in range(n):
        a = round(F(a*a, S))
    return a


def exact(x, d, a):
    """Unbounded signed product, no limb logic."""
    check(abs(x) <= C and abs(d) <= H and 0 <= a <= S, "domain")
    raw = F(x*a + (S-a)*U*d, S)
    hidden, value = round(raw), round(raw/U)
    check(hidden == d*U + round(F((x-d*U)*a, S)), "old update")
    check(min(x, d*U) <= hidden <= max(x, d*U) and abs(value) <= H, "hull")
    return hidden, value


def ideal(rate, dt, drive):
    """Alternating bracket of 1 - exp(-x), only for 0 < x < 1."""
    x = F(rate*dt, S)
    check(0 < x < 1, "series bound")
    t = total = x
    for i in range(2, 61):
        t *= -x / i
        total += t
    lo, hi = sorted((drive * total, drive * (total-t*x/61)))
    check(round(lo) == round(hi), "continuous value bracket")
    return round(lo)


def examples():
    spans, adjacent = [], []
    for r, m, cut, end in SPANS:
        for sign in (-1, 1):
            d = m * sign
            mid = exact(0, d, keep(r, cut))[0]
            split = exact(mid, d, keep(r, end-cut))[0]
            a = keep(r, end)
            x, y = exact(0, d, a)
            old, folded = round(F(x, U)), round(F(split, U))
            analytical = ideal(r, end, d)
            check(y == analytical and folded - old == sign, "two observed durations")
            spans.append(dict(rate_q102=r, elapsed_us=end, drive=d, retention=a,
                              hidden=x, incremental_double=folded, anchored_double=old,
                              single=y, analytical=analytical))
    for r in (COMMON, COMMON+1):
        a = keep(r, 1)
        x, y = exact(0, 1, a)
        check((a,x,y) == (S//2,U//2,0), "common coefficient")
        adjacent.append(dict(rate_q102=r, elapsed_us=1, retention=a,
                             hidden=x, single=y, analytical=ideal(r,1,1)))
    check([x["analytical"] for x in adjacent] == [0,1], "separated by true midpoint")
    return spans, adjacent


def stream():
    # Rows originating in the frozen polynomial. Optional baseline runs
    # compare each of these to the unmodified retention + next kernels.
    for r, m, cut, end in SPANS:
        for d in (-m,m):
            mid = exact(0,d,keep(r,cut))[0]
            for x,t in ((0,cut),(mid,end-cut),(0,end)):
                yield "two_spans", x,d,keep(r,t),(r,t)
    for r in (COMMON,COMMON+1):
        yield "adjacent", 0,1,keep(r,1),(r,1)
    rates = (0,1,220152716199, S//7, S//4, S, 64*S, 64*S+1, 2**128-1)
    times = (1,2,3,1000,10**6,86400000000,2**64-1)
    signals = ((0,0),(0,1),(0,-1),(-C,H),(C,-H),(-C+1,H-1),(C-1,-H+1),
               (U//2,1),(-U//2,-1),(1,0),(-1,0),(3281,1<<24))
    for r,t,(x,d) in product(rates,times,signals):
        yield "kernel", x,d,keep(r,t),(r,t)
    # External ties and one-unit changes to their retention coefficients.
    for d in (-H,-9,-3,-2,-1,0,1,2,3,9,H):
        for n in (-7,-3,-1,1,3,7):
            if abs(d+n) > H:
                continue
            for da in (-1,0,1):
                yield "external_ties", (d+n)*U,d,S//2+da,None
    # Full-width, opposite-sign and radix carry combinations.
    b = 1 << 51
    anchors = (-C,-C+1,-b-1,-b,-b+1,-1,0,1,b-1,b,b+1,C-1,C)
    drives = (-H,-H+1,-3,-1,0,1,3,H-1,H)
    coefficients = (0,1,b-1,b,b+1,S//2-1,S//2,S//2+1,S-b-1,S-b,S-1,S)
    for x,d,a in product(anchors,drives,coefficients):
        yield "radix", x,d,a,None


def run(binary, data, expected):
    proc = subprocess.run([str(Path(binary).resolve(strict=True))],
                          input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          check=True, timeout=15)
    check(proc.stdout == expected and not proc.stderr, "complete output bytes")
    return dict(rows=proc.stdout.count(b"\n"), sha256=sha(proc.stdout), exit=proc.returncode)


def describe(data):
    return dict(rows=data.count(b"\n"), bytes=len(data), sha256=sha(data))


def main():
    parser = ArgumentParser()
    parser.add_argument("--run", metavar="DIRECT", help="optional compiled direct_projection.rs")
    parser.add_argument("--old", metavar="RELAXATION", help="optional original relaxation.rs CLI")
    opt = parser.parse_args()
    raw = (ROOT/"direct_projection.rs").read_bytes()
    check(sha(raw) == PIN and sha(raw.split(b"fn main() {")[0]) == PREFIX, "source")
    groups = {}
    ins, outs, old_ins, old_outs = (bytearray() for _ in range(4))
    for group,x,d,a,origin in stream():
        h,y = exact(x,d,a)
        old = round(F(h,U))
        check(abs(old-y) <= 1, "projection bound")
        c = groups.setdefault(group, Counter())
        c["rows"] += 1
        c["different_q24"] += int(old != y)
        c["hidden_ties"] += int(((x-d*U)*a) % S == S//2)
        c["external_ties"] += int((x*a + (S-a)*U*d) % (S*U) == S*U//2)
        ins += f"{x} {d} {a}\n".encode()
        outs += f"{h} {y}\n".encode()
        if origin is not None:
            r,t = origin
            old_ins += f"{r} {t} {x} {d}\n".encode()
            old_outs += f"{a} {h}\n".encode()
    spans, adjacent = examples()
    result = dict(source_sha256=PIN, prefix_sha256=PREFIX, exact=groups, spans=spans,
                  same_coefficient=adjacent, direct_in=describe(ins), direct_out=describe(outs),
                  old_in=describe(old_ins), old_out=describe(old_outs), observed={})
    if opt.run:
        result["observed"]["direct"] = run(opt.run, bytes(ins), bytes(outs))
    if opt.old:
        result["observed"]["old"] = run(opt.old, bytes(old_ins), bytes(old_outs))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
