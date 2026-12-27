"""Independent exhaustive check of every B edit by sorting complete lists directly."""
from datetime import date,timedelta
from pathlib import Path
import json
import sys

from deferred_check import wire
from grow_learn import describe,threshold
from grow_numeric import Machine,RULES,leaves,traverse
from grow_rank import enumeration,extended,trials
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
        for index,(state,r,d) in enumerate(day):
            group,rule = traverse(instruction,state)
            mode,a = RULES[rule]
            n,x,y = sums[group]
            if mode==1:
                r = max(0,min(MAX,((n+a)*r+y-x)//(n+a)))
            if mode==2:
                r = (a*r+y)//(n+a)
            keys.append((-r,index))
        selected = set(i for _,i in sorted(keys)[:len(day)//4])
        for i,(_,r,d) in enumerate(day):
            if i in selected:
                decision.add((j,i))
            cost += 20 if i in selected else d
            right += int((d>20)==(i in selected))
    return cost,right,decision


def verify(program,machine,data,train,valid):
    route = machine.compile(program)
    before = manual(program,train,valid)
    calls = dict(trials(route,enumeration(program),data))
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
                    for d in range(23) for h in range(24) if (d*3+h)%8<d%8+1]
            errors = {s:(10**6 if int(s[-2:])==14 else (x*13)%109) for s,x in days}
            records = extended(days,errors,lib)
            mark = 6*23//10
            cutoff = sorted({s[:10] for s,x in days})[mark]
            series = describe(days,threshold([(s,x) for s,x in days if s[:10]<cutoff]),lib)
            all_data = [[(state,r,errors[t]) for t,state,r in row] for row in series]
            check(all_data[mark:]==records["rank"])
            for program in ([],[[0,1,5,2],[1,2,3,1]]):
                rows.append(verify(program,machine,records,all_data[:mark],all_data[mark:]))
        return dict(cases=sum(v[0] for v in rows),checks=rows)
    finally:
        lib.close()
        machine.close()


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
