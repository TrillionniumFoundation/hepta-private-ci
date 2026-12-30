"""Post hoc decomposition. Preserve every model, threshold and archive."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import math
from statistics import median
import struct
import sys

sys.dont_write_bytecode = True
from replay import (ARMS, HERE, MAIN, OCTOBER, PANEL, REFERENCE, alarm, alternate, avg,
                    check_october, digest, forward, gaps, item, nll, pinned, retention, survival)

PAIRS = dict(order=(MAIN, "update_joint"), symbols=(MAIN, "update_joint"),
             watermark=("watermark_creation_joint", MAIN), hour=("hour_creation_joint", MAIN),
             baseline=(MAIN, REFERENCE), theta=(MAIN, "creation_theta"))
CLASSES = dict(order=("same", "permuted", "different_set"), symbols=("same_bits", "different_bits"),
               watermark=("same", "refilled", "short", "empty"),
               hour=("same", "refilled", "short", "empty"), baseline=("all",), theta=("all",))


def history(records, now):
    rows = sorted((r for r in records if r.update < now), key=lambda x:(x.update, x.ident))
    kept = [x for x in rows if all(y.creation <= x.creation for y in rows if y.update < x.update)]
    recent = [r for r in rows if r.update-r.creation <= 3600]
    def by_creation(items):
        return sorted(items, key=lambda x:(x.creation, x.ident))[-8:]
    return dict(update=rows[-8:], creation=by_creation(rows), hour_update=recent[-8:],
                hour_creation=by_creation(recent), watermark_update=kept[-8:],
                watermark_creation=by_creation(kept))


def category(ctx, policy):
    a, b = ctx["creation"], ctx["update"]
    if policy == "order":
        return "same" if a == b else ("permuted" if set(a) == set(b) else "different_set")
    if policy == "symbols":
        return "same_bits" if [r.y for r in a] == [r.y for r in b] else "different_bits"
    if policy in ("watermark", "hour"):
        c = ctx[policy+"_creation"]
        return "same" if c == a else ("refilled" if len(c) == 8 else ("short" if c else "empty"))
    return "all"


def sensitivity(diffs):
    # A fixed-size deletion has largest residual sum when the smallest deltas are removed.
    sign = 1 if avg(diffs) < 0 else -1
    ranked = sorted(v*sign for v in diffs)
    need = next((n for n in range(1, len(diffs)) if sum(ranked[n:]) >= 0), None)
    return dict(number_of_groups=len(diffs), median=median(diffs), mean=avg(diffs),
                min_deletions_to_remove_strict_sign=need,
                leave_two_range=[avg(sorted(diffs)[:-2]), avg(sorted(diffs)[2:])])


def evaluate(rows, prior):
    repositories = [r for r in rows if r["targets"]]
    result = {k:{a:dict(n=0, failures=0, contribution=0., nll_contribution=0., delta_cost1=0,
                        delta_cost5=0) for a in CLASSES[k]} for k in PAIRS}
    by_group = {k:[] for k in PAIRS}
    analytic = []
    cases = Counter()
    worst = dict(error=0.)
    h_gap = dict(error=0.)
    stream_hash = hashlib.sha256()
    for repo in repositories:
        records = [item(x) for x in repo["history"]+repo["targets"]]
        m = len(repo["targets"])
        sums = Counter()
        analytical = []
        for raw in repo["targets"]:
            r = item(raw)
            ctx = history(records, r.creation)
            p = {key+"_"+arm:forward(ctx[key], r.creation, key.rsplit("_", 1)[-1], arm)
                 for key, arms in ARMS.items() for arm in arms}
            stream_hash.update(struct.pack(">Q", r.ident))
            for name in sorted(p):
                stream_hash.update(struct.pack(">d", p[name]))
            q = alternate(ctx["creation"], r.creation, "creation", "hcsn")
            err = abs(p["creation_hcsn"]-q)
            analytical.append((q-r.y)**2)
            cases["prediction_difference_over_1e-10"] += int(err > 1e-10)
            if err > worst["error"]:
                worst = dict(error=err, state_path=p["creation_hcsn"], analytic_path=q)
            for v in gaps(ctx["creation"], r.creation, "creation"):
                if v is None:
                    continue
                r0, r1 = [retention("hcsn", v, b) for b in (False, True)]
                cases["hcsn_gaps"] += 1
                cases["retention_difference_over_1e-8"] += int(abs(r0-r1) > 1e-8)
                if abs(r0-r1) > h_gap["error"]:
                    h_gap = dict(error=abs(r0-r1), normalized_gap=v,
                                 state_survival=survival(v, False)["hcsn"],
                                 exact_survival=survival(v, True)["hcsn"],
                                 state_retention=r0, exact_retention=r1)
            for k, (a, b) in PAIRS.items():
                dest = result[k][category(ctx, k)]
                delta = (p[a]-r.y)**2-(p[b]-r.y)**2
                sums[k] += delta/m
                dest["contribution"] += delta/(m*len(repositories))
                dest["nll_contribution"] += (nll(p[a], r.y)-nll(p[b], r.y))/prior["queries"]
                dest["n"] += 1
                dest["failures"] += 1-r.y
                for c in (1, 5):
                    dest["delta_cost"+str(c)] += int((alarm(p[a], c)-alarm(p[b], c))*(1 if r.y else -c))
        for k in PAIRS:
            by_group[k].append(sums[k])
        analytic.append(avg(analytical))
    assert stream_hash.hexdigest() == prior["forecast_sha256"]
    for k, (a, b) in PAIRS.items():
        parts = list(result[k].values())
        assert sum(z["n"] for z in parts) == prior["queries"]
        ref = prior["comparisons"][a+"_vs_"+b]
        assert abs(sum(z["contribution"] for z in parts)-ref["brier_delta"]) < 1e-14
        assert abs(sum(z["nll_contribution"] for z in parts)-ref["nll_delta"]) < 1e-14
        for c in ("cost1", "cost5"):
            assert sum(z["delta_"+c] for z in parts) == ref[c]["delta"]
    return dict(attribution=result, sensitivity={k:sensitivity(v) for k, v in by_group.items()},
                hcsn_only=dict(worst_gap=h_gap, worst_prediction=worst, counts=dict(cases),
                               analytic_brier=avg(analytic), original_brier=prior["metrics"]["creation_hcsn"]["brier"]),
                prediction_match=stream_hash.hexdigest())


def run(source):
    first = json.loads((HERE/"RESULTS.json").read_bytes())
    pinned(HERE/"replay.py", first["sha256"]["script"])
    pinned(HERE.parent/"OCTOBER_PANEL.json", OCTOBER)
    return dict(scope="Post hoc decomposition, unchanged predictions",
                original=evaluate(json.loads(pinned(source/"INPUT.json", PANEL)), first["original"]),
                october=evaluate(check_october.read_data(HERE.parent/"OCTOBER_PANEL.json"), first["october"]),
                sha256={p.name:digest(p.read_bytes()) for p in
                        [HERE/"AUDIT_PROTOCOL_ZH.md", HERE/"RESULTS.json", HERE/"audit.py"]})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
