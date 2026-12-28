"""A sample-specific lower bound for every randomized policy with the same action set and bits."""
from collections import defaultdict
from fractions import Fraction as F
import sys
from lineage_source import check,digest,wire
from reg78_review import tasks
from reg77_check import action,CODES


def describe(rows,depth):
    groups=defaultdict(list)
    for t in rows:
        groups[t[:depth]].append(t[-1])
    floor=F(0)
    laplace=F(0)
    reports=[]
    for record,ys in sorted(groups.items()):
        a=record[0]
        predictions=(F(3,4),F(a),F(sum(record)+1,depth+2))
        loss=[sum((x-v)**2 for v in ys) for x in predictions]
        floor+=min(loss[:2])
        laplace+=loss[2]
        reports.append(["".join(map(str,record)),len(ys),sum(ys),list(map(str,loss))])
    permitted=[r for r in CODES if depth==3 or set(r)<=set("01")]
    all_loss={r:sum(F((action(r,a,b,d)[0]-4*y)**2,16) for a,b,d,y in rows) for r in permitted}
    check(floor==min(all_loss.values()))
    return dict(floor=str(floor/len(rows)),laplace=str(laplace/len(rows)),
                code=[r for r,v in all_loss.items() if v==floor],groups=reports)


def run():
    rows=list(tasks())
    result=[]
    for j in range(-1,6):
        keep=[row for i,row in enumerate(rows) if i//8!=j]
        check(len(keep)==(48 if j<0 else 40))
        two,three=[describe(keep,k) for k in (2,3)]
        check(F(three["floor"])<=F(two["floor"]))
        result.append(dict(drop=j,two=two,three=three,
                           diff=str(F(three["floor"])-F(two["laplace"]))))
    return dict(outcomes=digest(rows),rows=result)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
