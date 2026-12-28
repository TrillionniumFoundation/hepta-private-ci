"""Frozen causal replay. Each policy asks for triples by local rank, never for a target value."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from reg64_clock import calendar,windows,IDS,WIDTH
from reg59_trial import load,M,Q,nearest,model
from reg63_test import Policy
from lineage_source import check,digest,wire

HERE=Path(__file__).resolve().parent
PRICE=18
SLOT=PRICE-15
GROUPS=(0,1,2,4,8)
HORIZON=64


class Input:
    def __init__(self,history,lookup):
        check(len(history)==WIDTH and len(set(history))==WIDTH)
        self.history=history
        self.fetch=lookup
        self.depth=0
        self.closed=False

    def take(self,lo):
        tri=tuple(self.fetch(i) for i in self.history[lo:lo+3])
        check(len(tri)==3 and all(type(x) is int and x in (0,1) for x in tri))
        return tri

    def previous(self):
        check(not self.closed and self.depth<HORIZON)
        self.depth+=1
        return self.take(WIDTH-3-3*self.depth)

    def close(self):
        check(not self.closed)
        self.closed=True
        return self.take(WIDTH-3)


def mask(tri):
    a,b,c=tri
    return a*4+b*2+c


def freq(bits):
    return nearest(Q*(2*sum(bits)+1),2*(len(bits)+1))


def successive(bits):
    return freq([b for a,b in zip(bits,bits[1:]) if a==bits[-1]])


class Predict:
    def __init__(self,path59,path63):
        self.owned,self.step,self.read=load(path59)
        self.policy=Policy(path63,HERE/"reg63_table.json")
        self.model=model()

    def one(self,feed,group,limit=None):
        n=i=j=0
        tape=()
        while (self.policy.proceed(n,i,j,group,SLOT) if limit is None else n<limit):
            item=feed.previous()
            t=mask(item)
            n+=1
            i+=int(t in (0,7))
            j+=int(t in (2,5))
            tape=item+tape
        k=n-i-j
        check(n==feed.depth and len(tape)==3*n)
        d,s=50**i*18**j*60**k,56**i*24**j*48**k
        h=GROUPS[group]
        prior=nearest(M*((16-h)*d+h*s),16*(d+s))
        fresh=feed.close()
        mask_id=mask(fresh)
        a,b,pd,ps=self.model[mask_id]
        p=self.step(prior,mask_id)
        check(p==nearest(M*prior*a,prior*a+(M-prior)*b))
        q=self.read(p,mask_id)
        check(q==nearest(16*(p*pd+(M-p)*ps),56))
        return [q,n,i,j,prior,p],tape+fresh

    def forecast(self,feed):
        z,bits=self.one(feed(),1)
        standard,short=self.one(feed(),1,0)
        tight,_=self.one(feed(),0)
        fixed,all_bits=self.one(feed(),1,64)
        check(len(short)==3 and bits==all_bits[-len(bits):] and short==bits[-3:])
        q,n=z[:2]
        controls=dict(gate=[q,n],reset=standard[:2],no_mismatch=tight[:2],fixed64=fixed[:2],
                      half=[Q//2,0],never=[0,0],always=[Q,0],last=[short[-1]*Q,0])
        for name,seq in (("same",bits),("three",short),("twelve",all_bits[-12:]),("all",all_bits)):
            cost=len(seq)//3-1
            controls["rate_"+name]=[freq(seq),cost]
            controls["markov_"+name]=[successive(seq),cost]
        check(len(controls)==16 and all(0<=q<=Q and 0<=n<=64 for q,n in controls.values()))
        return dict(state=z[2:],methods=controls)


def encode(x):
    return int(x=="success")


def labels(rows,values):
    check(type(values) is list and len(values)==len(rows))
    check(all(type(x) is str and x in {"success","failure","cancelled","timed_out","skipped","action_required",
                                       "neutral","stale","startup_failure"} for x in values))
    return {r["id"]:encode(y) for r,y in zip(rows,values)}


def forecast(engine,rows,bits):
    plan=windows(rows)
    log={}
    for w,v in plan.items():
        traces=[]
        for target,h in v:
            def get(rid):
                check(rid!=target and rid in h)
                return bits[rid]
            result=engine.forecast(lambda:Input(h,get))
            traces.append([target,result])
        log[w]=traces
    return log


def lock(log):
    out={}
    for w,stream in log.items():
        out[w]=dict(trace=digest(stream),n=len(stream),
                    rows=[digest(row)[:32] for row in stream])
    return dict(workflows=out,all=digest(log))


def verify(engine):
    # Validate exactly which values a policy can request, including suffix invariance.
    r=list(range(WIDTH))
    log=[]
    for bits in ([0]*WIDTH,[1]*WIDTH,[int(i%2) for i in r],
                 [int(sha256(str(i).encode()).digest()[0]<99) for i in r]):
        seen=[]
        def fetch(idx):
            seen.append(idx)
            return bits[idx]
        feed=Input(r,fetch)
        state,used=engine.one(feed,1)
        n=state[1]
        check(seen==[k for j in range(1,n+1) for k in r[-3-3*j:-3*j]]+r[-3:])
        check(list(used)==bits[-3-3*n:])
        other=[x if i in seen else 1-x for i,x in enumerate(bits)]
        check((state,used)==engine.one(Input(r,other.__getitem__),1))
        tail=bits[:-3]+[1-x for x in bits[-3:]]
        change,_=engine.one(Input(r,tail.__getitem__),1)
        check(change[1:5]==state[1:5])
        for method in (feed.previous,feed.close):
            try:
                method()
            except ValueError:
                continue
            raise ValueError("closed")
        pred=engine.forecast(lambda:Input(r,bits.__getitem__))
        check(pred["methods"]["gate"]==state[:2])
        log.append([state,len(seen),digest(pred)])
    rows=calendar()
    synthetic={r["id"]:int(r["run_number"]%13<3) for r in rows}
    return dict(cases=log,simulated=lock(forecast(engine,rows,synthetic))["all"])


if __name__=="__main__":
    engine=Predict(Path(sys.argv[-2]),Path(sys.argv[-1]))
    if sys.argv[1]=="verify":
        sys.stdout.buffer.write(wire(verify(engine)))
    else:
        check(sys.argv[1]=="freeze")
        rows=calendar()
        values=json.loads((HERE/"reg64_outcomes.json").read_bytes())
        sys.stdout.buffer.write(wire(lock(forecast(engine,rows,labels(rows,values)))))
