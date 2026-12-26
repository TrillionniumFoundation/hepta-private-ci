"""Policy diagnostics on complete actual trees. No context-level exports."""
from collections import Counter
from itertools import product
from math import exp, fsum, log
from statistics import fmean
from pathlib import Path
import argparse
import json

from saved import charge, check, old_trees, new_trees
from test_bridge import oracle, run

TRAIN = tuple(range(8, 16))
EVAL = tuple(range(8))
SCHEDULES = tuple(p for n in range(3) for p in product(range(4), repeat=n))
COST = [float(charge(i)) for i in range(73)]


def schedule(actions):
    nodes = [0]
    for a in actions:
        nodes = [8*i+1+2*a+s for i in nodes for s in (0, 1)]
    return {i: 1/len(nodes) for i in nodes}


def plan(rows, case, price=1., floor=False, fixed=None):
    """Maximize CE over all deterministic decisions or count16 with full support."""
    val = [exp(price*COST[i]-float(r["gross"][case])) for i, r in enumerate(rows)]
    nodes = {}
    for i in reversed(range(9)):
        alts = [val[i]] + [(val[8*i+2*m+1]+val[8*i+2*m+2])/2 for m in range(4)]
        best = min(range(5), key=alts.__getitem__) if fixed is None else fixed
        p = [(int(j == best)*(11 if floor else 1)+int(floor))/(16 if floor else 1)
             for j in range(5)]
        val[i] = fsum(a*b for a, b in zip(p, alts))
        nodes[i] = p
    mass = {0: 1.}
    for i in range(9):
        x = mass[i]
        mass[i] = x*nodes[i][0]
        for j in range(8):
            mass[8*i+j+1] = x*nodes[i][1+j//2]/2
    return -log(val[0]), {i: p for i, p in mass.items() if p}, nodes[0][0]


def cutoff(rows, case):
    # At price 32 every nonempty path loses at least 1.5 units relative to Emit.
    a, b = 0., 32.
    for _ in range(46):
        mid = (a+b)/2
        if plan(rows, case, mid)[2]:
            b = mid
        else:
            a = mid
    return b


def law(rows):
    return {i: r["mass"]/1024 for i, r in enumerate(rows)}


def measure(rows, case, mass):
    check(min(mass.values()) >= 0 and fsum(mass.values()) == 1, "law")
    def ev(func):
        return fsum(p*func(i, rows[i]) for i, p in mass.items())
    z = ev(lambda i, r: exp(COST[i]-float(r["gross"][case])))
    return dict(ce=-log(z), gross=ev(lambda i, r: float(r["gross"][case])),
                fee=ev(lambda i, r: COST[i]), valid=ev(lambda i, r: r["valid"]),
                nonempty=ev(lambda i, r: r["text"]), stop=mass.get(0, 0.),
                **{name: ev(lambda i, r: float(r["q"][j]))
                   for j, name in enumerate(("text", "image", "audio", "video"))})


def pooled(xs):
    return -log(fmean(exp(-x["ce"]) for x in xs))


def summary(xs):
    return dict(pooled=pooled(xs), **{n: fmean(x[n] for x in xs) for n in xs[0]})


def paired(a, b):
    d = [y["ce"]-x["ce"] for x, y in zip(a, b, strict=True)]
    loo = [pooled(b[:i]+b[i+1:])-pooled(a[:i]+a[i+1:]) for i in range(len(a))]
    aa, bb = summary(a), summary(b)
    diff = {k: bb[k]-aa[k] for k in aa}
    gates = dict(conditional=diff["ce"] >= 1e-6, pooled=diff["pooled"] > 0,
                 gross=diff["gross"] >= 0, valid=bb["valid"] == 1, nonempty=bb["nonempty"] == 1,
                 **{k: diff[k] >= 0 for k in ("text", "image", "audio", "video")})
    return dict(delta=diff, wins=sum(v>0 for v in d), ties=d.count(0), range=[min(d), max(d)],
                loo_pooled_range=[min(loo), max(loo)], checks=gates, passed=all(gates.values()))


def test_policy(rows, refs, binary):
    predicted = [-log(fmean(exp(-float(r["gross"][t])) for t in refs)) for r in rows]
    want, paths = oracle(predicted)
    value, units, actual = run(binary, [(r["key"], p, r["cache"]) for r, p in zip(rows, predicted)])
    error = abs(value-want)
    check(actual == paths and error <= 2e-14 and units == 216, "native parity")
    return {i: n/4 for i, n in Counter(paths).items()}, error


def study(data, cases, binary):
    out = {}
    actual = {a: [measure(t[i], i, law(t[i])) for i in cases] for a, t in data.items()}
    out["actual"] = {k: summary(v) for k, v in actual.items()}
    out["update"] = paired(actual["00"], actual["11"])
    if len(actual) == 4:
        def block(k):
            a, b, c, d = [out["actual"][arm][k] for arm in ("00", "01", "10", "11")]
            return dict(actor=((b-a)+(d-c))/2, generator=((c-a)+(d-b))/2,
                        interaction=d-b-c+a, actor_before=b-a, actor_after=d-c)
        out["effects"] = {k: block(k) for k in out["actual"]["00"]}
    for arm in ("00", "11"):
        trees = data[arm]
        def static(s, ix):
            return [measure(trees[i], i, schedule(s)) for i in ix]
        best = max(SCHEDULES, key=lambda s: pooled(static(s, TRAIN)))
        emit = static((), cases)
        obs = {"emit": emit, "train_selected": static(best, cases),
               "native_train_prior": [], "target_oracle": [], "floor_oracle": [], "stop12": []}
        frontiers, error, gaps = [], 0., []
        for i in cases:
            rows = trees[i]
            frontiers.append(cutoff(rows, i))
            p, err = test_policy(rows, [j for j in TRAIN if i != j], binary)
            error = max(error, err)
            obs["native_train_prior"].append(measure(rows, i, p))
            for key, floor, fixed in [("target_oracle", False, None), ("floor_oracle", True, None),
                                      ("stop12", True, 0)]:
                v, mass, _ = plan(rows, i, floor=floor, fixed=fixed)
                rec = measure(rows, i, mass)
                check(abs(v-rec["ce"]) < 1e-13, "Bellman identity")
                obs[key].append(rec)
            check(obs["floor_oracle"][-1]["ce"]+1e-13 >= measure(rows, i, law(rows))["ce"],
                  "floor upper bound")
            gaps.append(max(float(r["gross"][i]-rows[0]["gross"][i]) - (COST[j]-COST[0])
                            for j, r in enumerate(rows) if j))
        out[arm] = dict(best_train_schedule=list(best), native_max_error=error,
                        policies={k: summary(x) for k, x in obs.items()},
                        best_nonemit_leaf_minus_emit=max(gaps),
                        root_price_cutoff=[min(frontiers), fmean(frontiers), max(frontiers)],
                        native_vs_emit=paired(emit, obs["native_train_prior"]),
                        stop12_vs_actual=paired(actual[arm], obs["stop12"]),
                        actual_vs_train_schedule=paired(obs["train_selected"], actual[arm]))
    return out


def analyze(old, current, binary):
    gold = {"00": {}, "11": {}}
    for arm, case, tree in old:
        gold[arm][case] = tree
    results = {}
    if current is not None:
        data = {a: {} for a in ("00", "01", "10", "11")}
        for a, i, t in current:
            check(i not in data[a], "duplicate case")
            data[a][i] = t
        for a, cases in gold.items():
            for i, t in cases.items():
                for r, s in zip(t, data[a][i], strict=True):
                    check(all(r[k] == s[k] for k in ("cache","mass","q","valid","text")), "old parity")
        for a in ("00", "11"):
            for i, t in data[a].items():
                other = a[0]+str(1-int(a[1]))
                check([r["cache"] for r in t] == [r["cache"] for r in data[other][i]], "block")
        results["eval"] = study(data, EVAL, binary)
    else:
        data = gold
    results["train"] = study(data, TRAIN, binary)
    for a, x in [("00", 0.28382115459328755), ("11", 0.2912748883974565)]:
        check(abs(results["train"]["actual"][a]["ce"]-x) < 1e-13, "published train results")
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for key in ("bank", "old", "selected", "binary", "output"):
        ap.add_argument(key, type=Path)
    ap.add_argument("--panel", type=Path)
    ap.add_argument("--index", type=Path)
    args = ap.parse_args()
    current = new_trees(args.bank, args.panel, json.loads(args.index.read_bytes())) if args.panel else None
    result = analyze(old_trees(args.bank, args.old, args.selected), current, args.binary.resolve())
    with args.output.open("x") as f:
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False), file=f)
