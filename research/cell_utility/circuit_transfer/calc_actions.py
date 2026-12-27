"""Online arithmetic routing with removable moment contributions and action-specific rewards."""
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from math import sqrt
from pathlib import Path
import re
import sys
import zlib

import numpy as np

import calc_program as p

check = p.check
D = 257
SLOTS = range(4)
MODES = ("base","past","local","joint","only","body","adam","drop0","drop1","drop2","drop3")
PIN = "aad093525105c6331581d7082250b9c22578271e"


def vector(body,question):
    row = np.zeros(D)
    row[-1] = 1
    for group,text in (("b",body),("q",question)):
        words = ["#" if w[0].isdigit() else w for w in p.TOKEN.findall(text.lower())]
        terms = set(words) | {a+" "+b for a,b in zip(words,words[1:])}
        if group=="b":
            terms.add("width"+str(words.count("#")))
        for word in sorted(terms):
            h = zlib.crc32((group+" "+word).encode())
            row[h%256] += (-1 if h&(1<<31) else 1)/sqrt(len(terms))
    return row


def actions(body):
    raw = re.findall(p.DIGITS,body)
    if len(raw)<2:
        return [None]*4
    a,b = map(p.scalar,raw[:2])
    return [abs(a-b),a+b,a*b,max(a,b)/min(a,b) if min(a,b) else None]


def reward(body,target):
    return [int(z==target) for z in actions(body)]


def read(path):
    raw = path.read_bytes()
    check(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==PIN)
    src = json.loads(raw,parse_float=str)
    return [(v["Body"],v["Question"]) for v in src],lambda i:F(src[i]["Answer"])


class Moments:
    def __init__(self,d=D):
        self.g = np.zeros((d,d))
        self.h = np.zeros((d,4))

    def add(self,x,y):
        self.g += x.T@x
        self.h += x.T@y


def merge(states,exclude=None):
    use = [z for i,z in enumerate(states) if i!=exclude]
    g = sum(z.g for z in use)
    h = sum(z.h for z in use)
    return np.linalg.solve(g+np.eye(len(g)),h)


class Selected:
    def __init__(self,d=D):
        self.g = np.array([np.eye(d)]*4)
        self.h = np.zeros((4,d))

    def add(self,x,choices,visible):
        check(len(x)==len(choices)==len(visible) and visible.ndim==1)
        for k in SLOTS:
            use = choices==k
            self.g[k] += x[use].T@x[use]
            self.h[k] += x[use].T@visible[use]

    def solve(self):
        return np.column_stack([np.linalg.solve(self.g[k],self.h[k]) for k in SLOTS])


class Adam:
    def __init__(self,d=D):
        self.w = np.zeros((d,4))
        self.m,self.v = np.zeros_like(self.w),np.zeros_like(self.w)
        self.t = 0

    def train(self,x,y):
        for _ in range(32):
            self.t += 1
            g = x.T@(x@self.w-y)+self.w
            self.m = 0.9*self.m+0.1*g
            self.v = 0.999*self.v+0.001*g*g
            self.w -= 0.01*(self.m/(1-0.9**self.t))/(np.sqrt(self.v/(1-0.999**self.t))+1e-8)


def pick(x,w):
    return np.argmax(np.round(x@w,12),axis=1)


def verify(model,x,previous,labels,now):
    expected = np.linalg.solve(np.eye(x.shape[1])+x[previous].T@x[previous],x[previous].T@labels[previous])
    check(np.allclose(model,expected,atol=1e-10,rtol=0),"rebuild")
    check(np.array_equal(pick(x[now],model),pick(x[now],expected)),"rebuild choices")


def assess(order,x,body,records,label):
    n = len(order)
    check(n%8==0 and sorted(order)==list(range(n)))
    states = [Moments() for _ in SLOTS]
    partial,ablation,adam = Selected(),Moments(),Adam()
    y = np.zeros((n,4))
    done = np.zeros(n,dtype=bool)
    log = {k:np.full(n,-1,dtype=int) for k in MODES}
    seals = []
    for batch in range(8):
        start,end = n*batch//8,n*(batch+1)//8
        past,now = np.array(order[:start],dtype=int),np.array(order[start:end],dtype=int)
        owners = now%4
        check(done.sum()==len(past) and not done[now].any())
        joint = merge(states)
        verify(joint,x,past,y,now)
        local = [merge([q]) for q in states]
        log["base"][now] = 0
        log["past"][now] = np.argmax(y[past].sum(axis=0))
        log["joint"][now] = pick(x[now],joint)
        log["body"][now] = pick(body[now],merge([ablation]))
        log["only"][now] = pick(x[now],partial.solve())
        log["adam"][now] = pick(x[now],adam.w)
        for k in SLOTS:
            at = now[owners==k]
            log["local"][at] = pick(x[at],local[k])
            w = merge(states,k)
            verify(w,x,past[past%4!=k],y,now[owners!=k])
            # A supplier loses only external edges. Its own board keeps all incoming bids.
            log["drop%d"%k][now] = pick(x[now],w)
            log["drop%d"%k][at] = log["joint"][at]
        check(all((log[v][now]>=0).all() for v in MODES))
        seals.append(p.digest([[int(j),[int(log[k][j]) for k in MODES]] for j in now]))
        for j in now:
            y[j] = reward(records[j][0],label(int(j)))
        done[now] = True
        if batch==7:
            break
        for k in SLOTS:
            idx = now[owners==k]
            states[k].add(x[idx],y[idx])
        ablation.add(body[now],y[now])
        z = log["only"][now]
        partial.add(x[now],z,y[now,z])
        seen = order[:end]
        adam.train(x[seen],y[seen])
    hits = {k:y[np.arange(n),v].astype(int) for k,v in log.items()}
    table = {}
    for name,v in hits.items():
        delta = v-hits["base"]
        spent = n if name in ("base","only") else n+3*(n*7//8)
        table[name] = dict(hits=int(v.sum()),calls=spent,net_200=int(v.sum())*200-spent,
            new=int((delta>0).sum()),lost=int((delta<0).sum()),
            receiver=[int(v[k::4].sum()) for k in SLOTS],
            chosen=np.bincount(log[name],minlength=4).tolist())
    gain = table["joint"]["hits"]-table["base"]["hits"]
    passed = (gain>0 and table["joint"]["hits"]>max(table[k]["hits"] for k in ("past","local")) and
              all(table["joint"]["receiver"][k]>=table["base"]["receiver"][k] for k in SLOTS))
    return dict(results=table,seals=seals,passed=passed,oracle=int(y.max(axis=1).sum()),
                signed_break_even=str(F(gain,3*(n*7//8))),
                worst_exit=min(table["drop%d"%k]["hits"] for k in SLOTS)-table["local"]["hits"])


def report(path):
    records,target = read(path)
    x = np.stack([vector(*row) for row in records])
    body = np.stack([vector(a,"") for a,_ in records])
    ids = list(range(len(records)))
    hashed = sorted(ids,key=lambda k:sha256(records[k][0].encode()).digest())
    panels = {k:assess(order,x,body,records,target) for k,order in
              (("source",ids),("reverse",ids[::-1]),("shuffled",hashed))}
    check(all(w["oracle"]==445 and w["results"]["base"]["hits"]==232 for w in panels.values()))
    return dict(panels=panels,passed=all(w["passed"] for w in panels.values()),
                joint_checks=24,external_exit_checks=24*3*len(ids)//8,production=False,settlement=False)


if __name__=="__main__":
    print(p.canonical(report(Path(sys.argv[1]))))
