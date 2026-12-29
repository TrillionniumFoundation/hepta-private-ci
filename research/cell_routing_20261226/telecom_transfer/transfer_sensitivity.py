"""Exploratory replay of the scored panels. No new holdout or parent gate."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import exp, fsum, log, sqrt
from pathlib import Path
import sys

from transfer_input import train, donors, check, stream, TARGET, NAMES
from transfer_score import digest, score


def key_count(rows):
    return Counter((key,label) for key,label in rows)


def nodes(input_rows):
    out = Counter()
    for (key,y),n in input_rows.items():
        for depth in range(6):
            out[key[:depth],y] += n
    return out


def probs(local, refs, key):
    out = []
    for ref in refs:
        p = .5
        for j in range(6):
            ctx = key[:j]
            a,b = local[ctx,1],local[ctx,0]
            m,s = ref.total[ctx],ref.calls[ctx]
            f = min(1,16/m) if m else 1
            p = (a+f*s+8*p)/(a+b+f*m+8)
        out.append(max(1/128,min(127/128,p)))
    return out


def risk(p,y):
    return (-log(p if y else 1-p),(p-y)**2,float((p>=.5)!=bool(y)))


def gains(x,y):
    return [a-b for a,b in zip(x,y,strict=True)]


def mean(v):
    return [fsum(c)/len(v) for c in zip(*v,strict=True)]


def gates(diff):
    return diff[0]>0 and diff[1]>0 and diff[2]>=0


def weight(wealth,p):
    t = fsum(wealth)
    return fsum(w/t*x for w,x in zip(wealth,p,strict=True))


def mix(p,alpha):
    if alpha==1: return p[1]
    if alpha==0: return p[0]
    return p[0]+alpha*(p[1]-p[0])


def variants(base,full,t,n,kind):
    pair = base,full
    return {"primary":full,"first10":mix(pair,float(t<10)),
            "inverse":mix(pair,1/(t+1)),"root":mix(pair,1/sqrt(t+1)),
            "half8":mix(pair,8/(t+8)),"by_support":mix(pair,8/(n+8)),
            "only_user":mix(pair,float(kind==0)),"only_tool":mix(pair,float(kind==1))}


def run(blocks,refs,refscore=None):
    local = Counter()
    wealth = [3,1,1,1]
    results = defaultdict(list)
    slices = defaultdict(lambda: [0,0.,0.,0.])
    bound = defaultdict(float)
    peak = defaultdict(lambda:-1e9)
    worst = 0.
    check(len(blocks)>10,"panel")
    for t,q in enumerate(blocks):
        count = sum(q.values())
        one = defaultdict(lambda:[0.,0.,0.])
        predictions = {key:probs(local,refs,key) for key,_ in q}
        for (key,y),n in q.items():
            base = predictions[key]
            support = local[key,0]+local[key,1]
            full = weight(wealth,base)
            prob = dict(enumerate(base))
            prob.update(variants(base[0],full,t,support,key[0]))
            f = n/count
            for k,x in prob.items():
                for j,v in enumerate(risk(x,y)):
                    one[k][j] += f*v
            kind = "tool" if key[0] else "user"
            size = "0" if not support else "1:7" if support<8 else "8:63" if support<64 else "64+"
            period = "early" if t<10 else "later"
            row = slices["/".join([period,kind,size])]
            row[0] += n
            for j,z in enumerate(gains(risk(base[0],y),risk(full,y))):
                row[1+j] += f*z/len(blocks)
        if refscore is not None:
            i,m,grid = refscore[t]
            check(t==i and count==m,"order")
            for model,idx in [(0,0),(1,1),(2,2),(3,3),("primary",5)]:
                worst=max(worst,max(map(abs,gains(one[model],grid[idx]))))
        for name in one:
            if type(name) is int: continue
            delta = gains(one[0],one[name])
            results[name].append(delta)
            bound[name] -= delta[0]
            peak[name] = max(peak[name],bound[name]-log(2))
        wealth = [w*exp(-one[i][0]) for i,w in enumerate(wealth)]
        local.update(nodes(q))
    check(worst<2e-12,"primary replication")
    for k in ("primary","first10","inverse","root","half8"):
        check(peak[k]<1e-10,"prefix bound")
    scorecard = {k:dict(full=mean(v),early=mean(v[:10]),late=mean(v[10:]),
                        peak_excess_over_log2=peak[k]) for k,v in results.items()}
    for j in range(3):
        check(abs(fsum(v[j+1] for v in slices.values())-scorecard["primary"]["full"][j])<2e-12,
              "decomposition")
    return dict(slices=slices,means=scorecard,max_error=worst)


def record(corpus,original):
    parent = score(original)
    check(parent==json.loads((original/"transfer_score.json").read_bytes()),"published score")
    cells,_ = train(corpus)
    baseline = {}
    order_scores = defaultdict(dict)
    for ix,name in enumerate(NAMES):
        panel,_ = stream(corpus,TARGET,ix)
        qs = {k:key_count(v) for k,v in panel.items()}
        refs = donors(cells,ix)
        frozen = json.loads((original/("transfer_"+name+".json")).read_bytes())
        baseline[name] = run(list(qs.values()),refs,frozen)
        for i in range(24):
            keys = sorted(qs,key=lambda k:sha256(("cell-reorder/"+str(i)+"/"+k).encode()).digest())
            r = run([qs[k] for k in keys],refs)
            order_scores[i][name] = {k:v["full"] for k,v in r["means"].items()}
        print(name,"complete",flush=True)
    summary = {}
    for k in baseline[NAMES[0]]["means"]:
        def select(t):
            return [s[t][k] for s in order_scores.values()]
        summary[k] = dict(panels={t:dict(avg=mean(select(t)),pass_count=sum(map(gates,select(t))),
                                          worst=min(v[0] for v in select(t))) for t in NAMES},
                          pass_all=sum(all(gates(s[t][k]) for t in NAMES) for s in order_scores.values()))
    return dict(reanalysis=True,independent_tasks=0,consumers=0,settlement=False,root=parent["run"],
                original=baseline,orders=order_scores,summary=summary,code=digest(Path(__file__)))


if __name__=="__main__":
    item = record(*map(Path,sys.argv[1:]))
    with open("sensitivity.json","x") as handle:
        print(json.dumps(item,allow_nan=False,separators=(",",":"),sort_keys=True),file=handle)
