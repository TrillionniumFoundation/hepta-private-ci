"""Bounded rights to old scores. No numeric bounds are treated as observed payments."""
from collections import Counter
import json
from math import prod
import os
from pathlib import Path
import subprocess
import sys

from duty_live import Native,load
from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump,pin,put
from sharp import FREE,INVALID,Kernel

PLAN = "dbe9304c0da476008a400f46afb57f938cb57b1f6727edd6401dbdb43985e834"
LOCK = "d8b709edd1b98df9b392ccea2d277b268846a8036b6531b997fa165991bd369c"
LIMITS = (0,1,2,4,8,16,32,384)
POLICIES = ("recent","old","wide","narrow")


class Reviewer:
    def __init__(self,source):
        self.p = subprocess.Popen([sys.executable,"-B","-S","-I",str(HERE/"recall_review.py"),source],
                                  stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        check(self.p.stdout.readline()=="ready\n","reviewer")
        self.seq = -1
        self.requests = Counter()

    def send(self,op,n=0,*args):
        if op=="begin":
            self.seq += 1
        self.p.stdin.write(json.dumps([self.seq,op,*args],separators=(",",":"))+"\n")
        self.p.stdin.flush()
        seq,name,values = json.loads(self.p.stdout.readline())
        check(seq==self.seq and name==op and len(values)==n and
              all(type(v) is int and 0<=v<=10000 for v in values),"reply")
        self.requests[op] += 1
        return values

    def close(self):
        self.p.stdin.close()
        check(self.p.wait(timeout=8)==0 and not self.p.stdout.read(),"clean close")
        self.p.stdout.close()


class Trial:
    def __init__(self,limit,method,strict,stream,api,bound,rank):
        self.limit,self.method,self.strict = limit,method,strict
        self.stream,self.api,self.bound,self.rank = stream,api,bound,rank
        self.events,self.totals,self.sizes,self.reads,self.kept = [],[],[],[],[]
        self.active = {}
        self.stream.send("begin",0,limit)

    def first(self,rows,pair,role):
        slot = len(self.sizes)
        n = len(rows)
        self.sizes.append(n)
        values = self.stream.send("first",n,slot,role)
        self.events.append(["start",slot,role,pin(dump(values))])
        totals = [0]*4
        if slot<=4:
            for pos,(score,row) in enumerate(zip(values,rows,strict=True)):
                left,right = row[pair[role]],row[pair[1-role]]
                low,high = (score,score) if left==right else self.bound.interval(FREE,left,right,score)
                totals[2*role] += score
                totals[2*role+1] += score
                alt = 2*(1-role)
                totals[alt] += low
                totals[alt+1] += high
                if high>low:
                    self.active[slot,pos] = (alt,low,high)
        self.totals.append(totals)

    def buy(self,key,reason):
        i,j = key
        alt,lo,hi = self.active.pop(key)
        y, = self.stream.send("read",1,i,j)
        check(lo<=y<=hi,"invalid score")
        self.totals[i][alt] += y-lo
        self.totals[i][alt+1] -= hi-y
        item = (len(self.sizes)-1,i,j,reason)
        self.reads.append(item)
        self.events.append(["read",*item,y])

    def size(self,key,coef):
        _,lo,hi = self.active[key]
        weight = self.rank(hi-lo,self.sizes[key[0]],coef)
        check(weight!=INVALID,"weight")
        return weight

    def finish(self,proposal=None):
        slot = len(self.sizes)-1
        keep = []
        if slot<3:
            def order(key):
                i,j = key
                if self.method=="recent":
                    return -i,-j
                if self.method=="old":
                    return key
                width = self.size(key,self.api.call("factor",proposal,i))
                return (width if self.method=="narrow" else -width,i,j)
            keep = sorted(sorted(self.active,key=order)[:self.limit])
            for key in sorted(set(self.active)-set(keep)):
                if self.strict:
                    self.buy(key,"prepay")
                else:
                    del self.active[key]
            self.kept.append(keep)
        self.stream.send("carry",0,keep)
        self.events.append(["carry",slot,keep])
        if slot>=3:
            self.active.clear()

    def decide(self,role,proposal=None):
        step = len(self.sizes)-1
        factors = {step:1} if step!=3 else {i:self.api.call("factor",proposal,i) for i in range(4)}
        while True:
            measure = [0]*4
            for i,coef in factors.items():
                multiple = prod(self.sizes[k] for k in factors if i!=k)
                for j,v in enumerate(self.totals[i]):
                    measure[j] += self.api.call("term",v,self.sizes[i],multiple,coef)
            if role:
                measure = measure[2:]+measure[:2]
            status = self.api.call("decide",*measure)
            self.events.append(["test",step,measure,status])
            if status!=2:
                check(status in (0,1),"result")
                return status
            pending = [(-self.size(key,factors[key[0]]),key) for key in self.active if key[0] in factors]
            if not pending:
                check(not self.strict and step==3,"unresolved")
                return None
            self.buy(min(pending)[1],"decide")

    def run(self,arms,pair):
        self.first(arms[0],pair,1)
        q = self.decide(1)
        self.finish(q)
        self.first(arms[1],pair,q)
        u = self.decide(1) if q else 0
        self.finish(q)
        self.first(arms[2],pair,u)
        self.finish(q)
        self.first(arms[3],pair,1)
        t = self.decide(1,q)
        self.finish()
        v = None
        if t is not None:
            self.first(arms[4],pair,t)
            v = t if t!=u and self.decide(t) else u
            self.finish()
            for i in (5,6):
                self.first(arms[i],pair,v)
                self.finish()
        self.stream.send("unresolved" if t is None else "end")
        return dict(path=[q,u,t,v],reads=self.reads,kept=self.kept,log=pin(dump(self.events)))


def run(credit,kernel,recall,folder,out):
    check(digest(HERE/"RECALL_PLAN.md")==PLAN,"protocol")
    note,arms = load(folder)
    memory = []
    calls = Counter()
    op = mapped(recall,LOCK,"recall",memory)["recall_weight"]
    def rank(*args):
        calls["priority"] += 1
        return op(*args)
    api,bound = Native(kernel),Kernel(credit)
    reviewer = Reviewer(folder)
    table = {}
    try:
        for limit in LIMITS:
            for key in POLICIES:
                for strict in (True,False):
                    name = f"{limit}_{key}_{int(strict)}"
                    trial = []
                    for i in range(48):
                        w,j = divmod(i,6)
                        d = Trial(limit,key,strict,reviewer,api,bound,rank)
                        trial.append(d.run(arms[w],note["pairs"][j]))
                    table[name] = trial
    finally:
        reviewer.close()
        api.close()
        bound.close()
        while memory:
            os.close(memory.pop())
    put(out,dump(table))
    return dict(plan=PLAN,sources={k:digest(HERE/k) for k in ("recall_live.py","recall_review.py",
                "recall_kernel.json","duty_live.py","sharp.py","sharp_feed.json")},
                runs=len(table)*48,log=digest(out),requests=reviewer.requests,credit=bound.counts,
                priority=calls,api=api.counts)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
