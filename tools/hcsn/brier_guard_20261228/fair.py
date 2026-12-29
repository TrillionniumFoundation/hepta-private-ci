"""Post-hoc attribution of the Brier interval. No score implementation imports."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

from .reduced import generate

RESEARCH = Path(__file__).resolve().parents[3]/"research"
DEST = RESEARCH/"hcsn_brier_guard_20261228"
PANELS = dict(first="hcsn_online_cell_20261228",second="hcsn_frequency_transfer_20261228")
SIZES = ("0.1B","0.5B","1B")
NAMES = ("unmodified","inside","compact_mix","no_stem","ema")
EXT = np.longdouble


def need(ok,what):
    if not ok:
        raise ValueError(what)


def inputs(bounds,folder,key,size):
    meta = json.loads((DEST/key/(size+".json")).read_bytes())
    panel = (RESEARCH/PANELS[key]/"panel.json").read_bytes()
    source = json.loads((folder/(size+".json")).read_bytes())
    binary = bounds/key/(size+".npz")
    need(sha256(binary.read_bytes()).hexdigest()==meta["artifact_sha256"],"boundary replay")
    need(tuple(meta["experts"])==NAMES and source["panel"]==meta["panel"]==sha256(panel).hexdigest()
         and source["pin"]==meta["first_drive"] and source["parent"]==meta["source"],"version")
    with np.load(binary,allow_pickle=False) as f:
        data = {k:f[k] for k in ("events","experts","features","source","weights")}
    with np.load(folder/(size+".npz"),allow_pickle=False) as z:
        for j,k in enumerate(NAMES):
            pred = z[k]
            need(sha256(pred.tobytes()).hexdigest()==source["outputs"][k],"expert pin")
            np.testing.assert_array_equal(pred,data["experts"][:,j])
    return json.loads(panel),data,meta


def bounds(p,y):
    """Use the ratio of successive potentials, omitting current and future outcomes."""
    need(p.ndim==2 and p.shape[0]>0 and p.shape[1]>0 and
         y.shape==(len(p),) and np.isin(y,[0,1]).all() and ((p>=0)&(p<=1)).all(),
         "invalid forecast")
    v = p.astype(EXT)
    loss = np.zeros_like(v)
    loss[1:] = np.cumsum((v[:-1]-y[:-1,None])**2,axis=0)
    mass = np.exp(-2*(loss-np.min(loss,axis=1,keepdims=True)))
    g = np.stack([-.5*np.log((np.exp(-2*(v-bit)**2)*mass).sum(1)/mass.sum(1))
                  for bit in (0,1)],axis=1)
    equal = (v.max(axis=1)==v.min(axis=1))
    for bit in (0,1):
        g[equal,bit]=(v[equal,0]-bit)**2
    low,high=1-np.sqrt(g[:,1].clip(min=0)),np.sqrt(g[:,0].clip(min=0))
    low[equal],high[equal] = v[equal,0],v[equal,0]
    need((low<=high+1.e-13).all(),"inconsistent interval")
    return g,low,np.maximum(low,high)


def quota(pred,y,g,k,q):
    # The current loss is assessed only after predictions are fixed.
    excess = np.maximum(0.,np.maximum(q*q-g[:,0],(1-q)**2-g[:,1]))
    regret = np.cumsum((q-y)**2)-np.cumsum((pred-y[:,None])**2,axis=0).min(axis=1)
    need(np.all(regret<=.5*math.log(k)+np.cumsum(excess)+1.e-11),"budget excess")
    return float(excess.sum()),float(max(0.,regret.max()))


def repair(u,x,target):
    alpha = (target.astype(float)-(u*x).sum(axis=1))/(x*x).sum(axis=1)
    return (u+alpha[:,None]*x).astype("<f4")


def issue(weights,features):
    return (weights*features).sum(axis=1,dtype="<f4").clip(0,1).astype(float)


def stream(d,full):
    y = full[8:]
    reduced,_ = generate(full[:-1],True)
    plain,flat = generate(full[:-1])
    np.testing.assert_array_equal(plain,reduced[:,1:])
    np.testing.assert_allclose(d["experts"][:,2:],reduced,atol=2.e-13,rtol=0)
    p = d["experts"]
    prior = d["source"].astype(float)
    signal = d["features"].astype(float)
    point = (prior*signal).sum(axis=1)
    expected = d["events"]
    need(np.all(signal[:,2]==1) and np.max(abs(point-expected[:,8]))<2.e-12,"old three-vector")
    np.testing.assert_array_equal(issue(d["weights"],d["features"]),expected[:,0])
    forecast = {name:p[:,j] for j,name in enumerate(NAMES)}
    forecast["G5_issued"] = expected[:,0]
    stats = {}
    for k,subset in ((5,p),(3,reduced),(2,plain),(6,flat)):
        g,lo,hi = bounds(subset,y)
        targets = dict(sub=.5*(1+g[:,0]-g[:,1]),mid=.5*(lo+hi),
                       six=np.clip(plain[:,0] if k!=5 else p[:,3],lo,hi),
                       ema=np.clip(plain[:,1] if k!=5 else p[:,4],lo,hi))
        if k in (3,5):
            targets["compact"] = np.clip(reduced[:,0] if k==3 else p[:,2],lo,hi)
        if k==5:
            targets["stem"] = np.clip(point,lo,hi)
            targets["inside"] = np.clip(p[:,1],lo,hi)
            np.testing.assert_allclose(np.column_stack([targets["sub"],targets["mid"],lo,hi]),
                                       expected[:,1:5],rtol=0,atol=1.e-11)
            np.testing.assert_allclose(targets["stem"],expected[:,9],rtol=0,atol=1.e-11)
        for method,target in targets.items():
            name = f"G{k}_"+method
            need(np.all(target>=lo-1.e-12) and np.all(target<=hi+1.e-12),"ideal limits")
            forecast[name] = target.astype(float)
            # Same three-channel feature and correction for five-expert physical comparisons.
            # The other controls only need to return a scalar, with no access to hidden state.
            if k==5:
                out = issue(repair(prior,signal,target),d["features"])
                if method=="stem":
                    need(abs(out-expected[:,0]).max()<5.e-7,"physical projection")
                    out = expected[:,0]
            else:
                out = target.astype("<f4").astype(float)
            tag = name+"_f32"
            forecast[tag] = out
            excess,peak = quota(subset.astype(EXT),y,g,k,out.astype(EXT))
            stats[name] = dict(max_abs=float(np.max(abs(out-target))),
                               changed=int(np.count_nonzero((out>=.5)!=(target>=.5))),
                               rounding=excess,max_prefix_gap=peak)
    return forecast,stats


def counts(y,p):
    # Positive class here denotes a *failure alarm*. Exactly .5 means predict success.
    return dict(missed=int(np.sum((y==0)&(p>=.5))),false_alarm=int(np.sum((y==1)&(p<.5))))


def evaluate(panel,data):
    rows = []
    stats = {}
    pos = 0
    for r in panel:
        full = np.asarray(r["y"],int)
        y = full[8:]
        subset = {k:v[pos:pos+len(y)] for k,v in data.items()}
        pos += len(y)
        values,trace = stream(subset,full)
        for method,s in trace.items():
            dest = stats.setdefault(method,dict.fromkeys(s,0))
            for key,val in s.items():
                dest[key] = dest[key]+val if key=="changed" else max(val,dest[key])
        constant = bool(full.max()==full.min())
        rows.append((r["repo"],constant,y,values))
    need(pos==len(data["experts"]),"input coverage")
    return rows,stats


def summarize(rows):
    names = list(rows[0][3])
    group = sorted({r[0] for r in rows})
    y = np.concatenate([r[2] for r in rows])
    losses = np.asarray([[(np.mean((r[2]-r[3][k])**2)) for k in names] for r in rows])
    by_repo = np.stack([losses[[r[0]==key for r in rows]].mean(axis=0) for key in group])
    result = {}
    for j,k in enumerate(names):
        pooled = np.concatenate([r[3][k] for r in rows])
        delta = by_repo[:,j]-by_repo[:,names.index("G5_issued")]
        result[k] = dict(macro=float(by_repo[:,j].mean()),pooled=float(np.mean((y-pooled)**2)),
                  lower_tied_higher=[int((delta < -1.e-10).sum()),int((abs(delta)<=1.e-10).sum()),
                                      int((delta > 1.e-10).sum())],**counts(y,pooled))
    return dict(streams=len(rows),observations=len(y),failures=int((y==0).sum()),
                successes=int((y==1).sum()),repositories=len(group),methods=result)


def details(rows):
    keys = ["G5_issued","G5_compact_f32","G5_six_f32","G5_sub","G3_compact_f32",
            "G3_sub","G3_six_f32","G2_six_f32","G2_sub","G6_six_f32","G6_sub"]
    result = {}
    for repo in sorted({r[0] for r in rows}):
        summary = summarize([r for r in rows if r[0]==repo])
        result[repo] = dict(streams=summary["streams"],n=summary["observations"],
                            failures=summary["failures"],
                            methods={k:[summary["methods"][k][j] for j in ("macro","missed","false_alarm")]
                                     for k in keys})
    return result


def report(bounds_root,replay,panel,size):
    rows,data,meta = inputs(bounds_root,replay,panel,size)
    groups,stats = evaluate(rows,data)
    all_rows = summarize(groups)
    known = all_rows["methods"]["G5_issued"]
    need(abs(known["macro"]-meta["methods"]["projected"]["macro"])<1.e-12,"score")
    need(abs(known["pooled"]-meta["methods"]["projected"]["pooled"])<1.e-12,"pooled score")
    return dict(panel=panel,size=size,all=all_rows,constant=summarize([r for r in groups if r[1]]),
                variable=summarize([r for r in groups if not r[1]]),rounded=stats,
                by_repo=details(groups))


def run(bounds_root,first,second,check=False):
    for key,src in zip(PANELS,(first,second)):
        previous = None
        for size in SIZES:
            result = report(bounds_root,src,key,size)
            reduced = {k:v for k,v in result["all"]["methods"].items() if k.startswith(("G3_","G2_","G6_"))}
            if previous is not None:
                need(previous==reduced,"reduced controls still size-dependent")
            previous = reduced
            path = DEST/("fair_"+key+"_"+size.replace(".","p")+".json")
            if check:
                need(json.loads(path.read_bytes())==result,"recalculation differs")
            else:
                with path.open("x") as f:
                    json.dump(result,f,allow_nan=False,separators=(",",":"))
                    f.write("\n")
            print(key,size,"OK",flush=True)


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("bound","first","second"):
        p.add_argument(k,type=Path)
    p.add_argument("--check",action="store_true")
    a = p.parse_args()
    run(a.bound,a.first,a.second,a.check)
