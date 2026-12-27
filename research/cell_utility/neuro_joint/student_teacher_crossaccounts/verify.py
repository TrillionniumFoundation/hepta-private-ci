"""Independent signed-gain reconstruction. No solver imports or floating point."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crossgatehistory import audit as ref
from ..student_teacher_crossmemory import audit as base

check = ref.check
HERE = Path(__file__).parent
Z,O = F(0),F(1)


def vector(sparse,n):
    out = [Z]*n
    for j,x in sparse:
        check(0<=j<n and out[j]==0 and F(x)>0)
        out[j] = F(x)
    return out


def value(xs,ys):
    return sum((a*b for a,b in zip(xs,ys,strict=True)),Z)


def support(scores,mixture):
    if mixture:
        return max([Z]+scores)
    return sum((x for x in scores if x>0),Z)


def single_steps(matrix,margins):
    # For each account find the smallest nonnegative multiplier required by
    # originally positive columns. Check all other columns at that value.
    out = []
    for i,row in enumerate(matrix):
        if any(v>0 and row[j]>=0 for j,v in enumerate(margins)):
            continue
        need = max([Z]+[-v/row[j] for j,v in enumerate(margins) if v>0])
        if all(v+need*row[j]<=0 for j,v in enumerate(margins)):
            out.append([str(need),i])
    return out


def confirm(matrix,weights,mixture,claim):
    n,m = len(matrix),len(matrix[0])
    check(base.sign(matrix)==claim["coefficients"])
    check(n==claim["rows"] and m==claim["columns"] and sum(weights)==1)
    x = vector(claim["primal"],m)
    check(max(x)<=1 and (not mixture or sum(x)<=1))
    y = vector(claim["dual"],n)
    gains = [value(row,x) for row in matrix]
    check(min(gains)>=0 and sum(u>0 for u in gains)==claim["benefiting"])
    old,reweighted = [],[]
    for j in range(m):
        terms = [row[j] for row in matrix]
        raw = value(terms,weights)
        old.append(raw)
        reweighted.append(raw+value(terms,y))
    check(value(gains,weights)==F(claim["mean"])==support(reweighted,mixture))
    check(support(old,mixture)==F(claim["unrestricted"]))
    check(value(gains,y)==0)
    single = single_steps(matrix,old)
    witness = claim["one_account"]
    check(len(single)==witness["count"])
    if single:
        check(witness["first"]==min(single,key=lambda row:(F(row[0]),row[1])))
    else:
        check(witness["first"] is None)
    return dict(primal_columns=m,dual_rows=n,single_zero_witnesses=len(single))


def verify_tv(gains,claim):
    g = sorted(gains)
    n = len(g)
    mu = sum(g,Z)/n
    low = min(g)
    check((low,mu,max(g))==tuple(F(claim[k]) for k in ("minimum","mean","maximum")))
    check((low<0)==claim["strict_loss_possible"])
    if mu<=0:
        check(claim["tv"]==claim["contamination"]=="0")
        return
    if low>0:
        check(claim["tv"] is None and claim["contamination"] is None)
        return
    epsilon = F(claim["contamination"])
    check(0<epsilon<=1 and mu*(1-epsilon)+epsilon*low==0)
    # Verify a concrete transfer and all scalar lower bounds on cost.
    moved = F(claim["tv"])
    modified = [F(1,n)]*n
    modified[0] += moved
    left = moved
    for k in reversed(range(1,n)):
        qty = min(modified[k],left)
        modified[k] -= qty
        left -= qty
    check(left==0 and sum(modified)==1 and min(modified)>=0 and value(modified,g)==0)
    lower = []
    for t in {x-low for x in g if x>low}:
        correction = sum(max(Z,x-low-t) for x in g)/n
        lower.append((mu-correction)/t)
    check(max(lower)==moved)


def structural(repo,d):
    mass = defaultdict(Counter)
    population = defaultdict(Counter)
    for _,uid,episodes in base.old.material(repo,d,False):
        for ep in episodes:
            for x,y in base.history(d,ep):
                for j in (1,2,3):
                    population[j,uid][x[j]] += 1
                    mass[j,uid][x[j]] += int(y>=2)
    matrices = {}
    for j,key in enumerate(("H","R","L"),1):
        states = sorted({x for (i,uid),c in population.items() if i==j for x in c})
        rows = []
        for (i,uid),obs in population.items():
            if i==j:
                denom = sum(obs.values())
                rows.append([F(5*mass[j,uid][x]-obs[x],denom) for x in states])
        matrices[key] = sorted(rows)
    return matrices


def menu(groups,customers,states,_):
    columns = []
    for label in sorted(groups):
        indices = groups[label]
        for rule in range(1,6):
            rates = {code:F(sum(row[i]>=rule for i in indices),len(indices))
                     for code,(_,row) in states.items()}
            vector = [sum(rates[code]*n*(5*(y>=2)-1) for (code,y),n in account.items())
                      /sum(account.values()) for account in customers]
            columns.append(vector)
            if label=="1/three" and rule==4:
                main = vector
    return sorted(map(list,zip(*columns,strict=True))),main


def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    source = (HERE/"results.json").read_bytes()
    answers = json.loads(source)
    reg = json.loads((ref.ref.HERE/"models.json").read_bytes())
    before = json.loads((ref.ref.HERE/"actions.json").read_bytes())["domains"]
    actions = (ref.HERE/"actions.json").read_bytes()
    check(sha256(actions).hexdigest()==answers["source"]["actions"])
    gate = json.loads(actions)["domains"]
    models,joins = ref.ref.reconstruct(repo,reg)
    mask = ref.evidence(repo,models,joins)
    out,combined,w = {},[],[]
    for domain in ("airline","retail"):
        claim = answers["domains"][domain]
        counts = structural(repo,domain)
        data = ref.reconstruct(domain,repo,models,joins,mask,gate[domain],before[domain])
        rows,main = menu(*data)
        counts["menu"] = rows
        n = len(rows)
        verify_tv(main,claim["shock"])
        out[domain] = {key:confirm(table,[F(1,n)]*n,key=="menu",claim["bounds"][key])
                       for key,table in counts.items()}
        combined.extend(rows)
        w.extend([F(1,2*n)]*n)
    out["joint"] = confirm(combined,w,True,answers["combined"])
    return dict(input=sha256(source).hexdigest(),verified=out,transport_checks=2),dict(
        total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    output,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(output,sort_keys=True,indent=2))
