"""Check a signed rebilling witness against the isolated direct HIA object."""
from hashlib import sha256
from ctypes import CDLL, c_uint32
import json
from itertools import product
from pathlib import Path
import random
import sys

from rebill import CAP, REFUSE, rebill, workload
import prorate
from verify_ewt import read, sha
from verify_spoken import require


def metadata():
    m = read("prorate-build.json")
    first = read("rebill-build.json")
    require(first["source"] == sha("rebill.hia") and first["checks"][-1]["status"] == "unsupported"
            and not first["adopted"] and first["bytes"] is None)
    cases = (json.dumps(prorate.workload(), separators=(",", ":"))+"\n").encode()
    cost = Path("cost.json").read_bytes().replace(b"1260", b"1350")
    require(m["source"] == sha("prorate.hia") and m["workload"] == sha256(cases).hexdigest()
            and m["objective"] == sha("objective.json") and m["cost"] == sha256(cost).hexdigest())
    require(m["backend"] == "hia-direct" and not m["llvm"] and not m["external_assembler"]
            and m["core_admitted"] and not m["adopted"])
    require([x["claim"] for x in m["checks"] if x["status"] == "proved"] ==
            ["core_admission", "encoding_check", "lowering_refinement"])
    return m


class Settle:
    # The unsigned multiplier and the signed settlement each have their own checked image.
    def __init__(self, scale, settle):
        self.scale, self.settle = scale, settle
        self.scales = self.issued = 0

    def __call__(self, base, prior, signed, level, witness):
        if not (0 <= base <= CAP and 0 <= prior <= 2*CAP and 0 <= signed <= 2*CAP
                and 0 <= level <= 4 and 0 <= witness <= CAP):
            return REFUSE
        d = signed-CAP
        positive = d >= 0
        q = self.scale(0, abs(d), min(level, 3))
        self.scales += 1
        if level == 4:
            q = self.scale(q, abs(d), 1)
            self.scales += 1
        require(q <= CAP*4)
        numer = 4*CAP+(q if positive else -q)
        shifted = CAP+(witness if positive else -witness)
        self.issued += 1
        return self.settle(base, prior, numer, shifted)


def bind(path, other):
    from native_quarter import bind as quarter
    m = metadata()
    require(sha(path) == m["shared"] and path.stat().st_size == m["bytes"])
    fn = CDLL(str(path.resolve())).prorate
    fn.argtypes = [c_uint32]*4
    fn.restype = c_uint32
    require(sha(path) == m["shared"])
    return Settle(quarter(other), fn)


def separate(fn):
    count = 0
    for row in prorate.workload()["cases"]:
        require(fn.settle(*row["arguments"]) == row["expected"]["values"][0])
        count += 1
    cap = CAP
    v = (0, 1, cap-1, cap, cap+1, 2*cap-1, 2*cap, 2*cap+1, 2**32-1)
    for args in product(v, v, (*v, 4*cap-1, 4*cap, 4*cap+3, 8*cap-1, 8*cap, 8*cap+1), v):
        require(fn.settle(*args) == prorate.prorate(*args))
        count += 1
    return count


def exercise(fn):
    counts = {"calls":0, "legal":0, "rejected":0, "false_witness":0}
    def test(args, expected=None):
        r = fn(*args)
        require(r == rebill(*args) and (expected is None or r == expected))
        counts["calls"] += 1
        counts["legal" if r != REFUSE else "rejected"] += 1
    for row in workload()["cases"]:
        test(row["arguments"], row["expected"]["values"][0])
    words = (0, 1, CAP-1, CAP, CAP+1, 2*CAP-1, 2*CAP, 2*CAP+1, 2**31, 2**32-1)
    for args in product(words, words, words, (0, 1, 2, 3, 4, 5, 2**32-1), words):
        test(args)
    rng = random.Random(84111)
    for _ in range(20000):
        q = rng.randrange(5)
        prev, d = rng.randint(-CAP, CAP), rng.randint(-CAP, CAP)
        w = abs(d)*q//4
        a = (rng.randint(0, CAP), prev+CAP, d+CAP, q)
        test((*a, w))
        for j in ([w-1] if w else [])+[w+1, w+2**30]:
            test((*a, j), REFUSE)
            counts["false_witness"] += 1
    return counts


if __name__ == "__main__":
    if sys.argv[1:] == ["host"]:
        print("reference", exercise(rebill))
    else:
        path = Path(sys.argv[1])
        m = metadata()
        op = bind(path, Path(sys.argv[2]))
        r = exercise(op)
        r["isolated"] = separate(op)
        require(sha(path) == m["shared"])
        print("native", r)
