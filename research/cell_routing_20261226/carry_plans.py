"""Independent integer plan reconstruction and optional reconciliation with the long receipt."""
import json
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path

import numpy as np

from carry_host import MAX, arguments, require

PLAN = "ae49418227129bce358f5086a5481a498543a76b"
LEVELS = (1, 2, 3, 12, 24, 255, 65535, MAX)
ARRAY = "0293b29d6c18af2d3768cb755eccd7c08dd899606e759a0f3b2b7f5d161ba485"
PRIOR = "436ede6e401962959af89ee1a4754be6d81161a93e4bb302fa47084219c2aac6"
FULL = "827d67f6322568f2e2db8eb708a8007ed63cabcfd75291f193e87088e7f82fcc"
METHODS = ("floor", "baseline")


def raw(path, pin):
    require(sha256(path.read_bytes()).hexdigest() == pin, path.name)
    return path


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return sha256(encode(value).encode()).hexdigest()


def policies(previous):
    with np.load(raw(previous, PRIOR), allow_pickle=False) as f:
        table = f["q"]
    require(table.shape == (60, 5, 4), "prior table")
    yield from table.tolist()
    rng = np.random.default_rng(2979)
    for _ in range(32):
        def draw(n):
            v = rng.multinomial(n, rng.dirichlet(np.ones(5)))
            return [int(x) for x in v[:4]]
        first = draw(1024)
        yield [[x/1024 for x in row] for row in
               [first, *(draw(1024-sum(first)) for _ in range(4))]]


def repair(p):
    r = [[F(x) for x in row] for row in p]
    remain = 1-sum(r[0])
    require(remain >= 0 and min(map(min, r)) >= 0, "simplex")
    excess = []
    for row in r[1:]:
        total = sum(row)
        delta = max(F(0), total-remain)
        require(delta <= F(1, 5_000_000_000_000), "repair too large")
        excess.append(delta)
        if delta:
            row[:] = [v*remain/total for v in row]
    return r, excess


def down(p, n):
    cells = [[int(x*n) for x in row] for row in p]
    for a, b in zip(p, cells, strict=True):
        require(all(0 <= x*n-count < 1 for x,count in zip(a,b,strict=True)), "floor")
    return cells


def remainder(row, budget):
    scaled = [max(0.0, x)*budget for x in row]
    whole = list(map(int, scaled))
    left = budget-sum(whole)
    require(0 <= left <= 5, "unallocated")
    order = sorted(range(5), key=lambda i: (whole[i]-scaled[i], i))
    for i in order[:left]:
        whole[i] += 1
    return whole[:4]


def alternative(q, n):
    # Preserve left-to-right binary64 operations for the four-vector sums.
    def total(a):
        return a[0]+a[1]+a[2]+a[3]
    reserve = max(0., 1-total(q[0]))
    first = remainder([*q[0], reserve], n)
    result = [first]
    for a in q[1:]:
        row = [*a, max(0., reserve-total(a))]
        result.append(remainder([x/reserve for x in row], n-sum(first))
                      if reserve and n > sum(first) else [0]*4)
    return result


def plans(previous, archive):
    with np.load(raw(archive, ARRAY), allow_pickle=False) as f:
        arrays = {k:f[k] for k in ("canonical", *METHODS)}
    require(arrays["canonical"].shape == (92,5,4) and
            all(arrays[k].shape == (736,5,4) for k in METHODS), "array shapes")
    rows = []
    repairs = []
    for i, p in enumerate(policies(previous)):
        r, excess = repair(p)
        repairs.append([str(x) for x in excess])
        q = [[float(x) for x in line] for line in r]
        require(arrays["canonical"][i].tolist() == q, "canonical")
        for j,n in enumerate(LEVELS):
            row = {"policy":i, "level":j, "units":n, "floor":down(r,n),
                   "baseline":alternative(q,n)}
            for name in METHODS:
                counts = row[name]
                arguments((n,*counts[0]))
                for late in counts[1:]:
                    arguments((n-sum(counts[0]), *late))
                fractions = [[v/n for v in a] for a in counts]
                require(fractions == arrays[name][len(rows)].tolist(), f"{i}:{n}:{name}")
            rows.append(row)
    require(len(rows) == 736, "complete")
    return rows, repairs


def match(report, rows, repairs):
    full = json.loads(raw(report,FULL).read_bytes())
    require(full["all_passed"] and not full["hia_execution_performed"], "prior status")
    for x,y in zip(full["rows"], rows, strict=True):
        require((x["policy_index"],x["units"]) == (y["policy"],y["units"]), "key")
        require(x["counts"] == y["floor"] and x["baseline_counts"] == y["baseline"], "integer rows")
        require(x["carry"] == y["units"]-sum(y["floor"][0]) and
                x["late_remaining"] == [x["carry"]-sum(l) for l in y["floor"][1:]], "balances")
        for a,b in zip(x["representation_repair"], repairs[y["policy"]], strict=True):
            require(F(int(a["numerator"]), int(a["denominator"])) == F(b), "repair")
    return {"full_sha256":FULL, "plans":len(rows), "methods":len(METHODS), "rows":fingerprint(rows),
            "repairs":fingerprint(repairs), "np":np.__version__, "plan":PLAN,
            "script":sha256(Path(__file__).read_bytes()).hexdigest(),
            "corrected_late": sum(x != "0" for v in repairs for x in v)}


if __name__ == "__main__":
    import sys
    prior, source, report = map(Path, sys.argv[1:])
    print(encode(match(report,*plans(prior,source))))
