"""Three controls for request count, eligible count, and exact source question identity."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import calc_program as p
from calc_stream import N,queries,unit,predict

check = p.check
PANELS = ("requested","accepted","same_question")
POLICIES = tuple("fixed%d"%i for i in range(4))+tuple("rotate%d"%i for i in range(4))


def choose(i,k):
    return k if k<4 else (i+k-4)%4


def thin(ids,m):
    n = len(ids)
    check(0<=m<=n)
    return [ids[((2*k+1)*n)//(2*m)] for k in range(m)]


def libraries(pool):
    raw = [[j for j,records in enumerate(pool) if records[choose(j,k)] is not None] for k in range(8)]
    minimum = min(map(len,raw))
    common = [j for j,records in enumerate(pool) if all(records)]
    return (raw,[thin(ids,minimum) for ids in raw],[common for _ in range(8)])


def compatible(pool,f):
    scores = []
    for j,records in enumerate(pool):
        source = next((r for r in records if r is not None),None)
        if source is None or source.width!=len(f.values):
            continue
        t = len(source.words & f.terms)
        if t:
            scores.append((-F(t,len(source.words)+len(f.terms)-t),j))
    return [j for _,j in sorted(scores)]


def law(order,pool):
    # The archive chooses one teacher per historical request, shared across future tasks.
    # Marginalize one query. Later use linearity of expectation across dependent queries.
    remaining = F(1)
    mass = []
    for j in order:
        part = remaining/4
        for k,record in enumerate(pool[j]):
            if record is not None:
                mass.append((j,k,part))
                remaining -= part
        if not remaining:
            break
    check(remaining>=0 and sum(v for _,_,v in mass)+remaining==1)
    return mass,remaining


def prepare(pool):
    groups = libraries(pool)
    selected = [set(s) for group in groups for s in group]
    check(all(len(ids)==len(s) for ids,s in zip([ids for g in groups for ids in g],selected,strict=True)))
    return selected


def propose(pool,selected,f):
    priority = compatible(pool,f)
    cache = {}
    def execute(j,k):
        if (j,k) not in cache:
            cache[j,k] = predict(pool[j][k],f.values)
        return cache[j,k]
    fixed = []
    for arm,ids in enumerate(selected):
        i = next((j for j in priority if j in ids),None)
        fixed.append(None if i is None else execute(i,choose(i,arm%8)))
    check(len({r[0] if r else None for r in fixed[16:]})==1)
    weighted,abstain = law(priority,pool)
    optional = [(str(w),execute(j,k)) for j,k,w in weighted]
    return fixed,optional,str(abstain)


def value(offer,truth):
    if offer is None:
        return (0,0,0,0)
    return (1,int(offer[4] is not None),int(offer[4]==truth),offer[3])


def layer(rows):
    check(len(rows)==N)
    z = {}
    for i,name in enumerate(PANELS):
        base = 8*i
        views = [r[base:base+8] for r in rows]
        table = [list(map(sum,zip(*(r[k] for r in views),strict=True))) for k in range(8)]
        delta = []
        for k in range(4):
            a = [v[4][2]-v[k][2] for v in views]
            by = [sum(a[j::4]) for j in range(4)]
            delta.append([a.count(1),a.count(-1),by])
        best = max(v[2] for v in table[:4])
        winners = [k for k,v in enumerate(table[:4]) if v[2]==best]
        ok = bool(table[4][2]>best and all(min(delta[k][2])>=0 for k in winners))
        z[name] = dict(scores=dict(zip(POLICIES,table,strict=True)),rotate_minus_fixed=delta,best_fixed=winners,
                       mean_rotate=str(F(sum(v[2] for v in table[4:]),4)),passed=ok)
    return z


def replay(root,seals):
    data = p.data(root)
    old = (p.HERE/"calc_stream.json").read_bytes()
    check(sha256(old).hexdigest()=="a759543f07d21178459f538f7209ee9207d0646228f916b90211ad4f074c3a3f")
    anchor = json.loads(old)
    texts = queries(data["test"])
    pool,rows,batches = [],[],[]
    extra = [F(0) for _ in range(4)]
    counts = [Counter() for _ in range(4)]
    for b in range(8):
        ids = [j for j in range(N) if 8*j//N==b]
        check(len(pool)==ids[0])
        selected = prepare(pool)
        forecasts = [(j,*propose(pool,selected,p.features(texts[j]))) for j in ids]
        seal = p.digest(forecasts)
        oldbatch = (seals/("batch%d.json"%b)).read_bytes()
        check(sha256(oldbatch).hexdigest()==anchor["rounds"][b]["seal"])
        for (j,offers,_,_),(h,prior) in zip(forecasts,json.loads(oldbatch),strict=True):
            check(j==h and p.canonical(offers[4])==p.canonical(prior[1]),"original selection")
        for j,offers,optional,abstain in forecasts:
            check(len(pool)==j)
            ref = json.loads(data["test"][j+1])
            demos = json.loads(data["example_model_solutions"][j+1])
            check(texts[j]==ref["question"]==demos["question"])
            truth = p.final(ref["answer"])
            rows.append([value(v,str(truth)) for v in offers])
            check(sum(F(w) for w,_ in optional)+F(abstain)==1)
            for w,v in optional:
                for i,n in enumerate(value(v,str(truth))):
                    extra[i] += F(w)*n
            f = p.features(texts[j])
            records = []
            for k,key in enumerate(p.TEACHERS):
                plan,status = p.lesson(f,demos[key]["solution"],truth,model=True)
                counts[k][status] += 1
                records.append(unit(j,k,f,plan) if plan is not None else None)
            pool.append(records)
        check(seal==p.digest(forecasts))
        batches.append(dict(before=ids[0],eligible=[len(s) for s in selected[:8]],
                      thinned=len(selected[8]),common=len(selected[16]),predictions=seal))
    res = layer(rows)
    check(res["requested"]["scores"]["rotate0"]==anchor["total"]["shared"][1:5])
    return dict(lessons=counts,batches=batches,panels=res,uniform=list(map(str,extra)),
                matched=N,passed=all(v["passed"] for v in res.values()),production=False)


if __name__=="__main__":
    print(p.canonical(replay(*map(Path,sys.argv[1:]))))
