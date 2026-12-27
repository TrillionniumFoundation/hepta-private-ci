"""Matched direct writes, single-example updates, and backprop for a fixed program selector."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import numpy as np

import calc_program as p
import calc_stream as s

check = p.check
METHODS = ("nearest","write","single","linear","residual")
FEEDBACK = ("selected","all")
DIM = 32


def describe(bid,feat,others,owner):
    same,union,r = bid
    ops = Counter(row[0] for row in r.plan)
    n = len(r.plan)
    refs = [ref for row in r.plan for ref in row[1:]]
    used = {i for tag,i in refs if tag=="x"}
    z = same/union
    agree = sum(q[2].plan==r.plan for q in others)
    ranks = [F(a,b) for a,b,_ in others]
    return [1,z,z*z,float(r.owner<0),float(r.owner==owner),float(r.owner>=0 and r.owner!=owner),
            same/len(feat.terms),same/len(r.words),len(others)/5,agree/len(others),
            float(F(same,union)==max(ranks)),z-float(max(ranks)),n/16,1/n,
            len(used)/r.width,r.width/16,len(feat.terms)/160,len(r.words)/160,
            sum(t=="c" for t,i in refs)/(2*n),sum(t=="r" for t,i in refs)/(2*n),
            *[ops[k]/n for k in "+-*/"],*[int(r.plan[-1][0]==k) for k in "+-*/"],
            float(n==1),float(n==2),float(r.width==2),float(len(used)==r.width)]


def candidates(ids,features,manual,peers):
    rows,spans,items = [],[],[]
    for j in ids:
        f = features[j]
        bids = [bid for cell in [manual,*peers] if (bid:=cell.bid(f)) is not None]
        bids.sort(key=lambda b:(-F(b[0],b[1]),b[2].index))
        left = len(items)
        for candidate in bids:
            items.append(candidate[2])
            rows.append(describe(candidate,f,bids,j%4))
        spans.append((left,len(items)))
    x = np.array(rows,dtype=np.float64).reshape(-1,DIM)
    check(np.isfinite(x).all())
    return x,spans,items


class Learner:
    def __init__(self,name,d=DIM):
        check(name in METHODS)
        self.name = name
        self.params = [np.zeros(d)]
        if name=="write":
            self.g = np.eye(d)
            self.rhs = np.zeros(d)
        if name=="residual":
            self.params += [np.random.default_rng(173).normal(size=(d,32))/np.sqrt(d),np.zeros(32)]
        if name in ("linear","residual"):
            self.m = [np.zeros_like(w) for w in self.params]
            self.v = [np.zeros_like(w) for w in self.params]
            self.t,self.samples = 0,[]

    def predict(self,x):
        if self.name=="nearest":
            return np.zeros(len(x))
        out = x@self.params[0]
        if self.name=="residual":
            out += np.tanh(x@self.params[1])@self.params[2]
        return out

    def loss(self,x,y):
        e = self.predict(x)-y
        return 0.5*(e@e+sum(np.sum(w*w) for w in self.params))

    def grad(self,x,y):
        w = self.params[0]
        e = x@w-y
        if self.name=="linear":
            return [x.T@e+w]
        check(self.name=="residual")
        a,b = self.params[1:]
        h = np.tanh(x@a)
        e += h@b
        return [x.T@e+w,x.T@((e[:,None]*b)*(1-h*h))+a,h.T@e+b]

    def update(self,x,y):
        if not len(y) or self.name=="nearest":
            return
        w = self.params[0]
        if self.name=="write":
            self.g += x.T@x
            self.rhs += x.T@y
            w += np.linalg.solve(self.g,self.rhs-self.g@w)
        elif self.name=="single":
            for a,z in zip(x,y,strict=True):
                w += a*((z-a@w)/(1+a@a))
        else:
            self.samples.append((x,y))
            u,v = (np.concatenate(q,axis=0) for q in zip(*self.samples,strict=True))
            for _ in range(32):
                self.t += 1
                for q,g,m,b in zip(self.params,self.grad(u,v),self.m,self.v,strict=True):
                    m *= 0.9
                    m += 0.1*g
                    b *= 0.999
                    b += 0.001*g*g
                    q -= 0.01*(m/(1-0.9**self.t))/(np.sqrt(b/(1-0.999**self.t))+1e-8)


def choose(student,x,spans):
    values = student.predict(x)
    return [i+int(np.argmax(values[i:k])) if k>i else -1 for i,k in spans]


def execute(ids,features,spans,items,decisions,truths,all_feedback):
    row_ids,targets,results = [],[],[]
    for j,(a,b),chosen,truth in zip(ids,spans,decisions,truths,strict=True):
        if chosen<0:
            check(b==a)
            results.append([None,0,0,0,0])
            continue
        cache = {}
        for i in range(a,b) if all_feedback else [chosen]:
            rec = items[i]
            if rec.plan not in cache:
                offer = s.predict(rec,features[j].values)
                cache[rec.plan] = (int(offer[-1]==truth),offer[3])
            row_ids.append(i)
            targets.append(cache[rec.plan][0])
        winner = items[chosen]
        hit,calls = cache[winner.plan]
        results.append([winner.index,hit,calls,sum(v[1] for v in cache.values())-calls,
                        max(v[0] for v in cache.values())])
    return row_ids,np.array(targets,dtype=np.float64),results


def verify(blocks,student):
    x,y = (np.concatenate(v) for v in zip(*blocks,strict=True))
    # Independent, tall QR/SVD least-squares path, with the ridge term as extra rows.
    target = np.linalg.lstsq(np.vstack((x,np.eye(x.shape[1]))),np.r_[y,np.zeros(x.shape[1])],rcond=None)[0]
    gap = float(np.max(np.abs(student.params[0]-target)))
    check(gap<1e-9,"ridge disagreement")
    return gap


def snapshot(rows,reference):
    check(len(rows)==s.N)
    gain = [v[1]-r[1] for v,r in zip(rows,reference,strict=True)]
    return dict(selected=p.digest(rows),correct=sum(v[1] for v in rows),calls=sum(v[2] for v in rows),
                other_calls=sum(v[3] for v in rows),new=gain.count(1),lost=gain.count(-1),
                changed=sum(v[0]!=r[0] for v,r in zip(rows,reference,strict=True)),
                owners=[sum(gain[k::4]) for k in range(4)])


def trial(raw,seals,rotation):
    order = METHODS[rotation:]+METHODS[:rotation]
    common = 0
    start = perf_counter_ns()
    f = list(map(p.features,s.queries(raw["test"])))
    manual,_ = s.public_training(raw["train"])
    peers = [s.Cell(i) for i in range(4)]
    common += perf_counter_ns()-start
    keys = [(a,k) for a in FEEDBACK for k in order]
    learners = {key:Learner(key[1]) for key in keys}
    clock = {key:[0,0,0] for key in keys}
    results = {key:[] for key in keys}
    checks = {k:[] for k in FEEDBACK}
    errors = []
    panels,plans = [],[]
    for b in range(8):
        ids = [j for j in range(s.N) if 8*j//s.N==b]
        start = perf_counter_ns()
        x,spans,items = candidates(ids,f,manual,peers)
        common += perf_counter_ns()-start
        panels.append([len(ids),len(x),sum(a!=z for a,z in spans)])
        picks = {}
        for key in keys:
            start = perf_counter_ns()
            picks[key] = choose(learners[key],x,spans)
            clock[key][0] += perf_counter_ns()-start
        plans.append(p.digest([[a,k,picks[a,k]] for a in FEEDBACK for k in METHODS]))
        # No current output, current proposal result or current label is read above this line.
        before = json.loads((seals/("batch%d.json"%b)).read_bytes())
        chosen = picks["selected","nearest"]
        for j,i,(index,offers) in zip(ids,chosen,before,strict=True):
            check(j==index)
            check(p.canonical(None if i<0 else s.predict(items[i],f[j].values))==p.canonical(offers[3]),"anchor")
        truths = [str(p.final(json.loads(raw["test"][j+1])["answer"])) for j in ids]
        for key in keys:
            a,k = key
            start = perf_counter_ns()
            idx,y,served = execute(ids,f,spans,items,picks[key],truths,a=="all")
            clock[key][1] += perf_counter_ns()-start
            results[key].extend(served)
            if b==7:
                continue
            if k!="nearest":
                start = perf_counter_ns()
                design = x[idx]
                learners[key].update(design,y)
                clock[key][2] += perf_counter_ns()-start
                if k=="write":
                    checks[a].append((design,y))
                    errors.append(verify(checks[a],learners[key]))
        if b<7:
            start = perf_counter_ns()
            for j,truth in zip(ids,truths,strict=True):
                k = j%4
                demo = json.loads(raw["example_model_solutions"][j+1])[p.TEACHERS[k]]["solution"]
                program,_ = p.lesson(f[j],demo,F(truth),model=True)
                if program is not None:
                    peers[k].add(s.unit(j,k,f[j],program))
            common += perf_counter_ns()-start
    check(len(errors)==14 and all(np.isfinite(v).all() for w in learners.values() for v in w.params))
    refs = results["selected","nearest"]
    oracle = sum(v[4] for v in results["all","nearest"])
    score = {a:{k:snapshot(results[a,k],refs) for k in METHODS} for a in FEEDBACK}
    check(score["selected"]["nearest"]["correct"]==67)
    for k in METHODS:
        check(oracle==sum(v[4] for v in results["all",k]))
        check(sum(v[2]+v[3] for v in results["all",k])==sum(v[2]+v[3] for v in results["all","nearest"]))
    stable = dict(scores=score,sealed=plans,oracle=oracle,panels=panels)
    timing = dict(common=common,order=list(order),parts={a:{k:clock[a,k] for k in METHODS} for a in FEEDBACK})
    return stable,timing,max(errors)


def summarize(stable,times):
    rows = {}
    for a in FEEDBACK:
        m = {}
        for k in METHODS:
            values = [t["parts"][a][k] for t in times]
            m[k] = [int(median(v[2] for v in values)),int(median(sum(v)+t["common"] for v,t in zip(values,times,strict=True)))]
        reward = stable["scores"][a]
        direct = reward["write"]
        better = direct["correct"]>reward["nearest"]["correct"] and min(direct["owners"])>=0
        match = all(direct["correct"]>=reward[k]["correct"] for k in ("linear","residual"))
        speed = all(m["write"][1]<m[k][1] for k in ("linear","residual"))
        rows[a] = dict(medians=m,improves=better,quality=match,time=speed,passed=better and match and speed)
    return rows


def report(root,seals):
    check(all(os.getenv(k)=="1" for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS")),"threads")
    raw = p.data(root)
    log = (p.HERE/"calc_stream.json").read_bytes()
    check(sha256(log).hexdigest()=="a759543f07d21178459f538f7209ee9207d0646228f916b90211ad4f074c3a3f")
    for b,r in enumerate(json.loads(log)["rounds"]):
        check(sha256((seals/("batch%d.json"%b)).read_bytes()).hexdigest()==r["seal"])
    times,err = [],[]
    for run in range(5):
        stable,timing,delta = trial(raw,seals,run)
        if run:
            check(previous==stable,"repeat")
        previous = stable
        times.append(timing)
        err.append(delta)
    summary = summarize(stable,times)
    return stable|dict(numpy=np.__version__,timing_ns=times,summary=summary,max_weight_gap=max(err),
                       passed=all(r["passed"] for r in summary.values()),production=False)


if __name__=="__main__":
    print(p.canonical(report(*map(Path,sys.argv[1:]))))
