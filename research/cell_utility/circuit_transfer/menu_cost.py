"""Fixed public projection benchmark. No network, model retrieval, or real agent traffic."""
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter_ns
import sys
import json
import os
import numpy as np
import menu_three as t

m = t.m
STEPS = (1,2,4,8,16,32,40,60,80)
METHODS = ("direct",)+tuple(f"{op}{n}" for op in ("ce","lin") for n in STEPS)


def inputs(base,more):
    files = t.inputs(base,more)
    panel = files["massive_panel"]
    ids,lang,y = m.layout(panel)
    cat = np.array(panel["owners"])
    options = [np.flatnonzero(cat==d) for d in range(18)]
    accept = np.zeros((2,m.DEV),bool)
    features = {}
    for teacher in "msq":
        x,(_,actions) = m.teacher(files,teacher,options)
        if teacher=="m":
            features["m"] = x
        accepted = actions[:m.N]
        accept[0,:m.N] |= cat[accepted]==cat[y[:m.N]]
        accept[1,:m.N] |= accepted==y[:m.N]
    features["e"] = np.column_stack((m.unpack(files,"e","features")/31,np.ones(m.SIZE)))
    groups = {}
    for name,sizes in (("msq",(226,114)),("labels_msq",(698,586))):
        accept[:,m.N:] = name.startswith("labels")
        a,b = (np.flatnonzero(row) for row in accept)
        m.check((len(a),len(b))==sizes)
        for key,x in features.items():
            groups[name+"/"+key] = (x[:m.DEV],y[:m.DEV],a,b,x[m.DEV:],cat)
    return groups,(ids[m.DEV:],lang[m.DEV:],y[m.DEV:])


def fit(x,y,rows,k,key):
    a = x[rows]
    t = np.eye(k)[y[rows]]
    dim = a.shape[1]
    if key=="direct":
        return (np.linalg.solve(4*np.eye(dim)+a.T@a,a.T@t),)
    ce = key.startswith("ce")
    if ce:
        rng = np.random.default_rng(9300)
        w = [rng.normal(size=(dim,32))/np.sqrt(dim),rng.normal(size=(32,k))/np.sqrt(32),np.zeros(k)]
    else:
        w = [np.zeros((dim,k))]
    mu,nu = [[np.zeros_like(u) for u in w] for _ in (0,1)]
    for step in range(1,int(key[2:] if ce else key[3:])+1):
        if ce:
            h = np.tanh(a@w[0])
            s = h@w[1]+w[2]
            p = np.exp(s-s.max(axis=1,keepdims=True))
            d = (p/p.sum(axis=1,keepdims=True)-t)/len(a)
            grad = [a.T@((d@w[1].T)*(1-h*h)),h.T@d,d.sum(axis=0)]
        else:
            grad = [a.T@(a@w[0]-t)+4*w[0]]
        for j,g in enumerate(grad):
            mu[j] = .9*mu[j]+.1*g
            nu[j] = .999*nu[j]+.001*g*g
            w[j] -= .02*(mu[j]/(1-.9**step))/(np.sqrt(nu[j]/(1-.999**step))+1e-8)
    return tuple(w)


def predict(x,w):
    return x@w[0] if len(w)==1 else np.tanh(x@w[0])@w[1]+w[2]


def run(data,key):
    x,y,a,b,q,cat = data
    start = perf_counter_ns()
    domain = fit(x,cat[y],a,18,key)
    intent = fit(x,y,b,60,key)
    mid = perf_counter_ns()
    decision = m.compose(predict(q,domain),predict(q,intent),cat)
    stop = perf_counter_ns()
    return decision,(mid-start,stop-mid)


def collect(groups,reps=10):
    actions = {}
    times = {}
    for name,data in groups.items():
        actions[name] = {}
        times[name] = {key:[] for key in METHODS}
        for j in range(-1,reps):
            for key in METHODS if j%2==0 else METHODS[::-1]:
                selected,ns = run(data,key)
                if j<0:
                    actions[name][key] = selected
                else:
                    m.check(np.array_equal(selected,actions[name][key]))
                    times[name][key].append(ns)
    return actions,times


def paired(delta):
    # One coin per source identifier. Zero-valued groups cancel exactly.
    freq = Counter({0:1})
    for d in delta:
        if not d:
            continue
        alt = Counter()
        for u,n in freq.items():
            alt[u+int(d)] += n
            alt[u-int(d)] += n
        freq = alt
    val = int(sum(delta))
    tail = sum(n for u,n in freq.items() if abs(u)>=abs(val))
    total = sum(freq.values())
    return dict(delta=val,tail=tail,total=total,bonferroni=min(1,4*tail/total),
                histogram={str(i):int(c) for i,c in sorted(Counter(delta).items())})


def summarize(actions,labels):
    ids,lang,y = labels
    new = lang>=4
    source,index,n = np.unique(ids[new],return_inverse=True,return_counts=True)
    m.check(len(source)==232 and (n==6).all())
    prior = json.loads((m.HOME/"menu_three.json").read_bytes())["results"]
    reference = json.loads((m.HOME/"menu_objective.json").read_bytes())["scores"]
    result = {}
    for name,table in actions.items():
        mode,enc = name.split("/")
        scores = {k:np.bincount(lang[v==y],minlength=10).tolist() for k,v in table.items()}
        m.check(scores["ce80"]==reference[name+"/column/ce/step"])
        m.check(scores["direct"]==prior[mode][enc]["scores"]["direct_step"])
        a = (table["direct"]==y)[new]
        b = (table["ce80"]==y)[new]
        d = np.bincount(index,weights=a.astype(int)-b.astype(int)).astype(int)
        counts = [int((a&~b).sum()),int((b&~a).sum())]
        m.check(int(d.sum())==counts[0]-counts[1])
        result[name] = dict(scores=scores,paired=paired(d),wins=counts)
    return result


def quartiles(v):
    low = sorted(v)
    m.check(len(low)==10 and low[0]>0)
    return [median(low[:5]),median(low),median(low[5:])]


def timing(times):
    report = {}
    for name,rows in times.items():
        out = {}
        for key,row in rows.items():
            out[key] = [quartiles(z) for z in zip(*[(a,b,a+b) for a,b in row])]
        report[name] = out
    return report


def measure(base,extra,seal=None):
    groups,labels = inputs(base,extra)
    actions,times = collect(groups)
    encoded = {name:{k:v.tolist() for k,v in row.items()} for name,row in actions.items()}
    if seal is not None:
        with seal.open("xb") as f:
            f.write(m.encode(encoded))
            f.flush()
            os.fsync(f.fileno())
    return dict(result=summarize(actions,labels),actions=m.digest(encoded),
                ns=times,quartiles=timing(times),production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(measure(*map(Path,sys.argv[1:]))).decode())
