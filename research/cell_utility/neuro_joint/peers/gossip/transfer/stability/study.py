"""No new training decision. Diagnostics on previously exposed, matched tasks."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from ..selector import check
from .replay import DOMAINS, LAYOUTS, SEEDS, reconstruct
from .risks import GRID, LIMIT, bounds, grid_decision, minimize, reference, risk


DRAWS = 4000
ARCHIVE = Path(__file__).resolve().parent.parent / "local_gate" / "results.json"
PIN = "0625cc7a4735cbc960c7198f4ff084afe716987bf7b8751bbb0d8f3a1e3579fa"


def original_check(curves, hits, archive):
    keys = list(curves)
    original, grid = [], []
    for key in keys:
        name,d,g = key.split(".")
        output = archive["regimes"][name]["domains"][d][g]
        c = curves[key].mean(axis=(0,1,2))
        h = hits[key].mean(axis=(0,1))
        row = output["curve"]
        original.extend(c - [row["refit"],row["a"],row["g"]])
        for j, method in enumerate(("refit","quarter","half","three_quarters","pure")):
            metric = output["metrics"]["ward_"+method]
            grid.extend([risk(c,j/4)-metric["brier"], h[250*j]-metric["hit"]])
    error = max(float(np.max(np.abs(xs))) for xs in (original,grid))
    check(error < 1e-12, "components disagree with original data")
    return error


def draws(n, rng):
    choices = rng.integers(0,n,(DRAWS,n))
    out = np.zeros((DRAWS,n))
    np.add.at(out,(np.arange(DRAWS)[:,None],choices),1/n)
    return out


def batches(curves):
    # Use a single task draw matrix for every stratum in the same domain.
    keys = list(curves)
    seed_count = len(SEEDS)
    means = {k:v.mean(axis=(0,1)) for k,v in curves.items()}
    n = {d: next(len(q) for k,q in means.items() if k.split(".")[1] == d) for d in DOMAINS}
    dropped = []
    for domain,count in n.items():
        blocks = []
        for key,row in means.items():
            if key.split(".")[1] == domain:
                check(len(row) == count, "shared score tasks")
                leave = (row.sum(axis=0)-row)/(count-1)
            else:
                leave = np.broadcast_to(row.mean(axis=0),(count,3))
            blocks.append(leave)
        dropped.append(np.stack(blocks,axis=1))
    assignments = np.stack([x.mean(axis=(1,2)) for x in curves.values()],axis=1)
    layouts = np.stack([x.mean(axis=(0,2)) for x in curves.values()],axis=1)
    cases = np.stack([x.mean(axis=2) for x in curves.values()],axis=2)
    rng = np.random.default_rng(2412267)
    resample = {d:draws(count,rng) for d,count in n.items()}
    repeats = draws(seed_count,np.random.default_rng(2412434))
    tasks, both = [], []
    for key in keys:
        weights = resample[key.split(".")[1]]
        tasks.append(weights @ means[key])
        avg = curves[key].mean(axis=1)
        both.append(np.einsum("cs,ct,stj->cj", repeats,weights,avg,optimize=True))
    return dict(original=assignments.mean(axis=0,keepdims=True),
                delete_task=np.concatenate(dropped),
                delete_assignment=(assignments.sum(axis=0)-assignments)/(seed_count-1),
                delete_layout=(layouts.sum(axis=0)-layouts)/(LAYOUTS-1),
                assignments=assignments,layouts=layouts,deployments=cases.reshape(-1,len(keys),3),
                resample_tasks=np.stack(tasks,axis=1),resample_both=np.stack(both,axis=1))


def distribution(values):
    lo, q1, mid, q3, hi = np.quantile(values,[0.,.025,.5,.975,1.])
    return dict(minimum=float(lo),q025=float(q1),median=float(mid),q975=float(q3),maximum=float(hi))


def audit(batch, continuous):
    high, w, possible, left, right, _ = minimize(batch,continuous)
    result = dict(count=len(batch), impossible=int((~possible).sum()),
                  fraction_impossible=float(1-possible.mean()), excess=distribution(high),
                  witness=distribution(w), separation=distribution(left-right))
    if len(batch) <= 32:
        result["excesses"] = high.tolist()
    return result


def baseline(batch, keys, continuous, old):
    bound,w,ok,lo,hi,excess = minimize(batch,continuous)
    left,right,margin = bounds(batch,reference(batch,continuous),LIMIT)
    check((margin >= 0).all(), "empty cell")
    diffs = [abs(bound[0]-old["minmax_high"]),abs(w[0]-old["witness"])]
    for j,name in enumerate(keys):
        a,b = old["intervals"][name]
        diffs += [abs(a-left[0,j]),abs(b-right[0,j])]
    check(max(diffs) < 1e-11, "original interval disagreement")
    return dict(minimax=float(bound[0]),witness=float(w[0]),maximum_replay_error=float(max(diffs)),
                possible=bool(ok[0]),largest_lower=float(lo[0]),smallest_upper=float(hi[0]),
                lower_cell=keys[left[0].argmax()],upper_cell=keys[right[0].argmin()],
                binding=[k for k,e in zip(keys,excess[0],strict=True) if abs(e-bound[0]) < 1e-12])


def grid(cases, hits):
    loses, misses = grid_decision(cases,hits)
    good_loss = loses <= LIMIT
    good_hit = misses <= .005
    both = good_loss & good_hit
    examples = []
    for j in range(len(cases)):
        allowed = np.flatnonzero(good_hit[j])
        if len(allowed):
            best = allowed[np.argmin(loses[j,allowed])]
            witness = dict(weight=float(GRID[best]),worst_brier=float(loses[j,best]))
        else:
            witness = None
        examples.append(dict(brier_count=int(good_loss[j].sum()),hit_count=int(good_hit[j].sum()),
                             joint_count=int(both[j].sum()),best_given_hit=witness))
    return dict(cases=len(cases),any_brier=int(good_loss.any(axis=1).sum()),
                any_hit=int(good_hit.any(axis=1).sum()),any_joint=int(both.any(axis=1).sum()),
                details=examples)


def run(repo):
    raw = ARCHIVE.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == PIN, "original pin")
    earlier = json.loads(raw)
    curves, hits, bill = reconstruct(repo)
    original = original_check(curves,hits,earlier)
    series = batches(curves)
    reports = {}
    for name in ("fixed","oracle"):
        continuous = name=="oracle"
        reports[name] = dict(reference=baseline(series["original"],list(curves),continuous,earlier[name]),
                             stress={k:audit(v,continuous) for k,v in series.items() if k!="original"})
    hit = np.stack(list(hits.values()),axis=2).reshape(-1,len(curves),len(GRID))
    return dict(earlier_sha256=PIN,maximum_component_error=original,bytes=bill,
                curves=reports,grid=dict(original=grid(series["original"],hit.mean(axis=0,keepdims=True)),
                                         deployments=grid(series["deployments"],hit)))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
