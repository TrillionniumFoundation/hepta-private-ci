"""Read-only cross-check by uniform atoms and one-coordinate policy changes."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

MANIFEST = "15b38522e603bfff192c2d20368791a3887ae455188fde52d34f74a1f096bad1"


def check(condition, what):
    if not condition:
        raise ValueError(what)


def qualification(folder):
    index = (Path(folder)/"MANIFEST.json").read_bytes()
    check(sha256(index).hexdigest() == MANIFEST, "manifest")
    for row in json.loads(index)["files"]:
        payload = (Path(folder)/row["path"]).read_bytes()
        check(len(payload) == row["bytes"] and sha256(payload).hexdigest() == row["sha256"],
              "file mismatch")
    return json.loads((Path(folder)/"EXACT_QUALIFICATION.json").read_bytes())


def atoms(policy):
    root = policy[0]
    if len(policy) == 2:
        x = (0, (1, -1, 0)[policy[1]], Q(1, 4))[root]
        return [x]*40, 1 + (root == 1)
    if root == 0:
        return [1]*38 + [-2]*2, 1
    first = [1]*15 + [-1]*5 if policy[1] else [0]*20
    return first + [Q(1 if policy[2] else -1, 2)]*20, 2


def score(y, calls, eta=None):
    check(len(y) > 0 and not len(y) % 20, "tail atom count")
    k = len(y)//20
    y = sorted(y)
    if eta is None:
        eta = -y[k]
    base = Q(sum(y), len(y)) - Q(calls, 100)
    j = base + Q(sum(y[:k]), 4*k)
    f = base - Q(eta, 4) - Q(5*sum(max(0, -v-eta) for v in y), len(y))
    check(f <= j, "support")
    return j, f, eta


def changes(a, b):
    before, fixed, eta = score(*atoms(a))
    check(before == fixed, "parent threshold")
    pieces = []
    for i in range(1, len(a)+1):
        after, value, _ = score(*atoms(b[:i] + a[i:]), eta)
        pieces.append(value-fixed)
        fixed = value
    check(after-before >= sum(pieces), "lower bound")
    return before, after, pieces


def count(width, radix):
    policies = list(product(range(radix), repeat=width))
    safe = strict = missed = compensated = 0
    for a, b in product(policies, repeat=2):
        before, after, parts = changes(a, b)
        if min(parts) >= 0:
            safe += 1
            strict += sum(parts) > 0
        if after > before and sum(parts) <= 0:
            missed += 1
        if min(parts) < 0 and sum(parts) > 0:
            compensated += 1
    return (dict(policy_pairs=len(policies)**2, safe_pairs=safe, strict_safe_pairs=strict),
            dict(improved_with_nonpositive_support_change=missed,
                 positive_support_with_negative_term=compensated))


def mixture(i, n):
    check(0 <= i <= n and n > 0, "mixture")
    common = [1]*(20*n - 2*i)
    return [-3]*i + [0]*i + common, [-2]*(2*i) + common


def change_formula(t):
    return -3*t/10 if 2*t <= 1 else (7*t-5)/10


def report(src):
    totals, limits = zip(count(2, 3), count(3, 2))
    check(list(totals) == src["exhaustive"], "policy counts")
    old, new, parts = changes((0, 0), (1, 1))
    oc = src["old_occupancy_counterexample"]
    check([old, new, *parts] == [Q(v["exact"]) for v in (
          oc["before"]["J"], oc["after"]["J"], oc["advantages"]["0"], oc["advantages"]["1"])],
          "unvisited action")
    pooled = src["per_world_eta_counterexample"]
    gains = []
    for i, eta in [(1, 2), (0, -1)]:
        a, b = mixture(i, 1)
        j, f, _ = score(a, 1, eta)
        check(j == f, "local threshold")
        gains.append(score(b, 1, eta)[1]-f)
    check(gains == [Q(r["exact"]) for r in pooled["individual_support_gains"]], "world gains")
    grid = []
    for i in range(141):
        a, b = mixture(i, 140)
        x, y = score(a, 1), score(b, 1)
        check(x[0] == x[1] and y[0] == y[1], "pooled threshold")
        if i == 70:
            check([x[0], y[0], x[2]] == [Q(r["exact"]) for r in (
                  pooled["pooled_before"]["J"], pooled["pooled_after"]["J"], pooled["pooled_eta"])],
                  "half mixture")
        check(y[0]-x[0] == change_formula(Q(i, 140)), "piecewise")
        grid.append((y[0]-x[0], Q(i, 140)))
    fees = []
    for c in (0, Q(1, 2)):
        stop = score([-c]*20, 1, Q(1, 2))[1]
        cont = score([1-c]*16 + [-1-c]*4, 2, Q(1, 2))[1]
        fees.append(cont-stop)
    check(fees == [Q(r["continue_advantage"]["exact"]) for r in src["fee_alias"]["rows"]], "fees")
    vectors = [v for v in product(range(-1, 3), repeat=4) if v[0] < v[1] >= v[2]]
    check(len(vectors) == src["safe_envelope_ties"]["qualified_score_vectors"]
          and {v.index(max(v)) for v in vectors} == {1, 3}, "ties")
    return dict(manifest_sha256=MANIFEST, pairs=totals, limitations=limits, fee_gains=fees,
                unvisited=[old, new, parts], score_vectors=len(vectors), local_gains=gains,
                mixture=dict(points=len(grid), minimum_change=min(grid)[0], weight=min(grid)[1],
                             zero_weights=[t for v,t in grid if v == 0],
                             negative=sum(v < 0 for v,t in grid)))


if __name__ == "__main__":
    print(json.dumps(report(qualification(sys.argv[1])), indent=2, default=str, sort_keys=True))
