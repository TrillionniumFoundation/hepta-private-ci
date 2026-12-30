"""Development only. Source identities and original predicted labels are checked."""
import argparse
import json
from pathlib import Path

import numpy as np

if __package__:
    from . import pen_orbit as orbit
else:
    import pen_orbit as orbit

m = orbit.m
SOURCES = {
    "uji": (1200, "0881b522911b99d9922820289441b50fd3d307f71cd7f9cc70e86872424a5f90",
            "7c2e6478f6175e2646784a9e8d3d2dd399baa19daaf970e272b5ac048a7c99e3"),
    "tes": (3498, "8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015",
            "2d5aaea121e0dc7d4dae4a82607fea9e8aa2af6094e0ff07253c54fbccaf19eb"),
    "tra": (7494, "e2b9eb9f0d0467e2b64a4816a3420edf2b8043447576f4b84337aba44a9f97d3",
            "a648544d0f11a99b40202168cfde53b3b007dec2cf28a8935a8d03e595884689"),
}
WEIGHTS = "52a2b1d69277c4294d9fa5cf639b6baa3195d84ce86c3bde4247b906afa8db7d"


def load(source, path):
    raw = path.read_bytes()
    n, pin, _ = SOURCES[source]
    if m.digest(raw) != pin:
        raise ValueError("wrong source")
    if source=="uji":
        rows = [(p,int(y)) for y,_,_,p in orbit.repair.corpus(raw)[0]]
    else:
        rows = []
        for line in raw.splitlines():
            vals = list(map(int,line.split(b",")))
            rows.append((bytes(vals[:-1]), vals[-1]))
    if (len(rows)!=n or any(len(p)!=16 or max(p)>100 or not 0<=y<=9 for p,y in rows)):
        raise ValueError("packet")
    return [p for p,_ in rows], np.asarray([y for _,y in rows])


def law():
    raw = (orbit.HERE / "pen_orbit_weights.json").read_bytes()
    if m.digest(raw) != WEIGHTS:
        raise ValueError("edit digest")
    obj = json.loads(raw)
    rows, _ = orbit.legacy()
    patches = {}
    for name, saved in obj["treatments"].items():
        binary = bytes.fromhex(saved["rows_hex"])
        if len(binary)!=800 or m.digest(binary)!=saved["sha256"]:
            raise ValueError("row state")
        pairs = [(c,p) for c,_,p,_,_ in orbit.unpack(binary)]
        if pairs != [(r.label,r.center) for r in rows]:
            raise ValueError("centers differ")
        patches[name] = binary
    if len(patches)!=20:
        raise ValueError("treatment count")
    return rows, patches


def run(packets, rows, fields):
    chunks = [m.features(packets[i:i+256]) for i in range(0,len(packets),256)]
    baselines = []
    tables = {key:[] for key in orbit.METRICS}
    for feat in chunks:
        baselines.append(-(m.nearest(feat) @ m.WEIGHT["h"]))
        block = orbit.metric_tables(feat, [r.center for r in rows])
        for key, value in block.items():
            tables[key].append(value)
    base = np.vstack(baselines)
    tables = {k:np.vstack(pieces) for k,pieces in tables.items()}
    scores = {}
    for name, binary in fields.items():
        metric, _, limit = name.split("_")
        scores[name] = orbit.score(base, binary, tables[metric], limit=="margin")
    # Geometric opportunities are measured on the unchanged original HCSN distance.
    ratio = tables["h"]/np.array([r.radius for r in rows])
    return base, scores, ratio


def profile(base, scores, field, target):
    old, new = m.decide(base), m.decide(scores)
    wrong = old!=target
    active = np.any(scores!=base, axis=1)
    chosen = np.arange(len(target)),target
    route = orbit.route_ids(base)
    eligible = np.zeros(len(target), bool)
    for label, gate, _, _, _ in orbit.unpack(field):
        eligible |= (label==target) & ((gate==orbit.ALL)|(gate==route))
    would = (scores[chosen] > base[chosen])
    fixed = wrong & (new==target)
    harmed = ~wrong & (new!=target)
    if not (np.all(~fixed | would) and np.all(~would | eligible)):
        raise ArithmeticError("unexplained correction")
    return dict(correct=int((new==target).sum()), changes=int((old!=new).sum()),
                any_score=int(active.sum()), active_errors=int((wrong & active).sum()),
                eligible_errors=int((wrong & eligible).sum()),
                true_score_raised_errors=int((wrong & would).sum()),
                corrected=int(fixed.sum()), harmed=int(harmed.sum()),
                net=int(fixed.sum()-harmed.sum()), ties=int((new<0).sum()),
                predictions_sha256=m.digest(new.astype("i1").tobytes()))


def cohort(source, path, rows, fields):
    packets, target = load(source,path)
    base, scores, ratio = run(packets, rows, fields)
    old = m.decide(base)
    if m.digest(old.astype("i1").tobytes())!=SOURCES[source][2]:
        raise ValueError("baseline mismatch")
    report = {name:profile(base,v,fields[name],target) for name,v in scores.items()}
    wrong = old!=target
    class_match = np.array([r.label for r in rows])[None,:] == target[:,None]
    min_ratio = np.where(class_match, ratio, np.inf).min(axis=1)
    def summary(a):
        return dict(n=len(a), below_one=int((a<1).sum()),
                    p0_25_50_75_100=np.quantile(a,[0,.25,.5,.75,1]).tolist())
    by_label = np.bincount(target[wrong],minlength=10).tolist()
    return dict(n=len(target), correct_before=int((~wrong).sum()), errors_per_label=by_label,
                ratio_to_nearest_any_on_errors=summary(ratio[wrong].min(1)),
                ratio_to_target_on_eligible_errors=summary(min_ratio[wrong & np.isfinite(min_ratio)]),
                treatments=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in SOURCES:
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    rows, fields = law()
    results = {k:cohort(k,getattr(args,k),rows,fields) for k in SOURCES}
    print(json.dumps(dict(evidence="previously observed development cohorts",
                          focus=orbit.PRIMARY, numpy=np.__version__, weights=WEIGHTS, sources=SOURCES,
                          centers_per_label=np.bincount([r.label for r in rows],minlength=10).tolist(),
                          cohorts=results), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
