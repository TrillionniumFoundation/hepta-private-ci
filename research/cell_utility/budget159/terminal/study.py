"""Freeze the terminal threshold on the old selection split with the pinned model law."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys

from ..reproduce import validate,read,INPUTS
from .envelope import optimize,need,histogram,score,action,LABELS

HERE = Path(__file__).resolve().parent
FILES = ("study.py","evaluate.py","envelope.py","PLAN.md","../reproduce.py")


def digest(x):
    return sha256(x).hexdigest()


def frozen(src,path,evaluate=False):
    protocol,impl = validate(src)
    raw = path.read_bytes()
    need(impl.pin(raw)==protocol["checkpoint"])
    model = json.loads(gzip.decompress(raw))
    nominal = model.pop("nominal_raw")
    independent = impl.context.load_independent(nominal,model["n_grid"]) if evaluate else None
    return impl,model,impl.context.load_model_context(model),independent


def observed(w,actor,world,t):
    chosen = w.actions(world,None,"e6")
    preds = {k:bytearray(chosen) for k in ("belief","one","stop","own")}
    counts = Counter()
    for j,(i,c) in enumerate(world["augmented"]["keys"]):
        label = chosen[j]
        if label not in LABELS:
            counts["continuing"] += 1
            continue
        need(all(world["law"]["masks"][i][q] for q in LABELS))
        counts["terminal"] += 1
        p = F(float(actor.sigmoid(world["out"][i,3])))
        for name,k in [("belief",action(c,p,t)),("one",action(c,p,F(1))),
                       ("stop",0),("own",action(c,world["posterior"][i],t))]:
            preds[name][j] = k
            counts[name+"_changed"] += int(k!=label)
    return {"e6":chosen,**{k:bytes(v) for k,v in preds.items()}},counts


def reach(world,chosen,law,posterior):
    # Recompute visits using edge charges directly. No posterior estimate for live choice here.
    keys,index = [world["augmented"][k] for k in ("keys","index")]
    mass = [F(0)]*len(keys)
    mass[0] = F(1)
    rows,ids = [],[]
    calls = F(0)
    for j,((i,c),k) in enumerate(zip(keys,chosen,strict=True)):
        q = mass[j]
        if not q:
            continue
        calls += q
        if k in LABELS:
            need(all(law["masks"][i][t] for t in LABELS))
            rows.append((q,c,posterior[i]))
            ids.append(j)
        else:
            for prob,child,fee in law["edges"][i][k]:
                z = index[child,c+fee]
                need(z>j)
                mass[z] += q*prob
    need(sum(r[0] for r in rows)==1)
    return rows,ids,calls


def confirm(w,world,policy,other,rows,ids,calls):
    labels = [policy[i] for i in ids]
    pmf = w.evaluate(world,policy,other)
    need(pmf["payoff"]==histogram(rows,labels) and calls==pmf["calls"])
    need(pmf["fees"]==sum(q*c for q,c,_ in rows))
    need(pmf["completion"]==sum(r[0] for r,k in zip(rows,labels,strict=True) if k!=0))
    return pmf


def optimum(parts):
    rows = [(q/len(parts),c,p) for items,_ in parts for q,c,p in items]
    calls = sum(v for _,v in parts)/len(parts)
    t,v,h = optimize(rows,calls)
    best = histogram(rows,[action(c,p,t) for _,c,p in rows])
    need(score(best,calls)==v)
    return t,v,dict(threshold=str(t),value=float(v),support=h,reachable=len(rows),calls=float(calls))


def lock(src,path):
    impl,model,assets,_ = frozen(src,path)
    w = impl.w
    publics = read(src/"results","SELECTION_PUBLICS.json")
    need(len(publics)==16 and publics==w.sample(read(src/"results","PROTOCOL.json")["selection_seed"],16,"selection"))
    stats = Counter()
    parts = []
    for pub in publics:
        world = w.prepare(*assets,pub,model,F(1),stats,teacher=False)
        choices = w.actions(world,None,"e6")
        rows,ids,calls = reach(world,choices,world["law"],world["posterior"])
        confirm(w,world,choices,None,rows,ids,calls)
        parts.append((rows,calls))
    t,v,report = optimum(parts)
    return dict(pins={k:digest((HERE/k).read_bytes()) for k in FILES},threshold=str(t),
                known=dict(INPUTS),selection=digest((src/"results"/"SELECTION_PUBLICS.json").read_bytes()),
                checkpoint=digest(path.read_bytes()),counts=dict(stats),optimum=report,
                evaluation_law_used=False,model_fits=0)


if __name__=="__main__":
    print(json.dumps(lock(*map(lambda v:Path(v).resolve(),sys.argv[1:])),indent=2,sort_keys=True))
