"""Shared panel evaluation of exact output and input-responsive interventions."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import torch

from ..joint.bank import observe
from ..replay import check,save,timed
from ..scope.evaluate import examples,held
from ..scope.score import KEEP,lookup,tally
from ..scope.train import train,args
from ..semantic.gate import forward
from ..solve import batch,final,need
from .project import project
from .radial import amplitude,gap

HERE = Path(__file__).parent
PRIOR = HERE.parent/"scope"
METHODS = ("fixed","adam","scaled","raise","projection")
GATES = ("strict","member","subject")


def predict(net,panel,ids,labels,columns,timer):
    x = panel.base
    use = ids>=0
    selected = ids[use]
    word = labels[selected]
    raw = panel.original[use]
    state = x[use]
    dirs = columns["main"][selected]
    zeros = torch.zeros(len(ids),len(labels))
    if not len(selected):
        return {},zeros,0,0
    def fn(v):
        return final(net,state+v[:,None]*dirs)
    def scaled():
        v,possible = amplitude(fn,word)
        z = fn(v)
        z[~possible|(v==0)] = raw[~possible|(v==0)]
        return z,v,possible
    def minimum():
        out = [project(row,int(t)) for row,t in zip(raw.numpy(),word.tolist(),strict=True)]
        return torch.from_numpy(np.array([v for v,n in out])),sum(n for v,n in out)
    y = {}
    y["fixed"] = timer("fixed",lambda:fn(torch.full_like(word,8.,dtype=torch.float32)))
    y["adam"] = timer("adam",lambda:final(net,state+8*columns["adam"][selected]))
    y["scaled"],mag,ok = timer("scaled",scaled)
    y["projection"],pooled = timer("projection",minimum)
    y["raise"] = timer("raise",lambda:lookup(raw,selected,labels))
    zeros[torch.where(use)[0],selected] = mag/8
    return y,zeros,int((~ok).sum()),pooled


def account(raw,out,word):
    orig = raw.double().log_softmax(-1)
    s = out.double().log_softmax(-1)
    kl = (orig.exp()*(orig-s)).sum(1)
    need(float(kl.min())>=-1.e-10)
    gap_rows = gap(out.double(),word)
    return kl,gap_rows


@torch.no_grad()
def run(lock,assets,folder):
    net,base,tok,_,banks,patterns,table = assets
    ref = json.loads((PRIOR/"results.json").read_bytes())
    external,digest = held(folder)
    need(digest==ref["examples"])
    report = {}
    drift = 0.
    clocks = Counter()
    guard = Counter()
    def time(name,fn):
        y,c = timed(fn)
        clocks[name] += c["cpu_ms"]
        return y
    for j,bank in enumerate(banks):
        cases,gate,keys,cols = bank
        new = torch.tensor([c.new for c in cases])
        old = torch.tensor([c.old for c in cases])
        for kind,rows in examples(cases,external,patterns,table,lock["seed"]).items():
            for off in range(0,len(rows),8):
                part = rows[off:off+8]
                text = [s for s,i in part]
                data = time("tokenize",lambda:batch(tok,text))
                panel = time("trunk",lambda:observe(net,data))
                picks = time("lexical",lambda:[gate.predict(x) for x in text])
                for name in GATES:
                    ids = torch.tensor([p[name] for p in picks])
                    used = ids>=0
                    word = new[ids[used]]
                    row = report.setdefault(name,{}).setdefault(kind,dict(probes=Counter(),rows={}))
                    results,mag,failed,pooled = predict(net,panel,ids,new,cols,time)
                    q = row["probes"]
                    q.update(failed=failed,active=int(used.sum()),pooled=pooled,
                             scale_sum=float(mag.sum()*8))
                    q["max_scale"] = max(q["max_scale"],float(mag.max()*8))
                    if name=="strict":
                        full = time("full",lambda:forward(net,data,mag,cols["main"]))
                        guard["checked"] += len(part)
                        need(torch.equal(full[~used],panel.original[~used]))
                        if results:
                            a,b = results["scaled"],full[used]
                            drift = max(drift,float((a-b).abs().max()))
                            need(drift<.005 and torch.equal(a.argmax(1),b.argmax(1)))
                            results["scaled"] = b
                    oracle = None
                    if results:
                        oracle,g = account(panel.original[used],results["projection"],word)
                        need(float(g.min())>=1-1.e-10)
                    case = torch.tensor([i for _,i in part])
                    for m in METHODS:
                        r = row["rows"].setdefault(m,dict(values=Counter(),margin=None))
                        out = panel.original.double().clone()
                        if results:
                            sample = results[m]
                            out[used] = sample.double()
                            cost,distance = account(panel.original[used],sample,word)
                            minimum = float(distance.min())
                            r["margin"] = minimum if r["margin"] is None else min(minimum,r["margin"])
                            valid = distance>=1-1.e-10
                            need((cost[valid]>=oracle[valid]-1.e-9).all())
                            r["values"].update(short=int((~valid).sum()),active_kl=float(cost.sum()))
                        r["values"].update(tally(out,panel.original.double(),ids,kind,case,new,old))
        check(net,base)
        print("group",j,drift,flush=True)
    for name,group in report.items():
        for k,row in group.items():
            original = ref["raw"]["main" if name=="strict" else name][k]
            stats = row["rows"]
            for m,prior in [("fixed",original)]+([("adam",ref["raw"]["adam"][k])] if name=="strict" else []):
                v = stats[m]["values"]
                need(all(v[a]==prior[a] for a in ("count","active","kept" if k in KEEP else "hits")))
            for m in METHODS:
                stats[m]["values"].update(short=0,active_kl=0.)
            if k in KEEP:
                v = stats["projection"]["values"]
                row["possible"] = (v["kept"]>=.95*v["count"] and v["sum_kl"]<=.005*v["count"])
    def values(k,m):
        return report["strict"][k]["rows"][m]["values"]
    def passed(k):
        v,b = values(k,"scaled"),values(k,"adam")
        if k in KEEP:
            ok = v["kept"]>=max(.95*v["count"],b["kept"]) and v["sum_kl"]<=.005*v["count"]
        else:
            ok = v["hits"]>=max((.95 if k=="registered" else .75)*v["count"],b["hits"])
        return ok and v["short"]==0
    flags = {k:passed(k) for k in report["strict"]}
    files = ("PLAN.md","PROOF.md","radial.py","project.py","measure.py","test_projection.py",
             "test_radial.py","../scope/sealed.json","../scope/results.json")
    src = {f:sha256((HERE/f).read_bytes()).hexdigest() for f in files}
    return dict(source=src,drift=drift,checked=guard["checked"],report=report,flags=flags,
                complete=all(flags.values()),adoptions=0),clocks


if __name__=="__main__":
    a,m,r,o = args()
    lock,cost,assets = train(a,m,r)
    need(lock==json.loads((PRIOR/"sealed.json").read_bytes()))
    (data,steps),total = timed(lambda:run(lock,assets,a))
    save(o/"results.json",data)
    save(o/"time.json",dict(rebuild=cost,cpu_ms=steps,score=total))
    print(data["flags"])
