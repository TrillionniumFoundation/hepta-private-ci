"""All fixed suffix lengths. Relax support to a union before splitting intervals."""
from collections import Counter,defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from fractions import Fraction as F
import json
import sys
from time import process_time_ns,perf_counter_ns

from ..student_teacher_crosssuffix import audit as archive
from ..student_teacher_crossaccounts import solve as lp

check = archive.check
HERE = Path(__file__).parent
SCOPE = ("foreign","two_0","two_1","two_2","two_3")


@lru_cache(None)
def parts(prefix):
    stops = [0]
    i = 0
    while i<len(prefix):
        if prefix[i]<=1:
            i += 1
        else:
            n = prefix[i+1]
            check(sorted(prefix[i+2:i+2+n])==list(range(32,32+n)))
            i += n+2
            stops.append(i)
    check(stops[-1]==len(prefix))
    return tuple(stops)


def tag(key,d):
    if not d:
        return key[0]
    history,seq = key[0],key[-1]
    stops = parts(seq)
    i = stops[max(0,len(stops)-1-d)]
    result = history,int(i!=0),seq[i:]
    if d in (1,2,4,8):
        check(result==key[(1,2,4,8).index(d)+1])
    return result


def profiles(rows):
    for panel in range(1,14):
        for t in permutations(range(3)):
            for mask in range(8):
                chosen = [(panel if mask&(1<<i) else 0,t[i],i) for i in range(3)]
                yield 3-mask.bit_count(),[item for s in chosen for item in rows[s]]


def union(rows,d):
    # A superset across all 624 models and all five questions.
    foreign = set()
    owners = defaultdict(set)
    for group in rows.values():
        for owner,x,y in group:
            k = tag(x,d)
            if owner[0]=="airline":
                foreign.add(k)
            if y>=2:
                owners[k].add(owner)
    return foreign|{k for k,users in owners.items() if len(users)>=2}


def exact(rows,d):
    count = Counter()
    hit = {name:Counter() for name in SCOPE}
    for k,sample in profiles(rows):
        count[k] += 1
        known = set()
        owners = defaultdict(set)
        for owner,x,y in sample:
            key = tag(x,d)
            known.add(key)
            if y>=2:
                owners[key].add(owner)
        if k==3:
            hit["foreign"].update(known)
        hit[f"two_{k}"].update(key for key,a in owners.items() if len(a)>=2)
    return {name:{x:F(a,count[3 if name=="foreign" else int(name[-1])])
                  for x,a in values.items()} for name,values in hit.items()}


def solve(users,lo,hi,rates):
    keys = set()
    matrix = []
    seen = {}
    for user in users.values():
        row = Counter()
        for state,label in user:
            coarse = tag(state,lo)
            if coarse in rates:
                fine = tag(state,hi)
                check(seen.setdefault(fine,coarse)==coarse)
                keys.add(fine)
                row[fine] += 4 if label>=2 else -1
        matrix.append((row,len(user)))
    cols = sorted(keys)
    values = sorted([F(c[k],n)*rates[seen[k]] for k in cols] for c,n in matrix)
    if not cols:
        return dict(proof=lp.fingerprint(values),columns=0,mean=F(0),primal=[],dual=[])
    solution = lp.lp.audit(values,lp.weights(len(values)),False)
    return dict(proof=lp.fingerprint(values),**{name:solution[name]
            for name in ("columns","mean","primal","dual")})


def run(repo):
    now = process_time_ns(),perf_counter_ns()
    train = archive.fresh(repo)
    users = archive.raw(repo,"retail")
    counts = [len(parts(keys[-1]))-1 for shard in train.values() for _,keys,_ in shard]
    counts.extend(len(parts(keys[-1]))-1 for a in users.values() for keys,y in a)
    tail = max(counts)
    start = process_time_ns(),perf_counter_ns()
    proof = []
    @lru_cache(None)
    def accessible(d):
        return {k:F(1) for k in union(train,d)}
    def visit(lo,hi):
        if lo>hi:
            return
        over = solve(users,lo,hi,accessible(lo))
        if over["mean"]==0:
            proof.append(dict(lower=lo,upper=hi,relaxation=over))
        elif lo==hi:
            detailed = {profile:solve(users,lo,lo,rates) for profile,rates in exact(train,lo).items()}
            proof.append(dict(lower=lo,upper=hi,exact=detailed))
        else:
            middle = (lo+hi)//2
            visit(lo,middle)
            visit(middle+1,hi)
    visit(0,tail)
    check(sum(x["upper"]-x["lower"]+1 for x in proof)==tail+1)
    exceptions = [(row["lower"],key,c["mean"]) for row in proof
                  for key,c in row.get("exact",{}).items() if c["mean"]>0]
    result = dict(last=tail,scopes=SCOPE,proof=proof,nonzero=exceptions,
                  source=sha256((archive.HERE/"support.json").read_bytes()).hexdigest())
    return result,dict(total=[process_time_ns()-now[0],perf_counter_ns()-now[1]],
                       solve=[process_time_ns()-start[0],perf_counter_ns()-start[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,default=str,indent=2))
