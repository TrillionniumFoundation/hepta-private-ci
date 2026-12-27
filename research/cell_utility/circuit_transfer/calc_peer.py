"""Online one-neighbor choice with one-way feedback and serialized second moments."""
from fractions import Fraction as F
from hashlib import sha256,sha1
from pathlib import Path
import sys
import os
import json
import numpy as np
import calc_replicate as c

a,p,check = c.a,c.p,c.check
OWN = range(4)
DROPS = (-1,0,1,2,3)
KINDS = ("local","ring","all","online")
FRAMES = [(name,drop) for name in KINDS for drop in DROPS if name!="local" or drop==-1]
UPPER = np.triu_indices(a.D)
SIZE = len(UPPER[0])
BYTES = 8*(SIZE+a.D*4)


def packet(state):
    check(state.g.shape==(a.D,a.D) and state.h.shape==(a.D,4))
    check(np.isfinite(state.g).all() and np.isfinite(state.h).all())
    check(np.allclose(state.g,state.g.T,atol=1e-12,rtol=0))
    return np.concatenate((state.g[UPPER],state.h.ravel())).astype("<f8").tobytes()


def recover(data):
    check(type(data) is bytes and len(data)==BYTES,"moment size")
    vals = np.frombuffer(data,dtype="<f8")
    check(np.isfinite(vals).all(),"moment format")
    s = a.Moments()
    s.g[UPPER] = vals[:SIZE]
    s.g[(UPPER[1],UPPER[0])] = vals[:SIZE]
    s.h[:] = vals[SIZE:].reshape((-1,4))
    return s


class Trial:
    def __init__(self,k,kind,drop):
        self.k,self.kind,self.drop = k,kind,drop
        self.linked = [0]*4
        self.gain = [0]*4
        self.total,self.new,self.lost,self.wire = 0,0,0,0
        self.path = []

    def choose(self,b):
        check(len(self.path)==b)
        if not b or self.kind=="local":
            return []
        available = [i for i in OWN if i!=self.k and i!=self.drop]
        if self.kind=="all":
            return available
        if self.kind=="ring" or b<4:
            j = (self.k+(1 if self.kind=="ring" else b))%4
            return [j] if j in available else []
        good = [i for i in available if self.linked[i] and self.gain[i]>0]
        if good:
            return [max(good,key=lambda i:(F(self.gain[i],self.linked[i]),-i))]
        return []

    def observe(self,sources,ok,base):
        check(len(sources)==len(set(sources)) and not set(sources)&{self.k,self.drop})
        check(len(ok)==len(base))
        self.new += int((ok>base).sum())
        self.lost += int((ok<base).sum())
        self.total += int(ok.sum())
        self.path.append(sum(1<<k for k in sources))
        if self.kind=="online":
            check(len(sources)<=1)
            for j in sources:
                self.gain[j] += 100*int((ok-base).sum())-1
        for j in sources:
            self.linked[j] += 1

    def result(self):
        count = sum(self.linked)
        net = 100*(self.new-self.lost)-count
        check(BYTES*count==self.wire)
        if self.kind=="online":
            check(sum(self.gain)==net)
        return dict(hits=self.total,new=self.new,lost=self.lost,edges=self.path,
                    received=count,bytes=self.wire,cents=net)


def material(gsm,svamp,path):
    tasks,label = a.read(svamp)
    source = p.data(gsm)
    known = {c.norm(json.loads(v)["question"]) for file in ("train","test") for v in source[file]}
    known.update(c.norm(t+" "+q) for t,q in tasks)
    raw = path.read_bytes()
    check(len(raw)==598951 and sha1(b"blob 598951\0"+raw).hexdigest()==c.SOURCE)
    cc = json.loads(raw,parse_float=str)
    rows,_ = c.selected(cc,known)
    check(len(rows)==1491 and len(tasks)==1000)
    def cc_label(i):
        j,text = rows[i]
        gold = c.answers(cc[j])
        return [int(v in gold) for v in c.checked_actions(text)]
    return [("sv",tasks,lambda i:a.reward(tasks[i][0],label(i))),
            ("cc",[c.split(s) for _,s in rows],cc_label)]


def write_pre(path,records):
    if path:
        with path.open("xb") as stream:
            stream.write(p.canonical(records).encode("ascii"))
            stream.flush()
            os.fsync(stream.fileno())
    return p.digest(records)


