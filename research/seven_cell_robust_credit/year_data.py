"""Causal delayed feedback and fixed-point storage for the M4 Yearly experiment."""
from collections import Counter
import csv
from decimal import Decimal
from hashlib import sha1
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

from quarter_bare import mapped
from sense_prepare import HERE, SOURCE, check, digest, dump, pin, put
from stack_live import Stack

PLAN = "bbf29361ff82d46eba9efcecb25f78c93f4cf71651a74ea0097b215fd7510677"
LOCK = "eef6798fb28ffe65d39ed6d6d2d4b5765a8f4c1d74a4fc779c60fc3c3a857ec7"
STACK = "855fb60605ddc1eadf4f21317ed9bbf940f4d649ffe35d67ff5f01247601d53e"
MEMBERS = {"Train":"639f4aa455f07fe83776ba2459be782730b45ed6",
           "Test":"b569724085746120559790ebe26ce05b83b698a1"}
TOTAL = 23000
MID = 1<<27
# Series, decision time, signed gain, training length, 15 differences, 4 credits, 8 traces.
ROW = struct.Struct("<HHhH27H")
START = struct.Struct("<HHq")
I64 = struct.Struct("<q")


def series(repo,kind):
    check(digest(HERE/"YEAR_PLAN.md")==PLAN,"plan")
    cmd = ["git","-C",repo,"--no-lazy-fetch"]
    path = SOURCE+":Dataset/"+kind+"/Yearly-"+kind.lower()+".csv"
    oid = subprocess.check_output(cmd+["rev-parse",path]).decode().strip()
    check(oid==MEMBERS[kind],"year member")
    amount = int(subprocess.check_output(cmd+["cat-file","-s",oid]))
    h = sha1(("blob "+str(amount)+"\0").encode())
    def lines(raw):
        for s in raw:
            h.update(s)
            yield s.decode("utf-8-sig")
    with subprocess.Popen(cmd+["cat-file","blob",oid],stdout=subprocess.PIPE) as p:
        table = csv.reader(lines(p.stdout))
        next(table)
        i = 0
        for i,r in enumerate(table,1):
            check(r[0]=="Y"+str(i),"source id")
            while not r[-1]:
                r.pop()
            x = [round(Decimal(s)*1000000) for s in r[1:]]
            check(13<=len(x)<=835 if kind=="Train" else len(x)==6,"annual length")
            check(max(map(abs,x))<=1<<50,"fixed range")
            yield i,x
        check(p.wait()==0 and h.hexdigest()==oid and i==TOTAL,"object")


def group(n):
    return int(n>=20)+int(n>=40)


def scale(x):
    return max(1,sorted(abs(x[i]-x[i-1]) for i in (1,2,3))[1])


def q(delta,s):
    return min(128,(16*abs(delta)+s//2)//s)


def loss(delta,s):
    return min(1024,q(delta,s)**2//4)


def price(old,new,truth,s,fn):
    raw = fn(abs(truth-old),abs(truth-new),s)
    free,paid = divmod(raw,2048)
    check(free==loss(truth-old,s) and paid==loss(truth-new,s),"native losses")
    return free,paid,free-paid-64


class History:
    def __init__(self,s,trace):
        self.s = s
        self.trace = trace
        self.state = [0,0,1088,1024]*2
        self.credit = [1088]*4
        self.visible = 0

    def update(self,feedback,when):
        check(when==self.visible+4,"feedback order")
        a,b,g = feedback
        signal = [a,b,g+1088,2048*int(g>0)]
        self.credit = [signal[2]]+self.credit[:3]
        for i,w in enumerate((1,7)):
            for j,v in enumerate(signal):
                index = i*4+j
                old = self.state[index] if self.visible else v
                measured = self.trace(old+MID,v+MID,w,1)-MID
                check(measured==(w*old+v)//(w+1),"HIA delayed trace")
                self.state[index] = measured
        self.visible += 1

    def snapshot(self,visible):
        t = len(visible)
        check(t>=4 and self.visible==max(0,t-5),"delay")
        raw = []
        for j in range(1,16):
            d = visible[t-j]-visible[t-j-1] if t>j else 0
            raw.append(128+(q(d,self.s) if d>=0 else -q(d,self.s)))
        return raw+self.credit+self.state


def build(repo,stack,kernel,dest):
    dest.mkdir(mode=0o700)
    owned = []
    api = Stack(stack)
    check(api.lock==STACK,"API")
    try:
        fn = mapped(kernel,LOCK,"year",owned)["year_credit"]
        invalid = [(0,0,0),(1<<52,0,1),(0,1<<52,1),(1,1,1<<52)]
        check(all(fn(*v)==(1<<64)-1 for v in invalid),"credit bounds")
        stat = Counter()
        samples = [[] for _ in range(3)]
        with (dest/"A").open("xb") as a,(dest/"B").open("xb") as b,(dest/"past").open("xb") as past:
            for i,x in series(repo,"Train"):
                s,n = scale(x),len(x)
                h = History(s,api.f["temporal_q24"])
                bucket = group(n)
                if len(samples[bucket])<2:
                    samples[bucket].append(i)
                stat["group_"+str(bucket)] += 1
                past.write(START.pack(i,n,s))
                past.write(struct.pack("<"+str(n)+"q",*x))
                previous = {}
                for t in range(4,n-1):
                    if t>=6:
                        h.update(previous.pop(t-2),t-2)
                        stat["trace_calls"]+=8
                    values = h.snapshot(x[:t])
                    previous[t] = price(x[t-1],x[t],x[t+1],s,fn)
                    stat["settlements"]+=1
                    if t==n-6:
                        stat["gap"]+=1
                        continue
                    fd,label = (a,"A") if t<=n-7 else (b,"B")
                    fd.write(ROW.pack(i,t,previous[t][2],n,*values))
                    stat[label]+=1
        check(stat["A"]==720458-10*TOTAL and stat["B"]==4*TOTAL and stat["gap"]==TOTAL,"coverage")
        return dict(plan=PLAN,stack=api.lock,kernel=LOCK,code=digest(Path(__file__)),train=MEMBERS["Train"],
                    files={k:digest(dest/k) for k in ("A","B","past")},samples=samples,
                    counts=dict(stat),invalid=len(invalid),row=ROW.size)
    finally:
        api.close()
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(build(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
