"""Independent bit-subset traversal for fixed whole-session routing."""
from collections import Counter
import json
import sys
from pathlib import Path
from .hedge import PINS,load,need

A=(1,2,3,5,11)
B=(1,2,3,4,6,8,12)
C=(1,2,3,5,6,11,12)
D=(1,2,3,4,8)
BASE=(1,2,3,5,6,10,11,12,13)
SET=(A,B,C,D)
X=(A,B,C,C,C)
Y=(C,C,C,C,D)


def bad_at_stops(nodes,s):
    live=set(s)
    need(all(i in nodes and 2*i in nodes and 2*i+1 in nodes and (i==1 or i//2 in live) for i in s))
    return sum(1<<i for i in nodes if i not in live and (i==1 or i//2 in live))


def bits(mask,stop):
    return int(mask&stop==0)


def analyze(panel,dev):
    rows=panel["summary"]
    nodes={int(i) for i in rows[0]["nodes"]}
    inner=sorted(i for i in nodes if i*2 in nodes)
    need(len(inner)==15 and len(nodes)==31)
    need(all(set(map(int,r["nodes"]))==nodes for r in rows))
    keys=sorted(inner)
    costs={i:sum(r["nodes"][str(i)][0] for r in rows) for i in keys}
    def score(s):
        stop=bad_at_stops(nodes,s)
        return tuple(sum(n*bits(m,stop) for m,n in r["items"]) for r in rows)
    def price(s):
        return sum(costs[i] for i in s)
    board={}
    for k in range(1<<len(keys)):
        tree=tuple(i for j,i in enumerate(keys) if k>>j&1)
        if all(i==1 or i//2 in tree for i in tree):
            board[tree]=score(tree)
    need(len(board)==677)
    weights=(2,1,2)
    if dev:
        need(tuple(map(max,zip(*board.values())))==(1,5,1))
        payoff={s:sum(x*y for x,y in zip(weights,r,strict=True)) for s,r in board.items()}
        need(max(payoff.values())==5)
        tight=Counter(board[s] for s,v in payoff.items() if v==5)
        need(set(tight)=={board[s] for s in SET}=={(1,3,0),(0,3,1),(0,5,0),(1,1,1)})
        for s in SET:
            others=[price(t) for t,x in board.items() if x==board[s] and t!=s]
            need(min(others)>price(s))
    def exposure(lottery):
        return Counter(i for s in lottery for i in s)
    need(exposure(X)==exposure(Y))
    def by_request(lottery):
        stops=[bad_at_stops(nodes,t) for t in lottery]
        return [tuple(sum(bits(m,z) for z in stops) for m,n in r["items"] for _ in range(n))
                for r in rows]
    base=by_request([BASE])
    left,right=by_request(X),by_request(Y)
    witness=[]
    for j,r in enumerate(rows):
        for m,n in r["items"]:
            xy=[sum(bits(m,bad_at_stops(nodes,t)) for t in seq) for seq in (X,Y)]
            if xy[0]!=xy[1]:
                witness.append(dict(source=j,multiplicity=n,bad=m,success_fifths=xy,
                                    by_tree=[bits(m,bad_at_stops(nodes,t)) for t in SET]))
    def row(z,seq):
        return dict(hits_fifths=list(map(sum,z)),queries_fifths=sum(map(price,seq)),
                    by_session_delta_fifths=dict(Counter(
                        u-5*v for g,h in zip(z,base,strict=True) for u,v in zip(g,h,strict=True))))
    return dict(per_tree=[dict(nodes=s,hits=board[s],queries=price(s)) for s in (*SET,BASE)],
                node_fifths=dict(exposure(X)),witness=witness,three_routes=row(left,X),
                two_routes=row(right,Y),tight_counts=[tight[board[t]] for t in SET] if dev else None)


def run(folder):
    a,b=[analyze(load(folder,v),i==0) for i,v in enumerate(PINS["retail"])]
    return dict(development=a,test=b,payment=False,production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
