"""Expose the advantage of targeting the vocabulary directly, without calling it training."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import torch
from ..analytic.compare import grade
from ..compact.score import apply,flags
from ..context.route import EMPTY,select
from ..context.run import local
from ..context.train import HERE as PARENT,train,args,read,Clause
from ..directory.panel import evidence
from ..directory.routing import FULL,Directory,encode,entry
from ..joint.bank import observe
from ..locality.project import project
from ..replay import timed,check,save
from ..scope.evaluate import examples,held
from ..scope.score import lookup,POS,KEEP
from ..solve import batch,need
from .direct import intervene

OUTPUT = ("raise","ceiling","projection")
LOCAL = OUTPUT+("sparse","adam16")


def audit(z,raw,ids,new,kind,report,method):
    ix = torch.where(ids>=0)[0]
    if not len(ix):
        return
    t = new[ids[ix]]
    val = z[ix,t]
    view = z[ix].clone()
    view[torch.arange(len(ix)),t] = -torch.inf
    top = view.amax(1)
    for i,j,x,y in zip(ix.tolist(),t.tolist(),val.tolist(),top.tolist(),strict=True):
        margin = Fraction(x)-Fraction(y)
        report["minimum"] = min(report.get("minimum",float("inf")),float(margin))
        report["strict_misses"] += int(margin<1)
        if method!="raise":
            need(margin>=1)
        if method=="ceiling" and x>float(raw[i,j]):
            prev = torch.nextafter(z[i,j],torch.tensor(-torch.inf))
            need(Fraction(float(prev))-Fraction(y)<1)
            report["minimal"] += 1
        if kind=="near" and method=="projection":
            p = raw[i].double().log_softmax(0)
            opt = torch.from_numpy(project(raw[i].numpy(),j)[0]).log_softmax(0)
            q = z[i].double().log_softmax(0)
            excess = float((p.exp()*(opt-q)).sum())
            report["lower"] += float((p.exp()*(p-opt)).sum())
            report["largest_excess"] = max(report["largest_excess"],excess)
            report["smallest_excess"] = min(report.get("smallest_excess",float("inf")),excess)
            need(excess>=-1e-10)


def account(fit,clocks):
    out = {}
    for unit,step in clocks.items():
        parts = Counter()
        for b in fit["banks"]:
            parts.update({k:v[unit] for k,v in b.items()})
        common = parts["registration"]+sum(step[k] for k in ("tokens","trunk","gate"))
        costs = {}
        for m in LOCAL:
            training = (parts[m]+parts["affine"]+parts["direction"] if m=="sparse" else parts[m])
            costs[m] = dict(fit=training,queries=step[m],total=common+training+step[m])
        out[unit] = dict(common=common,costs=costs)
    return out


def output(m,raw,ids,new):
    if m=="raise":
        return lookup(raw,ids,new) if bool((ids>=0).any()) else raw
    return intervene(raw,ids,new,m=="projection")


@torch.no_grad()
def run(folder,lock,assets):
    net,tok,original,blocks,last,history,patterns,table = assets
    ext,sig = held(folder)
    old = read(PARENT/"results.json")
    need(sig==old["examples"])
    items = [(bank,s) for group,s in history for bank in group]+[(b[0],lock["seed"]) for b in blocks]
    gates = [Clause(b,table) for b,_ in items[:40]]+last
    directory = Directory(FULL,(encode(FULL,i,1,g) for i,g in enumerate(gates)))
    scope = dict.fromkeys(range(54),1)
    new,prior = (torch.tensor([getattr(q,k) for b,_ in items for q in b]) for k in ("new","old"))
    modes = {"home":OUTPUT,"all":OUTPUT,"last_home":LOCAL,"last_pool":OUTPUT}
    def empty():
        return {k:Counter() for k in POS+KEEP}
    stats = {k:{m:empty() for m in methods} for k,methods in modes.items()}
    proof = {k:{m:Counter() for m in methods} for k,methods in modes.items()}
    checks = {k:{m:[] for m in methods} for k,methods in modes.items()}
    clocks = {u:Counter() for u in ("cpu_ms","wall_ms")}
    queries,hits = [],[]
    step = 0
    for i,(cases,seed) in enumerate(items):
        def measure(k,fn):
            if i<40:
                return fn()
            val,t = timed(fn)
            for unit,q in clocks.items():
                q[k] += t[unit]
            return val
        bank = {k:{m:empty() for m in methods} for k,methods in modes.items() if i>=40 or not k.startswith("last")}
        if i>=40:
            _,_,col,models,controls = blocks[i-40]
        for kind,rows in examples(cases,ext,patterns,table,seed).items():
            for start in range(0,len(rows),8):
                part = rows[start:start+8]
                text = [s for s,_ in part]
                data = measure("tokens",lambda:batch(tok,text))
                p = measure("trunk",lambda:observe(net,data))
                base = measure("gate",lambda:local(gates[i],text)[0])
                raw = p.original
                def resolve():
                    out = []
                    for s in text:
                        homes = directory.peers(i,s,scope)|{i}
                        out.append({j:z for j in sorted(homes) if (z:=entry(gates[j],j,s))!=EMPTY})
                    return out
                choices = measure("resolve",resolve)
                hits.extend(choices)
                home = torch.where(base>=0,base+32*i,-1)
                need([q.get(i,EMPTY)[1] for q in choices]==home.tolist())
                routes = dict(home=home,all=torch.tensor([select(q.values()) for q in choices]))
                if i>=40:
                    routes.update(last_home=home,last_pool=torch.tensor([
                        select([v for j,v in q.items() if j>=40]) for q in choices]))
                for k,ids in routes.items():
                    methods = modes[k]
                    offset = step%len(methods)
                    values = {}
                    for m in methods[offset:]+methods[:offset]:
                        key = m if k=="last_home" else k+"_"+m
                        if m in OUTPUT:
                            z = measure(key,lambda:output(m,raw,ids,new))
                            fail = torch.zeros_like(ids,dtype=torch.bool)
                        else:
                            z,_,fail = measure(key,lambda:apply(net,p,base,new[32*i:32*i+32],col,models,controls,m))
                        values[m] = z,fail
                    truth = torch.tensor([32*i+j for _,j in part])
                    for m,(z,fail) in values.items():
                        need(torch.isfinite(z).all())
                        a,_ = grade(z,raw,ids,kind,truth,new,prior,fail)
                        stats[k][m][kind].update(a)
                        bank[k][m][kind].update(a)
                        audit(z,raw,ids,new,kind,proof[k][m],m)
                queries.extend((i,kind,s,i*32+j if kind in POS else -1) for s,j in part)
                step += 1
        for k,methods in bank.items():
            for m,rows in methods.items():
                checks[k][m].append(dict(passed=all(flags(rows).values()),near=rows["near"]))
        check(net,original)
        print("scored",i,len(queries),flush=True)
    need(evidence(queries,hits)==read(PARENT.parent/"directory"/"panel.json"))
    for m in ("sparse","adam16","raise"):
        need(stats["last_home"][m]==old["rows"][m])
    summary = {k:{m:dict(passed=all(flags(r).values()) and not proof[k][m]["strict_misses"],
               flags=flags(r),local=sum(x["passed"] for x in checks[k][m]),total=len(checks[k][m]))
               for m,r in methods.items()} for k,methods in stats.items()}
    return dict(rows=stats,proof=proof,banks=checks,summary=summary,adoptions=0,requests=len(queries)),clocks


if __name__=="__main__":
    f,m,r,o = args()
    lock,t,assets = train(f,m,r)
    need(lock==read(PARENT/"sealed.json"))
    (result,clocks),total = timed(lambda:run(f,lock,assets))
    save(o/"results.json",result)
    save(o/"time.json",dict(fit=t,clocks=clocks,account=account(t,clocks),duration=total))
    print(result["summary"])
