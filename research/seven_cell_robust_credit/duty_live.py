"""Shadow decisions only. No point score or authority is exported to the production service."""
from collections import Counter
from hashlib import sha256
import json
from math import prod
import os
from pathlib import Path
import subprocess
import sys

from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump,pin,put
from sharp import FREE,INVALID,Kernel
from sharp_live import FEED,load

PLAN = "8e6ba2dec49f1ee0c6de8cf77847b061da61a490f5e73a9acc54a10e53274f45"
CODE = "4c3b3481fa3c9915c37def76288ca0164e392f48237e01153e93b4287db8c4c0"


class Native:
    def __init__(self,folder):
        self.fds = []
        self.ops = mapped(folder,CODE,"duty",self.fds)
        self.counts = Counter()

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def call(self,key,*args):
        check(all(type(i) is int and 0<=i<=INVALID for i in args),"integer")
        value = self.ops["duty_"+key](*args)
        check(value!=INVALID,"outside domain")
        self.counts[key] += 1
        return value


class Reader:
    def __init__(self,folder):
        self.proc = subprocess.Popen([sys.executable,"-B","-I","-S",str(HERE/"duty_score.py"),str(folder)],
                                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        check(self.proc.stdout.readline()=="ready\n","startup")

    def ask(self,path,slot,which,pos,n):
        self.proc.stdin.write(json.dumps([path,slot,which,pos])+"\n")
        self.proc.stdin.flush()
        msg = self.proc.stdout.readline()
        check(msg,"missing")
        scores = json.loads(msg)
        check(type(scores) is list and len(scores)==n and
              all(type(x) is int and 0<=x<=10000 for x in scores),"observer")
        return scores

    def close(self):
        self.proc.stdin.close()
        check(self.proc.wait(timeout=10)==0 and not self.proc.stdout.read(),"complete protocol")
        self.proc.stdout.close()


def rank(method,path,slot,pos,influence):
    if method=="width":
        return (-influence,slot,pos)
    if method=="input":
        return (slot,pos)
    w,j = divmod(path,6)
    key = f"h7-duty-v1|{method}|{w}|{j}|{slot}|{pos}".encode()
    return (sha256(key).digest(),slot,pos)


class Decisions:
    def __init__(self,path,method,reader,arms,pair,api,bound):
        self.id,self.method,self.reader = path,method,reader
        self.raw,self.pair,self.native,self.bound = arms,pair,api,bound
        self.book,self.events,self.asked,self.primary = [],[],[],[]

    def first(self,role):
        i = len(self.book)
        rows = self.raw[i]
        check(role in (0,1) and 0<len(rows)<=128,"bucket")
        score = self.reader.ask(self.id,i,role,-1,len(rows))
        self.primary.append([role,len(rows),sum(score),pin(dump(score))])
        self.events.append([i,role,-1,pin(dump(score))])
        bands = []
        if i<=4:
            for row,value in zip(rows,score,strict=True):
                a,b = row[self.pair[role]],row[self.pair[1-role]]
                low,high = (value,value) if a==b else self.bound.interval(FREE,a,b,value)
                pair = [(low,high),(low,high)]
                pair[role] = (value,value)
                bands.append(pair)
        self.book.append(bands)

    def decision(self,slots,proposal=1,offer=None):
        check(slots and len(self.book)-1==slots[-1],"stage")
        sizes = {i:len(self.book[i]) for i in slots}
        factors = {i:(self.native.call("factor",offer,i) if offer is not None else 1) for i in slots}
        scale = {i:prod(sizes[j] for j in slots if i!=j) for i in slots}
        while True:
            totals = [0]*4
            unknown = []
            for i in slots:
                rows = self.book[i]
                for branch,which in enumerate((proposal,1-proposal)):
                    for edge in (0,1):
                        s = sum(row[which][edge] for row in rows)
                        totals[2*branch+edge] += self.native.call("term",s,sizes[i],scale[i],factors[i])
                peer = 1-self.primary[i][0]
                for pos,pair in enumerate(rows):
                    lo,hi = pair[peer]
                    if lo<hi:
                        influence = (hi-lo)*scale[i]*factors[i]
                        unknown.append((rank(self.method,self.id,i,pos,influence),i,peer,pos))
            vote = self.native.call("decide",*totals)
            check(vote in (0,1,2),"ternary decision")
            self.events.append([slots[-1],totals,vote])
            if vote!=2:
                return vote
            check(unknown,"undecidable after all observations")
            _,i,peer,pos = min(unknown)
            (y,) = self.reader.ask(self.id,i,peer,pos,1)
            lo,hi = self.book[i][pos][peer]
            check(lo<=y<=hi,"outside support")
            self.book[i][pos][peer] = (y,y)
            self.asked.append([slots[-1],i,pos])
            self.events.append([i,peer,pos,y])

    def run(self):
        self.first(1)
        q = self.decision([0])
        self.first(q)
        u = self.decision([1]) if q else 0
        self.first(u)
        self.first(1)
        t = self.decision([0,1,2,3],offer=q)
        self.first(t)
        v = t if t!=u and self.decision([4],proposal=t) else u
        self.first(v)
        self.first(v)
        return dict(path=[q,u,t,v],asks=self.asked,first=self.primary,events=pin(dump(self.events)))


def run(credit,kernel,folder,out):
    check(digest(HERE/"DUTY_PLAN.md")==PLAN,"plan")
    note,visible = load(folder)
    api,bound = Native(kernel),Kernel(credit)
    out.mkdir(mode=0o700)
    logs = {}
    try:
        for order in ["width","input",*range(32)]:
            reader = Reader(folder)
            trials = []
            try:
                for i in range(48):
                    w,j = divmod(i,6)
                    trials.append(Decisions(i,order,reader,visible[w],note["pairs"][j],api,bound).run())
            finally:
                reader.close()
            file = out/str(order)
            put(file,dump(trials))
            logs[str(order)] = digest(file)
        return dict(plan=PLAN,feed=FEED,kernel=CODE,results=logs,checks=api.counts,credit=bound.counts,
                    source=digest(Path(__file__)),review=digest(HERE/"duty_score.py"))
    finally:
        bound.close()
        api.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
