"""Independent enumeration with delayed median features, including irregular dates."""
from datetime import date,timedelta
from pathlib import Path
import json
import sys

from deferred_check import wire
from grow_learn import describe,threshold
from grow_numeric import Machine,RULES,leaves,traverse
from grow_rank import enumeration
from grow_temporal import evaluate,panel,innovation
from hour_numeric import Kernel,MAX
from scale_audit import check
from settle_split_check import digest


def manual(instruction,training,validation):
    sums = [[0,0,0] for _ in leaves(instruction)]
    for day in training:
        for state,r,d in day:
            i,_ = traverse(instruction,state)
            sums[i][0] += 1
            sums[i][1] += r
            sums[i][2] += 4096*d
    decision = set()
    cost = right = 0
    for j,day in enumerate(validation):
        keys = []
        for index,(state,r,d,med) in enumerate(day):
            group,rule = traverse(instruction,state)
            mode,a = RULES[{0:0,1:1,2:2,3:0,4:0,5:2}[rule]]
            n,x,y = sums[group]
            if mode==1:
                r = max(0,min(MAX,((n+a)*r+y-x)//(n+a)))
            if mode==2:
                r = (a*r+y)//(n+a)
            if rule>=3:
                r = min(MAX,r+med//(4 if rule==4 else 8))
            keys.append((-r,index))
        selected = set(i for _,i in sorted(keys)[:len(day)//4])
        for i,(_,r,d,med) in enumerate(day):
            if i in selected:
                decision.add((j,i))
            cost += 20 if i in selected else d
            right += int((d>20)==(i in selected))
    return cost,right,decision


def verify(program,machine,data,train,valid):
    route = machine.compile(program)
    before = manual(program,train,valid)
    calls = dict(evaluate(route,enumeration(program),data))
    check(len(calls)==36*len(enumeration(program)))
    for edit,result in calls.items():
        row = manual(program+[list(edit)],train,valid)
        check(result==(before[0],before[0]-row[0],row[1]-before[1],len(before[2]^row[2])))
    return len(calls),digest(wire(list(calls.items())))


def main(a,b):
    lib,machine = Kernel(a),Machine(b)
    try:
        rows = []
        for v in (0,1):
            days = [(f"{date(2024,1,2)+timedelta(days=d)}T{h:02}",((d*d+h*37)%102)*v)
                    for d in range(39) for h in range(24) if (d*3+h)%8<d%8+1]
            errors = {s:(10**6 if int(s[-2:])==14 else (x*13)%109) for s,x in days}
            records = panel(days,errors,lib)
            mark = 6*39//10
            cutoff = sorted({s[:10] for s,x in days})[mark]
            series = describe(days,threshold([(s,x) for s,x in days if s[:10]<cutoff]),lib)
            all_data = [[(state,r,errors[t]) for t,state,r in row] for row in series]
            check(all_data[mark:]==records["rank"])
            available = dict(days)
            independent = {}
            for s,x in days:
                t = date.fromisoformat(s[:10])
                vals = []
                for i in range(1,29):
                    prev = t-timedelta(days=i)
                    if (prev.isoweekday()<6)==(t.isoweekday()<6):
                        stamp = str(prev)+s[10:]
                        if stamp in available:
                            vals.append(available[stamp])
                center = sorted(vals)[(len(vals)-1)//2] if vals else x
                independent[s] = 4096*abs(x-center)
            check(innovation(days)==independent and innovation(days[:150])==dict(list(independent.items())[:150]))
            for j,row in enumerate(series):
                if j>=mark:
                    all_data[j] = [(*orig,independent[q[0]]) for orig,q in zip(all_data[j],row,strict=True)]
            for program in ([],[[0,1,5,2],[1,2,3,1]]):
                rows.append(verify(program,machine,records,all_data[:mark],all_data[mark:]))
        return dict(cases=sum(v[0] for v in rows),checks=rows)
    finally:
        lib.close()
        machine.close()


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
