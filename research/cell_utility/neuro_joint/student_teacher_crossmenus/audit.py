"""A solver-free check by decoding each menu, then optimizing each possible subset of branch ids."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from math import lcm
from pathlib import Path
from struct import Struct
import sys
from time import perf_counter_ns,process_time_ns

HERE=Path(__file__).parent
BLOCK=Struct("<85i")
TAGS=tuple(str(a)+str(b)+str(c) for a in range(3) for b in range(3) for c in range(3))


def check(x):
    if not x:
        raise AssertionError("replay mismatch")


def member(tag,mode):
    return (mode in ("all","balanced") or (mode=="single" and tag[0]==tag[1]==tag[2])
            or (mode=="three" and sorted(tag)==list("012")))


def masks(index):
    return tuple((index>>(9-3*i))&7 for i in range(4))


def menu_set(tag,base,head):
    weights=[head[0]]
    for subset in range(1,8):
        weights.append([sum(row[j] for i,row in enumerate(head[1:]) if subset&(1<<i)) for j in range(85)])
    packed=[BLOCK.pack(*v) for v in weights]
    tables={}
    bins={1:0,2:0,3:0,4:0}
    digest=sha256()
    for n in range(4096):
        routes=masks(n)
        unique=sorted(set(routes))
        bins[len(unique)]+=1
        frame=bytes(routes)+b"".join(packed[k] for k in unique)
        digest.update(frame)
        ids=frame[:4]
        known=sorted(set(ids))
        check(len(frame)==4+340*len(known))
        for i,which in enumerate(known):
            check(BLOCK.unpack_from(frame,4+340*i)==tuple(weights[which]))
        values=tuple(sum(grid[c][k] for c,k in enumerate(ids)) for grid in base)
        key=tag+"-"+"".join(map(str,ids))
        check(key not in tables)
        tables[key]=(len(unique),values)
    check(list(bins.values())==[8,392,2016,1680])
    return tables,digest.hexdigest()


def normalized(v,mass):
    return tuple(F(a,b) for a,b in zip(v,mass,strict=True))


def score(q,ref):
    return sum(a*b for a,b in zip(q,ref,strict=True))


def replay(data,base,mode,capacity,rows,mass,ref,component=None):
    check(list(map(F,data["baseline"]))==list(ref))
    strategies={k:F(v) for k,v in data["weights"].items()}
    check(sum(strategies.values())==1 and min(strategies.values())>0)
    totals=[F(0)]*4
    for k,p in strategies.items():
        check(rows[k][0]<=capacity and member(k[:3],mode))
        for j,t in enumerate(normalized(rows[k][1],mass)):
            totals[j]+=p*t
    if component is not None:
        totals=[totals[component]]*4
    diffs=[v-t for v,t in zip(totals,ref,strict=True)]
    check(data["gaps"]==list(map(str,diffs)) and data["lower"]==str(min(diffs)))
    if mode=="balanced":
        for j in range(3):
            for teacher in "012":
                check(sum(p for k,p in strategies.items() if k[j]==teacher)==F(1,3))
    price=tuple(map(F,data["prices"]))
    toll=tuple(map(F,data["multipliers"]))
    check(sum(price)==1 and min(price)>=0 and len(price)==4)
    check(len(toll)==(7 if mode=="balanced" else 1))
    total=toll[0]+sum(toll[1:],F(0))/3
    check(str(total)==data["upper"] and min(diffs)<=total and (total==min(diffs))==data["exact"])
    if component is not None:
        price=tuple(F(j==component) for j in range(4))
    scale=lcm(*(n*v.denominator for n,v in zip(mass,price,strict=True)))
    factor=[int(scale*v/n) for n,v in zip(mass,price,strict=True)]
    slacks={}
    for tag in TAGS:
        if not member(tag,mode):
            continue
        limit=toll[0]+score(price,ref)
        if mode=="balanced":
            limit+=sum(toll[1+2*j+int(v)] for j,v in enumerate(tag) if v!="2")
        costs=[[sum(factor[d]*base[tag][d][j][k] for d in range(4)) for k in range(8)] for j in range(4)]
        # A gate of size <=capacity fits in a superset of exactly capacity distinct masks.
        # Within that set the best weighted score can be maximized separately for each class.
        witness=max(sum(max(row[k] for k in permitted) for row in costs)
                    for permitted in combinations(range(8),capacity))
        check(F(witness,scale)<=limit)
        slacks[tag]=str(limit-F(witness,scale))
    if component is None:
        check(data["minimum_slack_by_assignment"]==slacks)
    return min(diffs),total


def verify_item(info,base,rows,mass):
    limit=info["cap"]
    check(info["bytes"]==4+340*limit)
    pool={k:reward for k,(n,reward) in rows.items() if n<=limit}
    check(len(pool)==27*info["menus_per_assignment"])
    unit=[k for k in pool if member(k[:3],"single")]
    ceiling=[max(pool[k][j] for k in unit) for j in range(4)]
    rival=normalized(ceiling,mass)
    denom=lcm(*mass)
    weights=[denom//n for n in mass]
    result={}
    for mode in ("all","three","single","balanced"):
        spec=info["results"][mode]
        value,bound=replay(spec["advantage"],base,mode,limit,rows,mass,rival)
        if mode=="balanced":
            check(spec["deterministic"] is None)
            highs=[]
            check(len(spec["individual_prices"])==4)
            for j,proof in enumerate(spec["individual_prices"]):
                low,up=replay(proof,base,mode,limit,rows,mass,[F(0)]*4,j)
                check(low==up)
                highs.append(low)
        else:
            tags=[k for k in pool if member(k[:3],mode)]
            highs=normalized([max(pool[k][j] for k in tags) for j in range(4)],mass)
            raw=spec["deterministic"]
            worst={k:min((x-y)*w for x,y,w in zip(pool[k],ceiling,weights,strict=True)) for k in tags}
            top=max(worst.values())
            check(raw["winners"]==sum(v>0 for v in worst.values()) and raw["total"]==len(tags))
            check(raw["maximum"]==str(F(top,denom)) and worst[raw["key"]]==top)
        lo,hi=replay(spec["negative_regret"],base,mode,limit,rows,mass,highs)
        result[mode]=dict(advantage_exact=value==bound,regret_exact=lo==hi)
    return result


def run():
    ts=process_time_ns(),perf_counter_ns()
    digest=(HERE/"solutions.json").read_bytes()
    proposed=json.loads(digest)
    check([row["cap"] for row in proposed["experiments"]]==[1,2,4])
    for k,h in proposed["files"].items():
        check(sha256((HERE/k).read_bytes()).hexdigest()==h)
    source=HERE.parent/"student_teacher_crossmix"
    metrics=json.loads((source/"evaluation.json").read_bytes())
    models=(source/"models.json").read_bytes()
    check(sha256(models).hexdigest()==metrics["files"]["models.json"])
    heads=json.loads(models)["models"]
    check(proposed["mass"]==[s["mass"] for s in metrics["endpoints"]])
    rows={}
    hashes={}
    base={}
    for tag in TAGS:
        base[tag]=[v["records"][tag]["by_class"] for v in metrics["endpoints"]]
        menu,hashes[tag]=menu_set(tag,base[tag],heads[tag]["full"])
        rows.update(menu)
    tests=[verify_item(item,base,rows,proposed["mass"]) for item in proposed["experiments"]]
    check(len(rows)==110592)
    total=[process_time_ns()-ts[0],perf_counter_ns()-ts[1]]
    return dict(verified=tests,compiled=len(rows),digest=hashes,source=sha256(digest).hexdigest()),total


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,total=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=total),sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
