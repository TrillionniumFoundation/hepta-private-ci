"""Full 433-program diagnostic after transfer. No new confirmatory claims."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from calendar_method import ANCHOR,RIDGE,REPLAY,WIDTH,mutate
from deferred_check import wire
from fremont_reference import recorded
from price_graph import check_year,edge
from price_trial import CONTROL,YEARS
from scale_audit import check
from settle_split_check import digest


def search(original,history,root):
    study = recorded("price_trial.json")
    runs = study["years"]
    costs = study["comparison"]["costs"]
    whole = set(product(range(2),WIDTH,RIDGE,range(1,9),REPLAY))|{ANCHOR}
    check(len(whole)==433 and all(set(mutate(k))<=whole for k in whole))
    prev,data,stamp = [],[],[]
    for y,r in zip(YEARS,runs,strict=True):
        tab = check_year(y,original,history,root,r,whole,prev)
        check(tab.keys()==whole)
        data.append(tab)
        stamp.append(digest(wire(list(tab.values()))))
    initial = sorted(mutate(ANCHOR))
    few = set(initial)
    first = {k:edge(data[1],ANCHOR,k) for k in whole}
    win = {k for k,e in first.items() if e["passed"]}
    passed = []
    def follows(label,starts,step):
        audit = Counter()
        plans = []
        for u in sorted(starts):
            for v in step(u):
                a,b = data[1][u]["total"],data[2][v]["total"]
                check(a[2]+b[2]==costs["Q0"][2])
                loss,hits = a[0]+b[0],a[1]+b[1]
                control = all(loss<costs[k][0] and hits>=costs[k][1] for k in CONTROL)
                annual = all(row[0]<=r["totals"][k][0] for row,r in zip((a,b),runs[1:],strict=True)
                             for k in ("E0","W0"))
                second = edge(data[2],u,v)
                both = u in win and second["passed"]
                audit.update(dict(pairs=1,first=int(u in win),second=int(second["passed"]),
                                  controls=int(control),annual=int(annual),both=int(both)))
                if both and control and annual:
                    plans.append([loss,-hits,u,v])
        plans.sort()
        audit["pass"] = len(plans)
        if label=="full":
            passed.extend(plans)
        return dict(counts=audit,best=plans[:2],sign=digest(wire(plans)))
    tests = {}
    for name,s,m in (("old",few,mutate),("entry",whole,mutate),
                     ("exit",few,lambda u:sorted(whole)),("full",whole,lambda u:sorted(whole))):
        tests[name] = follows(name,s,m)
    chk = tests["old"]["counts"]
    check(chk["pairs"]==36 and chk["both"]==1 and chk["controls"]==2 and chk["pass"]==0)
    def scalar(rows,menu,price):
        return min(menu,key=lambda k:rows[k]["total"][0]-price*rows[k]["total"][1])
    last = []
    for price in (0,1,2,4,8,16,32):
        x = scalar(data[0],sorted(whole),price)
        y = scalar(data[1],sorted(whole),price)
        a,b = data[1][x]["total"],data[2][y]["total"]
        last.append([price,x,y,a[0]+b[0],a[1]+b[1],any([x,y]==s[2:] for s in passed)])
    return dict(programs=len(whole),replay=stamp,first=len(win),first_original=len(win&few),routes=tests,
                entry=len({x[2] for x in passed}),exit=len({x[3] for x in passed}),full_price=last)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(search(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
