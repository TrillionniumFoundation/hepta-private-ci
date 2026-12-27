"""Audit suffix coverage by cutting raw histories relative to earlier prefixes."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from prefix import encoded,root
from ..student_teacher_crossmemory import audit as base

check = base.check
HERE = Path(__file__).parent
DEPTHS = ("H","S1","S2","S4","S8","R")
MODES = ("seen","positive","distinct","local")
O,Z = F(1),F(0)


def split(rows):
    history = []
    out = []
    for x,y in rows:
        prefix = x[2]
        check(not history or prefix.startswith(history[-1]))
        rows_i = [x[1]]
        for d in (1,2,4,8):
            if len(history)>=d:
                rows_i.append((x[1],1,prefix[len(history[-d]):]))
            else:
                rows_i.append((x[1],0,prefix))
        out.append((rows_i+[prefix],y))
        history.append(prefix)
    return out


def fresh(repo):
    pool,sets = base.groups(repo)
    panels = sets["retail"]+sets["airline"]
    tags = {}
    g = base.old.g
    _,air,_,_ = g.inventory(repo,g.environment(repo)[1])
    _,_,_,retail,_ = g.host.load(repo)
    for d in ("airline","retail"):
        for slot,_,eps in base.old.material(repo,d,True):
            key = root(["post-tool-matched-1",d,*slot])
            tags[key] = d,air[slot[0]].owner if d=="airline" else retail[slot[0]]
    lectures = {}
    for i,labels in enumerate(panels):
        for t in range(3):
            for j in range(3):
                shard = []
                for pos in range(j,24,3):
                    _,key = labels[pos]
                    keys = [code for _,code in labels]
                    n = keys.count(key)
                    sequence = split(pool[key][t])
                    chosen = int((F(1,2)+keys[:pos].count(key))*len(sequence)/n)
                    shard.append((tags[key],*sequence[chosen]))
                lectures[i,t,j] = shard
    return lectures


def support(repo):
    locked = json.loads((HERE/"support.json").read_bytes())
    shards = fresh(repo)
    available = {i:[[Counter() for t in range(5)] for k in DEPTHS] for i in range(4)}
    count = Counter()
    for panel in range(1,14):
        for mask in range(8):
            src = [panel if (mask>>j)%2 else 0 for j in range(3)]
            index = sum(x>0 for x in src)
            for assignment in permutations(range(3)):
                count[index] += 1
                rows = [item for j,t in enumerate(assignment) for item in shards[src[j],t,j]]
                for depth,stats in enumerate(available[index]):
                    observed = set()
                    helpful = defaultdict(set)
                    for owner,ids,y in rows:
                        code = ids[depth]
                        observed.add(code)
                        if y>=2:
                            helpful[code].add(owner)
                    stats[0].update(observed)
                    stats[1].update(set(helpful))
                    stats[2].update(k for k,a in helpful.items() if len(a)>=2)
                    for d,name in enumerate(("airline","retail")):
                        stats[3+d].update(k for k,a in helpful.items() if any(row[0]==name for row in a))
    for i,tables in available.items():
        control = locked["grouped"][str(i)]
        check(count[i]==control["count"])
        for layer,flags in enumerate(tables):
            items = [(repr(k),[row[k] for row in flags]) for k in sorted(flags[0])]
            check(sha256(encoded(items)).hexdigest()==control["index"][layer]["signature"])
    return available,count


def raw(repo,d):
    obs = defaultdict(list)
    for _,name,sessions in base.old.material(repo,d,False):
        for ep in sessions:
            obs[name].extend(split(base.history(d,ep)))
    return obs


def proof(rows,rates,claim):
    reduced = [[q*r for q,r in zip(row,rates,strict=True) if r] for row in rows]
    check(base.sign([rates,reduced])==claim["proof"])
    n = len(rows)
    cols = list(zip(*reduced,strict=True))
    m = len(cols)
    check(m==claim["matched"])
    primal = dict(claim["primal"])
    dual = dict(claim["dual"])
    check(all(0<=i<m and 0<F(q)<=1 for i,q in primal.items()))
    check(all(0<=i<n and F(q)>0 for i,q in dual.items()))
    gains = [sum((F(q)*row[i] for i,q in primal.items()),Z) for row in reduced]
    check(min(gains)>=0 and sum(x>0 for x in gains)==claim["beneficiaries"])
    low = sum(gains,Z)/n
    upper = Z
    for col in cols:
        term = sum(col,Z)/n+sum(F(q)*col[i] for i,q in dual.items())
        upper += max(term,Z)
    check(upper==F(claim["fair"])==low)
    check(sum((max(Z,sum(col,Z)/n) for col in cols),Z)==F(claim["gross"]))


def certify(d,users,authority,count,registered):
    tested = 0
    for i,level in enumerate(DEPTHS):
        indexes = sorted({x[i] for history in users.values() for x,y in history})
        receipt = registered[level]
        check(receipt["entries"]==len(indexes))
        rows,hits = [],[]
        for series in users.values():
            events = Counter(x[i] for x,y in series)
            yes = Counter(x[i] for x,y in series if y>=2)
            rows.append([F(yes[k]*5-events[k],len(series)) for k in indexes])
            hits.append([events[k] for k in indexes])
        rows.sort()
        proof(rows,[O]*len(indexes),receipt["all"])
        tested += 1
        for k in range(4):
            cohort = k if d=="airline" else 3-k
            for mode,j in zip(MODES,(0,1,2,3 if d=="airline" else 4),strict=True):
                locked = receipt["profiles"][str(k)][mode]
                base_hits = authority[cohort][i][j]
                mass = [base_hits[s] for s in indexes]
                n = count[cohort]
                rates = [F(t,n) for t in mass]
                proof(rows,rates,locked)
                totals = [sum(a*b for a,b in zip(obs,mass,strict=True)) for obs in hits]
                check(F(sum(totals),n*sum(map(sum,hits)))==F(locked["pooled"]))
                check(F(sum(mass),n*len(indexes))==F(locked["buckets"]))
                mean = sum(F(t,sum(obs)*n) for t,obs in zip(totals,hits,strict=True))/len(hits)
                check(mean==F(locked["account"]))
                tested += 1
    return tested


def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    contents = (HERE/"results.json").read_bytes()
    data = json.loads(contents)
    check(sha256((HERE/"support.json").read_bytes()).hexdigest()==data["files"]["support.json"])
    authority,count = support(repo)
    verified = {d:certify(d,raw(repo,d),authority,count,entry["levels"])
                for d,entry in data["domains"].items()}
    return dict(digest=sha256(contents).hexdigest(),checked=verified,
                support_aggregates=sum(count.values())),dict(total=[
                           process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    results,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(results,sort_keys=True,indent=2))
