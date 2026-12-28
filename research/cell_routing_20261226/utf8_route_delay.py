"""Second post-hoc study. Allow more time at small posterior gaps."""
from itertools import product
from pathlib import Path
import sys
from massive_panel import body
from utf8_route_search import describe,load


def schedules():
    for first,interval,gap in product((4,6,8,10,12,14,16,18),(2,4,8,16),
            (8,10,12,14,16,18,20,22,24,26,28,30,32,36,40,48,56)):
        yield [(k,10,gap) for k in range(first,33,interval)]
    for first,interval,start,later in product((4,6,8,10),(4,8),(12,16,20,24,32,48),(8,12,16,20,24)):
        if start>later:
            yield [(k,10,start if k<12 else later) for k in range(first,33,interval)]


def run(root):
    x=load(root)
    results=[describe(x,p)[0] for p in schedules()]
    usable=[r for r in results if not r["fails"]]
    policies={}
    for k,filtered,idx in (("budget",[r for r in results if r["worst"][0]<=.5],1),
                           ("quality",[r for r in results if r["worst"][1]<=.02],0),
                           ("joint",usable,0)):
        if filtered:
            best=min(filtered,key=lambda r:r["worst"][idx])
            policies[k]=dict(meta=best,groups=describe(x,best["plan"])[1])
    frontier=[]
    for r in sorted(results,key=lambda r:r["worst"]):
        if not frontier or r["worst"][1]<frontier[-1]["worst"][1]:
            frontier.append(r)
    return dict(total=len(results),joint=len(usable),solutions=policies,frontier=frontier)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