def episode(order,x,truth,folder,name):
    n = len(order)
    check(sorted(order)==list(range(n)))
    people = [a.Moments() for _ in OWN]
    jobs = [[Trial(k,kind,drop) for k in OWN] for kind,drop in FRAMES]
    fixed = np.zeros((4,4),dtype=int)
    seals = []
    observed = set()
    for b in range(8):
        ids = np.asarray([i for pos,i in enumerate(order) if 8*pos//n==b],dtype=int)
        owners = ids%4
        active = [np.flatnonzero(owners==k) for k in OWN]
        pending = np.full((len(ids),len(jobs)),-1,dtype=int)
        routing = []
        for j,case in enumerate(jobs):
            peers = []
            for k,t in enumerate(case):
                received = [people[k]]
                sources = t.choose(b)
                for i in sources:
                    # Each contact transmits a fresh cumulative snapshot, with no hidden cache.
                    message = packet(people[i])
                    received.append(recover(message))
                    t.wire += len(message)
                model = a.merge(received)
                at = active[k]
                pending[at,j] = a.pick(x[ids[at]],model)
                peers.append(sources)
            routing.append(peers)
        check(np.all((pending>=0)&(pending<4)))
        path = folder/(name+str(b)+".json") if folder else None
        seals.append(write_pre(path,[ids.tolist(),routing,pending.tolist()]))
        check(not observed.intersection(ids))
        y = np.asarray([truth(int(i)) for i in ids],dtype=np.int64)
        observed.update(ids)
        check(y.shape==(len(ids),4) and np.all((y==0)|(y==1)))
        ok = y[np.arange(len(ids))[:,None],pending]
        for k,at in enumerate(active):
            for j,case in enumerate(jobs):
                case[k].observe(routing[j][k],ok[at,j],ok[at,0])
            fixed[k] += y[at].sum(axis=0)
            if b<7:
                people[k].add(x[ids[at]],y[at])
    check(len(observed)==n)
    data = {}
    for (kind,drop),job in zip(FRAMES,jobs,strict=True):
        scores = [r.result() for r in job]
        sums = {z:sum(m[z] for m in scores) for z in ["hits","new","lost","received","bytes","cents"]}
        data[kind+str(drop)] = dict(owners=scores,**sums)
    return dict(n=n,fixed=fixed.max(axis=1).tolist(),runs=data,seals=seals)


def metrics(panels,kind):
    cases = [(name,drop,v["n"],v["runs"][kind+str(drop)]) for name,v in panels.items() for drop in DROPS]
    gains = [(F(r["cents"]*10,n),name,drop) for name,drop,n,r in cases]
    owner = [(F(z["cents"]*10,n),name,drop,i) for name,drop,n,r in cases for i,z in enumerate(r["owners"])]
    worst = min(gains)
    personal = min(owner)
    contact = sum(r["received"] for name,drop,n,r in cases)
    return dict(positive=sum(q[0]>0 for q in gains),all_safe=sum(min(z["cents"] for z in r["owners"])>=0 for _,_,_,r in cases),
                floor=str(worst[0]),at=worst[1:],personal=str(personal[0]),person=personal[1:],
                count=len(cases),received=contact,bytes=contact*BYTES)


def report(gsm,svamp,path,folder=None):
    if folder:
        folder.mkdir(exist_ok=False,mode=0o700)
    out = {}
    for code,rows,truth in material(gsm,svamp,path):
        x = np.stack([a.vector(t,q) for t,q in rows])
        ids = list(range(len(rows)))
        mix = sorted(ids,key=lambda i:sha256(rows[i][0].encode()).digest())
        for tag,order in zip(c.TAGS,(ids,ids[::-1],mix),strict=True):
            name = code+"_"+tag
            out[name] = episode(order,x,truth,folder,name)
    scores = {k:metrics(out,k) for k in ("online","all","ring")}
    v = scores["online"]
    passed = v["count"]==v["positive"]==v["all_safe"] and v["bytes"]<scores["all"]["bytes"]
    return dict(metrics=scores,panels=out,frames=FRAMES,size=BYTES,passed=passed,production=False,settlement=False)


if __name__=="__main__":
    print(p.canonical(report(*map(Path,sys.argv[1:]))))
