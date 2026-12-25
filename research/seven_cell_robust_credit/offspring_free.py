"""Post-hoc feasibility of arbitrary ordered menus, with the parent first."""
from fractions import Fraction as F
from itertools import combinations
import json
from pathlib import Path
import sys
from offspring_rules import load_table
from offspring_core import WAVES
from event_fit import ident
from replay import read,same


def arrange(chosen,loss):
    # A required winning mask may tie competitors, but then must precede them.
    names=set(chosen.values())
    before={mask:set() for mask in names}
    for i,m in chosen.items():
        row=loss[i]
        for k in names:
            if row[k]<row[m]:
                return None
            if k!=m and row[k]==row[m]:
                before[k].add(m)
    order=[0]
    while before:
        free=[k for k,v in before.items() if not v]
        if not free:
            return None
        m=min(free)
        order.append(m)
        before.pop(m)
        for row in before.values():
            row.discard(m)
    return order


def possible(group,options,loss):
    # Recursively eliminate alternatives contradicted by already chosen winners.
    def visit(chosen,remaining):
        nonlocal nodes
        nodes+=1
        order=arrange(chosen,loss)
        if order is None:
            return None
        if not remaining:
            for i,m in chosen.items():
                same(min(order,key=loss[i].__getitem__),m,"reachable choice")
            return order
        i=min(remaining,key=lambda j:len(remaining[j]))
        for m in remaining[i]:
            todo={j:[p for p in opts if loss[i][m]<=loss[i][p] and loss[j][p]<=loss[j][m]]
                  for j,opts in remaining.items() if j!=i}
            if any(not v for v in todo.values()):
                continue
            found=visit({**chosen,i:m},todo)
            if found:
                return found
        return None
    nodes=0
    result=visit({},{i:options[i] for i in group})
    return result,nodes


def evaluate(cache):
    report={}
    for wave in WAVES:
        keys=list(read("offspring_"+wave+"_lock.json")["sources"])
        def prices(k,s):
            return [F(r["bill"]) for r in load_table(cache,k,s)["candidates"]]
        b=[prices(k,"masks") for k in keys]
        c=[prices(k,"all") for k in keys]
        wins=[[m for m in range(1,len(x)) if x[m]<x[0] and y[m]<y[0]] for x,y in zip(b,c,strict=True)]
        active=[i for i,row in enumerate(wins) if row]
        feasible={}
        for count in range(len(active),0,-1):
            matches=nodes=0
            examples=[]
            for group in combinations(active,count):
                order,steps=possible(group,wins,b)
                nodes+=steps
                if order:
                    matches+=1
                    examples.append(order)
            feasible[count]=dict(satisfiable=matches,nodes=nodes,witness_digest=ident(examples))
            if matches:
                break
        report[wave]=dict(unconstrained=sum(min(row)<row[0] for row in c),both=len(active),
                max_ordered=count if active else 0,proof=feasible)
    return report


if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
