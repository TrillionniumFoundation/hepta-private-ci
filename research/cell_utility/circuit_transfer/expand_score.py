"""Check new tool names exactly. Never use the true action or an expanded vocabulary as an input."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import expand_fit as e
from expand_fit import st,td,modes,t,require

CONTROLS = ("old","reply","frequent","plain","permuted","declared","history","forced")
DETAIL = ("old","declared","history","forced")
GROUPS = ("own","other","mixed")
FIELDS = ("balanced","hits","out_hits","out_known","false_tool","missed","changed","lost","fixed","invoked")


def catalog(tele,wf,folder):
    base = json.loads((modes.HERE/"tele_sources.json").read_bytes())["objects"]
    plain = [{"name":m["name"],"size":m["bytes"],"sha":m["git_blob"]} for m in (base[1],base[3])]
    work = json.loads((modes.HERE/"workflow_sources.json").read_bytes())["files"]
    index = modes.sources()
    for kind in modes.DOMAINS:
        p = tele if kind=="ordinary" else wf
        yield kind+"_default",p,plain if kind=="ordinary" else work,False
        for mode in modes.MODES:
            yield kind+"_"+mode,folder,[index[kind,mode,n] for n in e.TARGETS],mode.startswith("no-user")


def task_weights(study,rows):
    names = sorted({r.source for r in rows})
    count = {k:i for i,k in enumerate(names)}
    cluster = defaultdict(list)
    for name in names:
        cluster[study.cluster[name]].append(count[name])
    index = np.array([count[r.source] for r in rows])
    support = np.bincount(index)
    weights = [None]*len(names)
    for slots in cluster.values():
        for j in slots:
            weights[j] = F(1,len(cluster)*len(slots)*int(support[j]))
    require(sum(w*int(c) for w,c in zip(weights,support))==1,"task weights")
    def metric(ok):
        hits = np.bincount(index[ok],minlength=len(support))
        return sum((int(n)*w for n,w in zip(hits,weights)),F())
    return metric


def average(records):
    require(records,"nonempty mean")
    return {k:sum((x[k] for x in records),F())/len(records) for k in records[0]}


def fit_out(x,weights):
    require(x.shape[1]==weights.shape[0] and weights.dtype==np.int64 and
            np.abs(weights).max()<=8*t.prefix.Q and x.shape[1]<=193 and np.abs(x).max()<=1,"exact dot")
    # Each integer partial sum is at most 193 * 8 * 2^24, exactly representable in binary64.
    pred = (x.astype(float)@weights.astype(float)).argmax(1)
    small = slice(None,None,79)
    require(np.array_equal(pred[small],(x[small]@weights).argmax(1)),"integer reference")
    return pred


def measure(pred,y,old,known,route,metric):
    ok = pred==y
    outside = y>=len(e.ORIGINAL)
    base = old==y
    return dict(balanced=metric(ok),hits=int(ok.sum()),out_hits=int((ok&outside).sum()),
                out_known=int((known&outside).sum()),false_tool=int(((y==0)&(pred>0)).sum()),
                missed=int(((y>0)&(pred==0)).sum()),changed=int((old!=pred).sum()),
                lost=int((base&~ok).sum()),fixed=int((~base&ok).sum()),invoked=int(route.sum()))


def one(study,events,old_bank,models,topic,target,active):
    rows = [r.step for r in events]
    x = e.matrix(events)
    x,inv = np.unique(x,axis=0,return_inverse=True)
    old = st.decisions(rows,old_bank[target+"/any/plain"])
    metric = task_weights(study,rows)
    previous = np.array([bool(r.novel_seen) for r in events])
    on = np.ones(len(old),bool)
    off = ~on
    support = dict(n=len(old),unknown=sum(r.name not in e.ORIGINAL for r in events),
                   after=int(previous.sum()))
    output = {}
    for budget in e.BUDGETS:
        result = {}
        for recipe in e.RECIPES:
            names,w,frequent = models[topic,target,budget,recipe]
            vocab = {n:i for i,n in enumerate(names)}
            # Unknown targets get a sentinel outside the possible output range, never predicted.
            y = np.asarray([vocab.get(r.name,len(names)) for r in events])
            known = y<len(names)
            answer = {k:fit_out(x[:,:table.shape[0]],table)[inv] for k,table in w.items()}
            full = answer["extended"]
            predictions = dict(old=(old,off),reply=(np.zeros_like(old),on),
                               frequent=(np.full_like(old,frequent),on),
                               plain=(answer["plain"],on),permuted=(answer["permuted"],on),
                               declared=(full,on) if active else (old,off),
                               history=(np.where(previous,full,old),previous),forced=(full,on))
            result[recipe] = {k:measure(pred,y,old,known,route,metric)
                              for k,(pred,route) in predictions.items()}
            require(result[recipe]["old"]["out_hits"]==0 and
                    result[recipe]["declared"]["changed"]==(result[recipe]["forced"]["changed"] if active else 0),
                    "declared scope")
        for name in GROUPS:
            pick = ("even","odd") if name=="mixed" else (name,)
            output[budget,name] = {k:average([result[p][k] for p in pick]) for k in CONTROLS}
    return support,output


def panel(studies,banks,models,folder,entries,active):
    results,counts = [],[]
    for target,entry in zip(e.TARGETS,entries,strict=True):
        data = e.read_episodes(folder,entry,target)
        selected = set()
        for topic,study in studies.items():
            keys = sorted((k,i) for k in study.blocks[2] for i in range(4))
            require(not selected.intersection(keys),"held overlap")
            selected.update(keys)
            rows = [x for key in keys for x in data[key]]
            support,metrics = one(study,rows,banks[topic],models,topic,target,active)
            counts.append(support)
            results.append(metrics)
        require(selected==set(data),"coverage")
    total = {k:sum(r[k] for r in counts) for k in counts[0]}
    total["active"] = active
    values = {}
    for key in results[0]:
        values[str(key[0])+"/"+key[1]] = {}
        for method in CONTROLS:
            seq = [r[key][method] for r in results]
            m = average(seq)
            values[str(key[0])+"/"+key[1]][method] = [m[k] if k=="balanced" else m[k]*len(seq)
                                                       for k in FIELDS]
    return dict(support=total,values=values)


def combine(samples):
    result = {}
    for setting in samples[0]["values"]:
        by_policy = {}
        for name in CONTROLS:
            vec = [p["values"][setting][name] for p in samples]
            by_policy[name] = {k:sum(x[j] for x in vec)/(len(vec) if j==0 else 1)
                               for j,k in enumerate(FIELDS)}
        result[setting] = by_policy
    return result


def run(tele,wf,folder):
    record,models,studies,banks = e.bind(tele,folder)
    require(record==json.loads((modes.HERE/"expand_lock.json").read_bytes()),"weights")
    prior = json.loads((modes.HERE/"source_tele.json").read_bytes())["summary"]
    panels = {}
    for name,path,entries,active in catalog(tele,wf,folder):
        data = panel(studies,banks,models,path,entries,active)
        old = data["values"]["32/mixed"]["old"]
        prev = prior[name]
        require(data["support"]["n"]==prev["support"]["rows"] and
                data["support"]["unknown"]==prev["support"]["outside"] and
                all(old[j]==F(prev["scores"]["own/any/plain"][k]) for j,k in enumerate(FIELDS[:2])),
                "same legacy benchmark")
        panels[name] = data
    new = combine([p for p in panels.values() if p["support"]["active"]])
    legacy = combine([p for p in panels.values() if not p["support"]["active"]])
    main = new["32/mixed"]
    beat = {name:main["declared"]["balanced"]>main[name]["balanced"]
            for name in ("old","reply","frequent","plain","permuted")}
    beat["own"] = main["declared"]["balanced"]>new["32/own"]["declared"]["balanced"]
    return st.clean(dict(sets=panels,fields=list(FIELDS),new=new,legacy=legacy,
                         primary=beat,production=False))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
