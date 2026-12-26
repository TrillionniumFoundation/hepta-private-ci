"""Price every four-class gate with identical route budgets in the teacher and control arms."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from . import prices as p

check=p.check
HOME=Path(__file__).parent
KEYS=tuple("".join(row) for row in product("012",repeat=3))
GATES=tuple("".join(row) for row in product("01234567",repeat=4))
FILES=("PLAN.md","__init__.py","prices.py","solve.py","test_prices.py",
       "../student_teacher_crossmix/evaluation.json","../student_teacher_crossmix/audit.json")


def digest():
    return {k:sha256((HOME/k).read_bytes()).hexdigest() for k in FILES}


def load():
    files=digest()
    root=HOME.parent/"student_teacher_crossmix"
    bill=json.loads((root/"evaluation.json").read_bytes())
    verified=json.loads((root/"audit.json").read_bytes())
    check(verified["source"]==files["../student_teacher_crossmix/evaluation.json"])
    ends=bill["endpoints"]
    check([(r["service"],r["variant"]) for r in ends]==[("equipment",0),("equipment",1),
                                                         ("library",0),("library",1)])
    return files,ends


def all_gates(ends):
    table={}
    for tag in KEYS:
        grid=[e["records"][tag]["by_class"] for e in ends]
        check(all(len(side)==4 and all(len(row)==8 for row in side) for side in grid))
        table[tag]={}
        for gate in GATES:
            a,b,c,d=map(int,gate)
            table[tag][tag+"-"+gate]=tuple(arr[0][a]+arr[1][b]+arr[2][c]+arr[3][d] for arr in grid)
    return table


def best_per_condition(choices,mass,mode):
    if mode!="balanced":
        rows=[vals for name,vals in choices.items() if p.allowed(name[:3],mode)]
        return p.ratios([max(c) for c in zip(*rows,strict=True)],mass),[]
    support=[]
    ceiling=[]
    for j in range(4):
        # Maximize this component with the marginal constraints still in force.
        point={key:(row[j],)*4 for key,row in choices.items()}
        proof=p.checked(point,(mass[j],)*4,mode,[F(0)]*4)
        check(proof["exact"])
        support.append(proof)
        ceiling.append(F(proof["upper"]))
    return tuple(ceiling),support


def evaluate(table,mass,limit):
    menus={tag:{k:v for k,v in rows.items() if len(set(k[4:]))<=limit} for tag,rows in table.items()}
    frontier={k:v for family in menus.values() for k,v in p.frontier(family).items()}
    counts={k:len(v) for k,v in menus.items()}
    check(set(counts.values())=={1: {8},2:{400},4:{4096}}[limit])
    point,_=best_per_condition(frontier,mass,"single")
    output={}
    for mode in p.MODES:
        best,prices=best_per_condition(frontier,mass,mode)
        solution=p.checked(frontier,mass,mode,point)
        regret=p.checked(frontier,mass,mode,best)
        for row in (solution,regret):
            row["minimum_slack_by_assignment"]=p.validate_full(menus,mass,mode,row)
        # Count deterministic menus. A balanced distribution has no feasible deterministic member.
        comparison=None
        if mode!="balanced":
            threshold=[int(x*y) for x,y in zip(point,mass,strict=True)]
            winners=0
            count=0
            worst=None
            which=None
            for tag,choices in menus.items():
                if not p.allowed(tag,mode):
                    continue
                for key,v in choices.items():
                    count+=1
                    if all(s>z for s,z in zip(v,threshold,strict=True)):
                        winners+=1
                # It is sufficient to scan each placement's Pareto front for a maximum.
            for key,v in frontier.items():
                if p.allowed(key[:3],mode):
                    gap=min(F(i-j,d) for i,j,d in zip(v,threshold,mass,strict=True))
                    if worst is None or gap>worst:
                        worst,which=gap,key
            comparison=dict(winners=winners,total=count,maximum=str(worst),key=which)
        output[mode]=dict(advantage=solution,negative_regret=regret,
                          individual_prices=prices,deterministic=comparison)
    return dict(cap=limit,bytes=4+340*limit,menus_per_assignment=counts["000"],
                frontier=len(frontier),results=output)


def now():
    return process_time_ns(),perf_counter_ns()


def elapsed(then):
    return [i-j for i,j in zip(now(),then,strict=True)]


def run():
    start=now()
    files,conditions=load()
    mass=tuple(row["mass"] for row in conditions)
    table=all_gates(conditions)
    clocks=dict(setup=elapsed(start))
    outcome=[]
    for limit in (1,2,4):
        tick=now()
        outcome.append(evaluate(table,mass,limit))
        clocks[str(limit)]=elapsed(tick)
    check(digest()==files)
    clocks["total"]=elapsed(start)
    return dict(files=files,mass=mass,experiments=outcome),clocks


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,timing=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
