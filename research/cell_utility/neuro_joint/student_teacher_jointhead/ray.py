"""One-parameter sparse update. Fit in one domain, measure the other, compare fitting both."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import minimum as m
from ..student_teacher_liftfresh import public as public
from prefix import encoded,root

a,r,p,check=m.a,m.r,m.p,m.check
V=m.weights(m.RAY)
TRAIN=("air","line","joint")


def load(repo):
    x,trained,_=m.lines.t.run(repo)
    check(json.loads(encoded(trained))==json.loads((m.lines.t.HERE/"lock.json").read_bytes()))
    y,*_=public.build(repo)
    heads={f"line/{k}":v for k,v in x.items()}
    for k in ("anchor_4","air_4","retail","pooled_4","air_0"):
        heads[f"air/{k}"]=y[k]
    check(len(heads)==35)
    return heads


def step(base,scale):
    check(scale>=0)
    return tuple(v+d*scale for v,d in zip(base,V,strict=True))


def maximum(base):
    check(len(base)==len(V) and all(type(v)==int and abs(v)<=m.LIMIT for v in base))
    return min(((m.LIMIT-v)//d if d>0 else (m.LIMIT+v)//(-d))
               for v,d in zip(base,V,strict=True) if d)


def margins(data):
    prepared=[]
    for index,c in enumerate(data):
        if not max(c.counts):
            continue
        winners=c.winners()
        scores=[r.dot(x,V) for x in c.features]
        check(len({scores[w] for w in winners})==1)
        competitors=[(j,scores[winners[0]]-v) for j,v in enumerate(scores) if j not in winners]
        check(all(s>0 for _,s in competitors))
        prepared.append((index,c,winners,competitors))
    return prepared


def solve(prepared,base):
    needed={d:0 for d in m.DOMAINS}
    proof={d:None for d in m.DOMAINS}
    for i,c,winners,competitors in prepared:
        values=[r.dot(x,base) for x in c.features]
        chosen=max(winners,key=lambda j:values[j])
        for j,slope in competitors:
            offset=values[j]-values[chosen]+int(j<chosen)
            want=(offset+slope-1)//slope
            if want>needed[c.domain]:
                needed[c.domain]=want
                proof[c.domain]=[i,chosen,j,offset,slope]
    return dict(**needed,joint=max(needed.values())),proof


def analyze(data,prepared,base):
    limit=maximum(base)
    needed,proof=solve(prepared,base)
    reports={}
    cache={}
    def results(n):
        if n not in cache:
            w=step(base,n)
            check(max(map(abs,w))<=m.LIMIT)
            cache[n]=m.evaluate(data,w)
        return cache[n]
    full=m.limits(data)
    for tag,n in needed.items():
        if n>limit:
            reports[tag]=dict(status="outside",scale=n)
            continue
        weights=step(base,n)
        chosen=results(n)
        verify=[k for k in full if tag=="joint" or k.startswith(tag+"/")]
        check(all(chosen["hits"][k]==full[k] for k in verify))
        if n>0:
            below=results(n-1)["hits"]
            check(any(below[k]<full[k] for k in verify))
        if tag=="joint":
            check(m.evaluate(data,weights,True)==chosen)
        reports[tag]=dict(**chosen,scale=n,model=root(weights),status="ok",
            supported=sum(v!=w for v,w in zip(weights,base,strict=True)))
    return dict(original=root(base),baseline=results(0),limit=limit,witness=proof,fits=reports)


def summarize(rows):
    out={}
    for key in TRAIN:
        evals=Counter()
        for row in rows.values():
            fit=row["fits"][key]
            evals[fit["status"]]+=1
            if fit["status"]=="ok":
                evals["changed"]+=int(fit["scale"]>0)
        out[key]=dict(evals)
    return out


def run(repo):
    start=a.tick()
    heads=load(repo)
    setup=a.elapsed(start)
    stamp=a.tick()
    data=m.examples(m.lines.u.environment(repo))
    prepared=margins(data)
    compile_time=a.elapsed(stamp)
    stamp=a.tick()
    scales={k:solve(prepared,b)[0] for k,b in heads.items()}
    fit=a.elapsed(stamp)
    stamp=a.tick()
    reports={key:analyze(data,prepared,w) for key,w in heads.items()}
    check(all(all(row["fits"][kind]["scale"]==n for kind,n in scales[key].items())
              for key,row in reports.items()))
    return dict(summary=summarize(reports),heads=reports,caps=m.limits(data),
                direction=sorted(m.RAY.items())),dict(restore=setup,compile=compile_time,fit=fit,
                    check=a.elapsed(stamp),total=a.elapsed(start))


if __name__=="__main__":
    p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
