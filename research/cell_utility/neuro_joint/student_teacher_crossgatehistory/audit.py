"""Independent per-user audit of shard provenance and complete gate traces."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from prefix import encoded
from ..student_teacher_crossreplace import audit as ref

HERE = Path(__file__).parent
check = ref.check
DOMAINS = ("airline","retail")
RULES = ("base","covered","clean","local","two")


def positive_rows(repo):
    data,panels = ref.ref.groups(repo)
    sources = panels["retail"]+panels["airline"]
    result = {}
    for i,slots in enumerate(sources):
        for j in range(3):
            for teacher in range(3):
                picked = ref.source(data,slots,teacher,j)
                result[i,teacher,j] = Counter(k for k,y in picked if y==2)
    return result


def evidence(repo,models,joins):
    by_source = positive_rows(repo)
    records,packing = [],[]
    for i,(_,_,_,hist) in enumerate(models):
        sources,_,teachers = joins[i]
        supported = defaultdict(set)
        for j,src in enumerate(sources):
            for k in by_source[src,int(teachers[j]),j]:
                supported[k].add(j)
        records.append(supported)
        row = []
        for d in DOMAINS:
            vector = 0
            for k in sorted(hist,reverse=True):
                own = any((sources[j]==0)==(d=="airline") for j in supported[k])
                vector = vector*4+2*int(len(supported[k])>=2)+int(own)
            row.append(vector.to_bytes((len(hist)+3)//4,"little").hex())
        packing.append(row)
    register = json.loads((HERE/"receive.json").read_bytes())
    check(sha256(encoded(packing)).hexdigest()==register["flags"])
    return records


def reconstruct(d,repo,models,joins,support,lock,prior):
    map0,customers = ref.archive(repo,d,models,prior)
    groups = defaultdict(list)
    for i,(ids,_,teachers) in joins.items():
        k = sum((x>0)==(d=="airline") for x in ids)
        label = {"000":"gpt","111":"claude","222":"o4"}.get(teachers,"three")
        groups[f"{k}/{label}"].append(i)
    allflags = {}
    for x,(_,forecasts) in map0.items():
        row = []
        for i,p in enumerate(forecasts):
            active = p[1][0][-1]>=F(1,5)
            pattern = support[i].get(x,set())
            current = models[i][3].get(x,Counter())
            yes = active and bool(pattern)
            pure = yes and current[0]==current[1]==0
            local = pure and any((joins[i][0][j]==0)==(d=="airline") for j in pattern)
            two = local and len(pattern)>1
            row.append(sum(map(int,(active,yes,pure,local,two))))
        allflags[x] = (sha256(bytes(row)).hexdigest(),row)
    sequence = sha256()
    n = 0
    for _,_,sessions in ref.ref.old.material(repo,d,False):
        for session in sessions:
            for x,y in ref.ref.history(d,session):
                sequence.update(encoded([n,x[1],allflags[x[1]][0]]))
                n += 1
    check(n==lock["steps"] and sequence.hexdigest()==lock["digest"])
    return groups,customers,allflags,map0


def comparison(indices,counts,scores):
    # Reconstruct aligned mass of each H probability and optimize in two ways.
    buckets = defaultdict(Counter)
    for x,(_,forecasts) in scores.items():
        for i in indices:
            q = forecasts[i][1][0][2]
            buckets[q][1] += F(counts[x,True],len(indices))
            buckets[q][0] += F(counts[x,False],len(indices))
    best = total = unrestricted = F(0)
    for q,pair in sorted(buckets.items(),reverse=True):
        gain = 4*pair[1]-pair[0]
        unrestricted += max(gain,F(0))
        total += gain
        best = max(total,best)
    return best,unrestricted


def metric(indices,customers,states,cut,counts,total):
    rates = {k:F(sum(vector[i]>=cut for i in indices),len(indices))
             for k,(_,vector) in states.items()}
    hits = Counter()
    amount = silent = actual = F(0)
    advantages = []
    for row in customers:
        n = sum(row.values())
        on = off = F(0)
        for (key,y),m in row.items():
            q = rates[key]
            amount += m*q/(n*len(customers))
            hits[y] += m*q
            off += 4*m*(y>=2)
            on += 4*m*(1-q) if y>=2 else m*q
        actual += on/(n*len(customers))
        silent += off/(n*len(customers))
        advantages.append((off-on)/n)
    best = restricted = F(0)
    for k,q in rates.items():
        if counts[k,True]*4>counts[k,False]:
            delta = 4*counts[k,True]-counts[k,False]
            best += delta
            restricted += delta*q
    saving = silent-actual
    op,hand = hits[2],hits[3]
    false = hits[0]+hits[1]
    return dict(op=op,handoff=hand,recall=(op+hand)/total,fp=false,alerts=amount,
           saving=saving,cost=actual,ceiling=best,missed=best-restricted,
           eligible_best=restricted,adverse=restricted-saving,
           fp_per_1000=1000*false/sum(sum(row.values()) for row in customers),
           per_reminder=saving/amount if amount else None,
           best=max(advantages),worst=min(advantages),tie=advantages.count(0),
           better=sum(v>0 for v in advantages),worse=sum(v<0 for v in advantages))


def confirm(groups,customers,signals,orig,report):
    total = 0
    counts = Counter()
    for row in customers:
        for (key,y),n in row.items():
            counts[key,y>=2]+=F(n,sum(row.values())*len(customers))
            total+=n*(y>=2)
    count = 0
    for label,indices in groups.items():
        low,high = comparison(indices,counts,orig)
        bounds = report["controls"][label]
        check(round(float(low),10)==bounds["monotone"] and round(float(high),10)==bounds["free"])
        for cut,name in enumerate(RULES,1):
            result = metric(indices,customers,signals,cut,counts,total)
            record = report["policies"][label][name]
            check(set(record)==set(result))
            for key,w in result.items():
                check(record[key]==(None if w is None else round(float(w),10)))
                count += 1
    return dict(controls=2*len(groups),metrics=count,positive=total)


def run(repo):
    start = process_time_ns(),perf_counter_ns()
    register = json.loads((ref.HERE/"models.json").read_bytes())
    prior = json.loads((ref.HERE/"actions.json").read_bytes())["domains"]
    raw = (HERE/"results.json").read_bytes()
    result = json.loads(raw)
    actions = (HERE/"actions.json").read_bytes()
    check(sha256(actions).hexdigest()==result["locked"])
    lock = json.loads(actions)["domains"]
    models,joins = ref.reconstruct(repo,register)
    support = evidence(repo,models,joins)
    checked = {}
    for d in DOMAINS:
        data = reconstruct(d,repo,models,joins,support,lock[d],prior[d])
        checked[d] = confirm(*data,result["domains"][d])
    return dict(verified=checked,results=sha256(raw).hexdigest()),dict(total=[
                    process_time_ns()-start[0],perf_counter_ns()-start[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
