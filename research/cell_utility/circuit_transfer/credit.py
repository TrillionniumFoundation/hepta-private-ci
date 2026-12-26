"""Fixed-history and decision-changing comparisons on the same sealed requests."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from flight_env import Environment,Judge
from grow_trial import dump
from link_market import groups
from link_state import Cell,SIZE,STEP,STEPS,exchange
from link_study import HERE,evidence,net
from paid_policy import better,check
from paid_study import fingerprint,query,run,score

PIN="3566cfc63df9a6606eeafb2fb63e4960406c9f6e62741a6bed05d324291610a2"
PLAN="08b0f6ace7a0cf6506cea1348754215f68959d56cd5f6de9af0b60d42c97836b"
METHODS=("plain","residual","negative","prediction")


def predict(method,s,n):
    check(method in METHODS and type(s) is int and type(n) is int and n>=0 and
          -n<=s<=4*n and (n+s)%5==0,"history")
    if method=="plain":
        return Q()
    if method=="negative":
        return Q(-1)
    return Q(s,5+n)


def estimate(method,delta,m,outcome):
    check(delta in (-1,0,1) and (type(outcome) is bool or outcome is None),"feedback")
    if not delta:
        return 0
    if delta>0:
        check(outcome is not None,"mandatory observation")
        return 5*int(outcome)-1
    if method=="prediction" or outcome is None:
        return -m
    return -(m+8*(5*int(outcome)-1-m))


class WithCredit(Cell):
    def __init__(self,i,seed,method):
        super().__init__(i,"choose",seed)
        self.model=method
        self.saved=[]

    def settle(self,outcome):
        i,use,probe,d=self.pending
        # No current result enters the prediction.
        inputs=(self.own[i],self.seen[i])
        pred=predict(self.model,*inputs)
        inc=estimate(self.model,d,pred,outcome)
        super().settle(outcome)
        old=self.events[-1][-1]
        if self.model=="plain":
            check(inc==old,"original rule")
        else:
            self.gain+=inc-old
        self.saved.append((self.time,d,inputs,outcome))


class Table:
    """A lookup object is given to the runner, never to an individual decision rule."""
    def __init__(self,judge,panels):
        self.values={}
        for rows in panels:
            for q in rows:
                for t in (0,1):
                    key=query(q,t)
                    check(key not in self.values,"duplicate quote key")
                    self.values[key]=judge.solve(key)[1]
        self.calls=[0,0]

    def connection(self,q):
        self.calls[1]+=1
        return self.values[q]


def sign(v):
    return int(v>0)-int(v<0)


def fixed_credit(judge,c,rows):
    totals={k:[Q() for _ in range(STEPS)] for k in METHODS}
    truth=[0]*STEPS
    variances={k:Q() for k in METHODS[:-1]}
    details=iter(c.saved)
    queries=0
    for j,(q,p,choice,probe,_,second,_) in enumerate(rows):
        if p is None:
            continue
        t,d,inputs,outcome=next(details)
        check(t==j//STEP and (outcome is not None)==(choice or probe),"settled history")
        if not d:
            continue
        queries+=1
        label=better(p,judge.solve(query(q,1))[1])
        check(outcome is None or label==outcome,"observed label")
        r=5*int(label)-1
        truth[t]+=d*r
        for method in METHODS:
            m=predict(method,*inputs)
            totals[method][t]+=estimate(method,d,m,outcome)
            if d<0 and method in variances:
                variances[method]+=7*(r-m)**2
    check(next(details,None) is None and all(v==a for v,(_,a) in zip(totals["plain"],c.trace,strict=True)),
          "reconstructed estimator")
    out={}
    for method,values in totals.items():
        x=dict(batches=STEPS-1,nonzero=sum(int(s!=0) for s in truth[1:]),
               discord=sum(int(s!=0 and sign(s)!=sign(v)) for s,v in zip(truth[1:],values[1:],strict=True)),
               true_sum=sum(truth),estimate=sum(values),sse=sum((a-b)**2 for a,b in zip(truth,values,strict=True)))
        if method in variances:
            x["variance_terms"]=variances[method]
        out[method]=x
    return out,queries


def combine(values):
    return {k:{f:sum(d[k][f] for d in values) for f in values[0][k]} for k in METHODS}


def evaluate(folder,table,cohort,seed,method,previous):
    cells=[WithCredit(i,seed,method) for i in range(4)]
    paths=[[] for c in cells]
    cost=0
    for t in range(STEPS):
        cost+=exchange(cells)
        for j,c in enumerate(cells):
            rows,_=run(table,cohort[j][t*STEP:(t+1)*STEP],c)
            paths[j].extend(rows)
    sealed=[(tuple(p),fingerprint(p)) for p in paths]
    judge=Judge(folder)
    bills=[]
    stats=[]
    extra=0
    for c,qs,w,base in zip(cells,cohort,sealed,previous["choose"]["parts"],strict=True):
        d=score(judge,qs,w,"serve")
        if method=="plain":
            v={**d,**evidence(c,w[0],judge)}
            v["net"]=str(net(v))
            check(dump(v)==dump(base),"closed-loop path, all ledgers and transmissions")
            info,count=fixed_credit(judge,c,w[0])
            stats.append(info)
            check(count==v["draws"],"support changes")
            extra+=2*count
        links=[tuple(s) for s,_ in c.trace]
        comparison=[tuple(s) for s,_,_ in base["trace"]]
        row=dict(**{k:d[k] for k in ("n","ok","calls","feedback","probes","fifths","reference")},
               changed=sum(a!=b for a,b in zip(links,comparison,strict=True)),
               switches=c.swaps,bytes=c.pulls*SIZE)
        bills.append(dict(**row,seal=d["seal"],wire=c.digest.hexdigest(),links=fingerprint(links),
                          net=net(row),vs_old=net(row)-Q(base["net"])))
        c.clear()
        c.saved.clear()
    total={k:sum(x[k] for x in bills) for k in row}
    check(total["bytes"]==cost==26624,"same budget")
    total["net"]=net(total)
    for k in ("choose","rotate"):
        total["vs_"+k]=net(total)-Q(previous[k]["total"]["net"])
    return dict(total=total,parts=bills),stats,extra


def main(folder,out):
    raw=(HERE/"market_result.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN and sha256((HERE/"CREDIT_PLAN.md").read_bytes()).hexdigest()==PLAN,
          "frozen inputs")
    data=json.loads(raw)
    for path,pin in data["code"].items():
        check(sha256((HERE/path).read_bytes()).hexdigest()==pin,"prior implementation")
    env=Environment(folder)
    _,panels=groups(env,folder)
    check(fingerprint(panels)==data["cohort"],"same tasks")
    table=Table(Judge(folder),panels)
    archive={}
    fixed=[]
    extra=0
    passed=0
    out.mkdir()
    totals=Counter()
    for key in ("forward_0","reverse_0","forward_1","reverse_1"):
        file="market_"+key+"_other.json"
        ref=(HERE/file).read_bytes()
        check(sha256(ref).hexdigest()==data["files"][file],"previous results")
        previous=json.loads(ref)
        cohort=panels if key.startswith("forward") else [x[::-1] for x in panels]
        scores={}
        for method in METHODS:
            scores[method],stats,count=evaluate(folder,table,cohort,int(key[-1]),method,previous)
            if stats:
                fixed.extend(stats)
                extra+=count
                by_cell=stats
            totals.update({k:scores[method]["total"][k] for k in ("n","calls","reference","bytes")})
        x=scores["residual"]["total"]
        wins=min(x["vs_choose"],x["vs_rotate"])>0
        passed+=wins
        body=dump(dict(fixed=by_cell,summary=combine(by_cell),results=scores,win=wins))
        file="credit_"+key+".json"
        with (out/file).open("xb") as f:
            f.write(body)
        archive[file]=sha256(body).hexdigest()
        print(key,x,flush=True)
    check(env.calls==[0,0] and table.calls==[0,totals["calls"]],"cache billing")
    env.unchanged()
    summary=combine(fixed)
    better_loss=summary["residual"]["sse"]<summary["plain"]["sse"]
    report=dict(fixed=summary,files=archive,previous=PIN,plan=PLAN,
                implementation=sha256((HERE/"credit.py").read_bytes()).hexdigest(),
                simulated=dict(totals),physical_tool_calls=0,cache_lookups=len(table.values),
                extra_reference=extra,better_loss=better_loss,wins=passed,passed=better_loss and passed==4)
    with (out/"credit_result.json").open("xb") as f:
        f.write(dump(report))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
