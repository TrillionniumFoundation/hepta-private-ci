"""Independent exact tests for the native five-read and dyadic gates."""
import ctypes
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BAD = (1 << 64) - 1


def require(ok):
    if not ok:
        raise ValueError("gate mismatch")


def bind(folder, short, name, digest):
    file = folder / (short + "_cells.so")
    require(sha256(file.read_bytes()).hexdigest() == digest)
    gate = getattr(ctypes.CDLL(str(file.resolve())), name)
    gate.argtypes = [ctypes.c_uint64] * 2
    gate.restype = ctypes.c_uint64
    return gate


def prefix(folder):
    gate = bind(folder, "panelprefix", "prefix_gate",
                "6cce5c68689bb5a35c2034f81c8804b047ff60f3496e562edc062ec531e2befb")
    count = [0]*4
    edge = list(range(8)) + [BAD-1, BAD]
    for n, w in product(edge, repeat=2):
        if n > 5 or w > n:
            ref = 3
        else:
            outcomes = {int(w+j >= 4)+1 for j in range(6-n)}
            ref = outcomes.pop() if n>=3 and len(outcomes)==1 else 0
        require(gate(n,w) == ref)
        count[ref] += 1
    trees = events = words = 0
    for first in range(1,32):
        if first.bit_count() < 3:
            continue
        undecided = [x for x in range(32) if not x & ~first and x.bit_count() >= 2]
        choices = [x for x in range(1,32) if not x & first]
        for values in product(choices, repeat=len(undecided) if first.bit_count()==3 else 0):
            policy = dict(zip(undecided, values))
            trees += 1
            for word in range(32):
                words += 1
                mask = first
                for _ in range(3):
                    seen = word & mask
                    n = mask.bit_count()
                    votes = seen.bit_count()
                    status = gate(n, votes)
                    events += 1
                    outcomes = {int(votes+x >= 4)+1 for x in range(6-n)}
                    if len(outcomes)==1:
                        require(status==outcomes.pop()==int(word.bit_count()>=4)+1)
                        break
                    require(status==0 and n<5)
                    more = policy[seen] if n==3 else 31 ^ mask
                    require(more and not (more & mask))
                    mask |= more
                else:
                    raise ValueError("unresolved panel")
    require((trees,words,events)==(816,26112,43432))
    return dict(boundary=count, policies=trees, panels=words, invocations=events)


def dyadic(folder):
    gate = bind(folder, "dyadicgate", "dyadic_exclude",
                "e0cd779244707f392c5f4f7ca08b055df55aa0482da5e7f0d44ecd892ea0188d")
    cap, eps = 1 << 60, 10**6
    def ref(a,b):
        if max(a,b)>cap:
            return BAD
        return int(max(-(-a//(1<<j)) - b//(1<<(2*j)) for j in range(28)) < eps)
    edge = [0,1,2,3,4,eps-1,eps,eps+1,cap-1,cap,cap+1,BAD]
    cases = set(product(edge,repeat=2))
    for j in range(28):
        for b in edge + [1<<i for i in range(61)]:
            boundary = (1<<j) * (eps-1 + b//(1<<(2*j)))
            cases.update((boundary+d,b) for d in (-1,0,1) if 0<=boundary+d<=cap)
    counts = [0]*3
    for a,b in sorted(cases):
        observed = gate(a,b)
        require(observed == ref(a,b))
        counts[observed if observed<2 else 2] += 1
    report = json.loads((HERE/"dyadic_stop.json").read_bytes())
    current = [0,0]
    for family in report["families"]:
        for row in family["jobs"]:
            job = dict(zip(report["fields"],row,strict=True))
            a,b = job["linear"],job["quadratic"]
            y = gate(a,b)
            require(y == ref(a,b) == job["rounding"])
            current[y] += 1
    return dict(boundaries=counts, archived=current)


if __name__ == "__main__":
    native = Path(sys.argv[1])
    print(json.dumps(dict(prefix=prefix(native), dyadic=dyadic(native)), sort_keys=True, separators=(",",":")))
