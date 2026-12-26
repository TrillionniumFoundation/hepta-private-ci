"""Exact integration over line positions and states. No activity or independent holdout inputs."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations,product
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","law.py","../student_teacher_crossblind/PLAN.md",
       "../student_teacher_crossblind/trained.json","../student_teacher_crossblind/population.py",
       "../student_teacher_crossblind/peer.py")
POS=range(4)
KEYS=("cancel","change","exchange","return")
DEPLOY=("gpt","claude","o4","mix0","mix1","mix2")
SCENARIOS=("aligned","inverted","unregistered")


def check(v):
    if not v:
        raise ArithmeticError("invalid cue law")


def sign(x):
    return int(x>0)-int(x<0)


def visible():
    # The two positions using the selected plan are uniform. Each position can generate the queue.
    rows=defaultdict(lambda:{-1:Counter(),1:Counter()})
    for theta,pair in product((-1,1),combinations(POS,2)):
        for index,x in product(pair,product((-1,1),repeat=4)):
            if x[index]!=theta:
                continue
            goal=sum(1<<j for j in pair if x[j]==theta)
            features=tuple(x[j] if j in pair else 0 for j in range(3))
            rows[features][theta][goal]+=1
    check(all(sum(sum(v[k].values()) for v in rows.values())==96 for k in (-1,1)))
    return rows


def one():
    projections=visible()
    increments={1:Counter(),-1:Counter()}
    outcomes={1:Counter(),-1:Counter()}
    for x,poss in projections.items():
        weights={k:sum(ys.values()) for k,ys in poss.items()}
        valid=[q for q in x if q]
        if not weights[1] or not weights[-1]:
            cue=20*sign(sum(valid))
        elif weights[1]==weights[-1]:
            cue=0
        else:
            cue=sign(sum(valid))
            check(weights[cue]==3*weights[-cue])
        for theta in (-1,1):
            increments[theta][cue*theta]+=weights[theta]
            for decision in (-1,0,1):
                group=[j for j in range(3) if x[j]]
                if len(set(valid))==2:
                    group=group[:1] if decision==0 else [j for j in group if x[j]==decision*theta]
                action=sum(1<<j for j in group)
                outcomes[theta][decision]+=poss[theta][action]
                # When the two directions are indistinguishable, taking either of the eligible
                # singletons is optimal for the equal prior. The decision only matters then.
                if decision==0:
                    total=sum(ys[action] for ys in poss.values())
                    check(total==max(sum(ys[k] for ys in poss.values()) for k in range(1,8)))
    check(increments[1]==increments[-1] and outcomes[1]==outcomes[-1])
    return dict(projected=len(projections),steps=dict(increments[1]),correct=dict(outcomes[1]),mass=96)


def powers(k,stats):
    mass=stats["mass"]
    values=Counter({0:1})
    for _ in range(k):
        nxt=Counter()
        for s,n in values.items():
            for inc,w in stats["steps"].items():
                nxt[20 if max(s,inc)==20 else s+inc]+=w*n
        values=nxt
    check(sum(values.values())==mass**k)
    readings={bias:F(sum(w*stats["correct"][sign(s+bias)] for s,w in values.items()),mass**(k+1))
              for bias in (-1,0,1)}
    certain=F(sum(w*stats["correct"][int(s==20)] for s,w in values.items()),mass**(k+1))
    return dict(vote=readings,proof_only=certain,plus=readings[1]-readings[0],
                minus=readings[0]-readings[-1],undecided=F(values[0],mass**k))


def word_data(model,mode):
    vocabulary=model["terms"]
    check(tuple(vocabulary)==KEYS)
    results={}
    for name in DEPLOY:
        raw=model["models"][name]
        signs=[]
        for j,c in enumerate(KEYS):
            # Decode the actual trit and rebuild it from all three integer messages.
            row=raw["counts"][j]
            delta=sum(v[j] for v in raw["local_differences"])
            decoded=int(raw["frame"],16)//(3**j)%3-1
            check(row["positive"]-row["negative"]==delta)
            check(raw["signs"][j]==sign(delta)==decoded)
            orientation=(1 if c in ("cancel","change") else -1)*(-1 if mode=="inverted" else 1)
            signs.append(0 if mode=="unregistered" else orientation*decoded)
        results[name]=signs
    return results


def avg(items):
    return sum(items)/len(items)


def score(tables,word):
    total=[]
    for k in range(4):
        shared=tables[3*k]
        local=tables[k]
        def outcome(source,table):
            return avg([table["vote"][z] for z in source])
        row={name:outcome(v,shared) for name,v in word.items()}
        mix=sum((word[name] for name in DEPLOY[3:]),[])
        row.update(mixed=outcome(mix,shared),local=outcome(mix,local),frozen=outcome(mix,tables[0]),
                   prior_free=shared["vote"][0],local_free=local["vote"][0],
                   quantity=tables[0]["vote"][0],proof=shared["proof_only"],oracle=tables[0]["vote"][1])
        total.append(row)
    return dict(rounds=total,overall={tag:avg([r[tag] for r in total]) for tag in total[0]})


def floor_positive(amount,margin):
    return int(amount//margin)+1 if margin>0 else None


def cost(tests,census):
    right=tests["aligned"]["overall"]
    shifted=tests["inverted"]["overall"]
    price={}
    base=census["models"]["mix0"]
    canonical=F(base["profiles"]+base["details"],50)
    reused=F(census["source"]["profiles"]+census["source"]["match"]["original"]["details"],50)
    for key in ("prior_free","local","gpt","claude","o4","frozen","oracle"):
        gain=(right["mixed"]-right[key])*12
        flipped=(shifted["mixed"]-shifted[key])*12
        record=dict(aligned_per_group=gain,inverted_per_group=flipped)
        if gain!=flipped:
            record["root"]=gain/(gain-flipped)
        if key=="prior_free":
            record["strict_if_sourced"]=floor_positive(canonical,gain)
            record["strict_if_full_walk"]=floor_positive(reused,gain)
        if key=="local":
            record["sync_price"]=gain/18
        price[key]=record
    return dict(logical_query=canonical,retrospective_walk=reused,charge=price)


def run():
    tick=process_time_ns(),perf_counter_ns()
    inventory={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    census=json.loads((HERE/FILES[4]).read_bytes())
    support=one()
    tables={n:powers(n,support) for n in range(10)}
    panel={key:score(tables,word_data(census,key)) for key in SCENARIOS}
    summary=dict(files=inventory,support=support,steps=tables,panel=panel,prices=cost(panel,census))
    return summary,dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,timing=run()
    with Path(sys.argv[1]).open("x") as dest:
        print(json.dumps(timing,sort_keys=True,indent=2),file=dest)
    print(json.dumps(result,sort_keys=True,indent=2,default=str))
