"""First-use coordinates for monotone streams of public training episodes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns

import numpy as np

import matched_update as m
from matched_update import r,z,require,D
from rolling import f,e

METHODS = ("active_direct","active_recursive","packed_direct","packed_recursive")


def resize(a,width,columns=None,regularize=False):
    if columns is not None:
        value = np.zeros((width,len(columns)),a.dtype)
        dst = [i for i,j in enumerate(columns) if j>=0]
        value[:len(a),dst] = a[:,[columns[i] for i in dst]]
    else:
        value = np.zeros((width,width),a.dtype)
        value[:len(a),:len(a)] = a
        if regularize:
            extra = np.arange(len(a),width)
            value[extra,extra] = 0.25
    return value


class Packed:
    suggest = r.Online.suggest

    def __init__(self,mode):
        require(mode in METHODS[2:],"packed kind")
        self.recursive = mode.endswith("recursive")
        self.map = {}
        self.labels = e.ORIGINAL
        self.indices = np.array([],dtype=np.int64)
        self.g = np.zeros((0,0),np.int64)
        self.h = np.zeros((0,len(self.labels)),np.int64)
        self.q = np.zeros((D,len(self.labels)),np.int64)
        self.w = self.h.astype(float) if self.recursive else None
        self.p = self.g.astype(float) if self.recursive else None
        self.rows = 0
        self.clock = 0
        self.timing = Counter()

    def canonical(self):
        g = np.zeros((D,D),np.int64)
        h = np.zeros_like(self.q)
        g[np.ix_(self.indices,self.indices)] = self.g
        h[self.indices] = self.h
        return g,h

    def update(self,seq,packets):
        require(type(seq) is int and seq==self.clock and self.rows+len(packets)<=65536,"episode")
        names = [p.event.name for p in packets]
        labels = e.ORIGINAL+tuple(sorted((set(self.labels)|set(names))-set(e.ORIGINAL)))
        require(len(labels)<=78,"labels")
        table = f.repair(list(self.map)+names+[n for p in packets for n in p.history])
        moved = sum(table[k]!=j for k,j in self.map.items())
        x = f.select(f.design(packets,table),"CT").astype(float)
        y = np.zeros((len(packets),len(labels)))
        if len(x):
            y[np.arange(len(x)),[labels.index(n) for n in names]] = 1
        tic = process_time_ns()
        if moved:
            take = r.remap(self.map,table)
            self.indices = np.argsort(take)[self.indices]
        new = x.any(axis=0)
        new[self.indices] = False
        add = np.flatnonzero(new)
        old = len(self.indices)
        n = old+len(add)
        require(n>0,"first episode")
        if n>old:
            self.indices = np.concatenate([self.indices,add])
            self.g = resize(self.g,n)
            if self.recursive:
                self.p = resize(self.p,n,regularize=True)
            self.timing["grows"] += 1
        if n>old or labels!=self.labels:
            prior = {k:i for i,k in enumerate(self.labels)}
            order = [prior.get(k,-1) for k in labels]
            self.h = resize(self.h,n,order)
            if self.recursive:
                self.w = resize(self.w,n,order)
            self.timing["column_resizes"] += 1
        x = x[:,self.indices]
        self.timing["layout"] += process_time_ns()-tic
        self.g += np.rint(x.T@x).astype(np.int64)
        self.h += np.rint(x.T@y).astype(np.int64)
        a = self.g.copy()
        a.flat[::n+1] += 4
        start = process_time_ns()
        if self.recursive:
            if len(x):
                self.p,self.w = r.recursive(self.p,self.w,x,y)
            w = self.w
        else:
            w = r.chol(a,self.h)
        end = process_time_ns()
        q,norm = r.attempt(a,self.h,w)
        self.timing["kernel"] += end-start
        self.timing["validation"] += process_time_ns()-end
        retry = q is None
        if retry:
            w = r.chol(a,self.h)
            if self.recursive:
                self.w = w
            q,norm = r.attempt(a,self.h,w)
        require(q is not None,"publication")
        self.q = np.zeros((D,len(labels)),np.int64)
        self.q[self.indices] = q
        self.map,self.labels = table,labels
        self.clock += 1
        self.rows += len(packets)
        return dict(moved=moved,active=n,retry=int(retry),residual=norm,solve=process_time_ns()-start)


def trial(method,stream,truth):
    compact = method.startswith("packed")
    agent = Packed(method) if compact else m.Matched(method)
    counter,clock = Counter(),Counter()
    receipt = sha256()
    for i,(ep,want) in enumerate(zip(stream,truth,strict=True)):
        pred,data = r.transaction(agent,i,ep)
        expected,labels,table,g,h,q = want
        gram,rhs = agent.canonical() if compact else (agent.g,agent.h)
        require((z.digest(gram),z.digest(rhs),agent.labels,agent.map)==(g,h,labels,table),"prefix")
        counter["positions"] += len(ep)
        counter["episodes"] += 1
        counter["active_total"] += data["active"]
        counter["moves"] += data["moved"]
        counter["coefficients"] += q.size
        counter["fallback"] += data["retry"]
        counter["different"] += int((q!=agent.q).sum())
        counter["predictions_changed"] += sum(a!=b for a,b in zip(pred,expected,strict=True))
        counter["peak"] = max(counter["peak"],sum(x.nbytes for x in vars(agent).values()
                                                  if isinstance(x,np.ndarray)))
        for k in z.CLOCKS:
            clock[k] += data[k]
        receipt.update(bytes([data["retry"]]))
        receipt.update(z.digest(agent.q).encode())
        receipt.update(json.dumps(pred).encode())
    for k in ("kernel","validation","selection","layout"):
        clock[k] = agent.timing[k]
    for k in ("grows","column_resizes"):
        counter[k] = agent.timing[k]
    return dict(counter,digest=receipt.hexdigest()),dict(clock)


def run(tele,folder,n=6):
    original = json.loads(Path(z.__file__).with_name("rolling_time.json").read_bytes())
    results = []
    for topic,target,stream in z.streams(tele,folder):
        expected = original["streams"][len(results)]
        require((topic,target)==(expected["held"],expected["target"]),"order")
        truth,_ = z.reference(topic,target,stream)
        ref = expected["methods"]["direct"]["results"]["digest"]
        values = {}
        for order in m.ORDERS:
            for rank,index in enumerate(order):
                method = METHODS[index]
                report,clock = trial(method,stream,truth)
                v = values.setdefault(method,dict(result=report,clock=[]))
                require(report==v["result"],"repeat")
                v["clock"].append(dict(rank=rank,**clock))
        results.append(dict(topic=topic,target=target,methods=values,
                            aligned=all(v["result"]["digest"]==ref for v in values.values())))
        if len(results)>=n:
            break
    return dict(operators=METHODS,streams=results,orders=m.ORDERS,production=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
