"""Exploratory attribution and a distance-decaying bound for flat residuals."""
import argparse
import json
from pathlib import Path

import numpy as np

if __package__:
    from . import pen_orbit_eval as trial
else:
    import pen_orbit_eval as trial

o, m = trial.orbit, trial.m


def scales(anchor_labels, table, rows):
    return np.array([max(1, int(table[anchor_labels==r.label, j].min()))
                     for j,r in enumerate(rows)])


def tap(cost, gain, slope, tau):
    # Integer hyperbolic taper at half strength at the nearest own-class anchor.
    return np.maximum(0, (tau*gain)//(tau+cost) - (cost*slope+o.Q-1)//o.Q)


def update(out, base, routes, cost, packed, tau):
    label, gate, _, gain, slope = next(o.unpack(packed))
    level = tap(cost, gain, slope, tau)
    if gate!=o.ALL:
        level = np.where(routes==gate, level, 0)
    out[:, label] = np.maximum(out[:, label], base[:, label]+level)


def edit(archive, target, base, rows, cost, tau, pair):
    scores = base.copy()
    routes = o.route_ids(base)
    encoded = bytearray()
    fixed, muted = 0, 0
    for j,r in enumerate(rows):
        g = j//8
        start, end = len(m.BASE)+720*g, len(m.BASE)+720*(g+1)
        idx = archive.index((r.label, r.center), start, end)
        label = r.label
        route = int(routes[idx]) if pair else o.ALL
        correct = m.decide(scores[:end]) == target[:end]
        opposite = correct & (target[:end]!=label)
        if pair:
            opposite &= routes[:end]==route
        allowance = scores[:end].max(1)[opposite]-base[:end,label][opposite]-1
        gain = int(max(0, scores[idx].max()-base[idx,label])+256)
        distance = cost[:end,j][opposite]
        upper = (tau[j]*gain)//(tau[j]+distance)
        slope, reject = o.coefficient(distance, allowance, upper, True)
        if reject:
            gain, slope, muted = 0, 0, muted+1
        binary = o.pack(label, route, r.center, gain, slope)
        encoded.extend(binary)
        update(scores, base, routes, cost[:, j], binary, tau[j])
        right = m.decide(scores[:end]) == target[:end]
        if np.any(correct & ~right):
            raise ArithmeticError("protection failure")
        fixed += int((~correct & right).sum())
    if len(encoded)!=800:
        raise ValueError("budget")
    return dict(rows_hex=encoded.hex(), sha256=m.digest(encoded), synthetic_fixed=fixed, muted=muted,
                derived_scale_hash=m.digest(tau.astype("<i8").tobytes()))


def build():
    rows, original = o.legacy()
    episodes = [m.render(g,211237) for g in range(4)]
    if [m.digest(b"".join(bytes([c])+x for c,x in e)) for e in episodes]!=original["episodes"]:
        raise ValueError("generation drift")
    archive = m.initial_anchors()+sum(episodes,[])
    target = np.array([c for c,_ in archive])
    feat = m.features([x for _,x in archive])
    base = -(m.nearest(feat) @ m.WEIGHT["h"])
    tables = o.metric_tables(feat,[r.center for r in rows])
    out = {}
    n = len(m.BASE)
    for metric,table in tables.items():
        tau = scales(target[:n],table[:n],rows)
        for pair in (False, True):
            name = metric+("_pair" if pair else "_all")+"_taper"
            out[name] = edit(archive,target,base,rows,table,tau,pair)
    return out


def evaluate(name, path, old, fields, tapered):
    raw, y = trial.load(name,path)
    feat = m.features(raw)
    base = -(m.nearest(feat) @ m.WEIGHT["h"])
    if m.digest(m.decide(base).astype("i1").tobytes())!=trial.SOURCES[name][2]:
        raise ValueError("wrong baseline")
    routes = o.route_ids(base)
    centers = [r.center for r in old]
    table = o.metric_tables(feat,centers)
    anchors = m.initial_anchors()
    anchor_labels = np.array([c for c,_ in anchors])
    refs = o.metric_tables(m.features([x for _,x in anchors]),centers)
    original = json.loads((o.HERE / "pen_orbit_results.json").read_bytes())["cohorts"][name]["treatments"]
    report = {}
    for tag, frozen in fields.items():
        metric, route, law = tag.split("_")
        if law!="margin":
            continue
        key = metric+"_"+route
        cost = table[metric]
        flat, localized = base.copy(), base.copy()
        for j,row in enumerate(o.unpack(frozen)):
            o.apply(flat if row[-1]==0 else localized,base,routes,cost[:,j],row,True)
        restored = trial.profile(base,np.maximum(flat,localized),frozen,y)
        if restored != original[tag]:
            raise ValueError("full treatment drift")
        tau = scales(anchor_labels,refs[metric],old)
        state = tapered[key+"_taper"]
        binary = bytes.fromhex(state["rows_hex"])
        if (m.digest(binary)!=state["sha256"] or len(binary)!=800 or
            m.digest(tau.astype("<i8").tobytes())!=state["derived_scale_hash"]):
            raise ValueError("taper state")
        result = base.copy()
        for j,row in enumerate(o.unpack(binary)):
            if row[0]!=old[j].label or row[2]!=old[j].center:
                raise ValueError("center drift")
            update(result,base,routes,cost[:,j],o.pack(*row),tau[j])
        report[key] = dict(flat_rows=sum(row[-1]==0 for row in o.unpack(frozen)),
                           flat_only=trial.profile(base,flat,frozen,y),
                           nonflat_only=trial.profile(base,localized,frozen,y),
                           taper=trial.profile(base,result,binary,y))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true")
    parser.add_argument("sources",nargs="*",type=Path)
    args = parser.parse_args()
    if args.build:
        if args.sources:
            raise ValueError("synthetic build has no data path")
        data = build()
    else:
        old, fields = trial.law()
        path = o.HERE / "pen_orbit_taper_weights.json"
        weights = path.read_bytes()
        tapered = json.loads(weights)
        data = dict(weights_sha256=m.digest(weights), evidence="post hoc development only",
                    cohorts={key:evaluate(key,path,old,fields,tapered)
                             for key,path in zip(trial.SOURCES,args.sources,strict=True)})
    print(json.dumps(data,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
