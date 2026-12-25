"""Verify and price the identical policies on hidden-target and ordinary feature panels."""
from hashlib import sha256
from pathlib import Path
import json
import os

import numpy as np
import torch

from lombard_source import PEOPLE, GROUPS, CHANNELS, digest, save, check
from late_eval import apply, old, initialize
from late_plans import CUTOFF, Compressed, Signals, first, reconstruct, subset


def mutation(raw):
    code = raw[:,0].astype(int)+256*raw[:,1].astype(int)
    masked = raw.copy()
    # Preserve command and color. Remove every later script token and all three physical targets.
    public = code-code%1000
    masked[:,0] = public%256
    masked[:,1] = public//256
    masked[:,[10,11,16,21]] = 0
    return masked


def collect(folder):
    blocks, strata, receipts = [], [], {}
    for who in PEOPLE:
        d = json.loads((folder/f"loaded-{who}.json").read_bytes())
        path = folder/f"paired-{who}.npz"
        src = ("lombard_extract_float.py" if who in (2,3,4) else "lombard_extract_pcm.py"
               if who in (5,6,7,12) else "lombard_extract.py")
        check(d["source"]==digest(Path(src)) and d["features"]==digest(path), "feature binding")
        check(d["files"]==json.loads((folder/f"source-{who}.json").read_bytes())
              and sorted(d["files"])==sorted(CHANNELS), "release identity")
        check(all(u+v+w==100 for u,v,w in zip(d["names"],d["wrong"],d.get("ambiguous",[0,0,0]),strict=True)),
              "roster")
        check(sum(d["counts"].values())==d["matched"] and d["matched"]<=min(d["names"]), "joins")
        check(d["usable"]==d["counts"]["p"]+d["counts"]["l"], "paired")
        receipts[who] = d
        with np.load(path,allow_pickle=False) as z:
            for cond in ("p","l"):
                both = z[cond]
                check(both.shape==(d["counts"][cond],2,22) and both.dtype==np.uint8 and
                      30<=len(both)<=50, "predeclared threshold")
                for j in (0,1):
                    blocks.append(both[:,j])
                    strata.extend([(who,cond,j)]*len(both))
    index = {k:np.array([i for i,v in enumerate(strata) if v==k]) for k in set(strata)}
    check(len(index)==108, "strata")
    return np.vstack(blocks), index, receipts


def coverage(records):
    group = list(records.values())
    counters = sorted(set().union(*(a["counts"] for a in group)))
    data = dict(talkers=len(group), clusters=len(GROUPS), archives=3*len(group),
                nominal=100*len(group), available=sum(a["usable"] for a in group),
                matching=sum(a["matched"] for a in group), counts={k:sum(a["counts"].get(k,0) for a in group)
                  for k in counters}, minimum=min(min(a["counts"][k] for k in ("p","l")) for a in group),
                source_bytes=sum(r["size"] for v in group for r in v["files"].values()),
                source_hash=sha256(json.dumps(records,sort_keys=True).encode()).hexdigest())
    for k in ("names","wrong","ambiguous"):
        data[k]=np.sum([v.get(k,[0,0,0]) for v in group],axis=0).tolist()
    return data


def common(code,train,raw):
    space = code["Finer"].__init__.__globals__
    original = space["Tree"]
    try:
        space["Tree"] = Compressed
        p = code["Finer"](reconstruct(train,raw),slice(CUTOFF,None),"cpu")
    finally:
        space["Tree"] = original
    p.tariff = code["Tariff"](p,"cpu")
    return p


@torch.no_grad()
def predict(units, raw):
    """Only deliver orders and numerical forecasts. This pass never calls price."""
    left,train,state,right,previous,policies,prior = units
    panels = [common(code,train,raw) for code in (left,right)]
    p = panels[0]
    check(torch.equal(p.features,panels[1].features) and torch.equal(p.command,panels[1].command),
          "public signal")
    s = Signals(p)
    tables = [apply(policies,s,k) for k in ("plans","matched")]+[old.apply(prior,s)]
    missing = tables[0][1]
    check(all(e == missing for x,e in tables),"same holes")
    h = sha256()
    def update(a):
        arr = np.ascontiguousarray(a)
        h.update(str((arr.dtype.str,arr.shape)).encode())
        h.update(memoryview(arr).cast("B"))
    for item in (p.features,p.command,p.scale,p.start,*s.g,*s.r,s.bit):
        update(item)
    for rules,_ in tables:
        for row in rules:
            for k in sorted(row):
                for a in row[k]:
                    update(a)
    terms = 0
    for v,weights in enumerate((state,*previous)):
        panel, code = (p,left) if v==0 else (panels[1],right)
        mask = s.g
        for lo in range(0,24,4):
            net = subset(panel,lo,code["Late" if v==0 else "Buyer"])
            net.load_state_dict({k:u[lo:lo+4] for k,u in weights.items()})
            region = slice(2,None) if v==2 else slice(None)
            for trade in ("on","off") if v==0 else ("on",):
                if v==0:
                    net.stored = net.coarse(panel,True,trade)
                for blind in (True,False):
                    net.blind = blind
                    order,z,physical = net.deliver(panel,True,trade)
                    for t in range(4):
                        idx = (mask if blind else s.r)[t][panel.tree.first]
                        same = first(idx)[idx]
                        for values in (order,z,physical):
                            x = values[region,:,t]
                            check(torch.equal(x,x[:,same]),"prefix measurability")
                            update(x)
                            terms += x.numel()
                net.blind = False
                if v==0:
                    net.stored = None
    return dict(forecast=h.hexdigest(),terms=terms,missing=missing,
                coarse=p.old.width, fine=p.tree.width, rows=len(raw))


def blind():
    from lombard_lock import verify
    verify()
    raw, _, records = collect(Path(os.environ["LOMBARD"]))
    masked = mutation(raw)
    check(not np.array_equal(masked,raw),"mutation")
    receipt = predict(initialize(),masked)
    save(Path("lombard-blind.json"),dict(input=coverage(records), forecasts=receipt,
         sources={k:digest(Path(k)) for k in ("lombard-lock.json","lombard_blind.py")}))
    print(coverage(records),receipt)


if __name__=="__main__":
    blind()
