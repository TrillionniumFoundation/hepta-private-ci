"""Per-request routing mixtures. Offline arithmetic on frozen whole-trial masks."""
from fractions import Fraction as F
from hashlib import sha1
import json
from itertools import combinations
from pathlib import Path
import sys

PINS={
    "airline":("69b173f44027b901f5e47192204d01ab28cddf58","ccfc980d89aa7f28fa0d37762151c82ba00b612a"),
    "retail":("f1cbd09e1fb7f45d594bd46494683a161532a52a","3b981a453d867f47f85a2f70fd558f18b4ee5e9a")
}


def need(ok):
    if not ok:
        raise ValueError("inconsistent trial panel or certificate")


def load(folder,oid):
    data=(folder/oid).read_bytes()
    need(sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==oid)
    return json.loads(data)


def policies(nodes,k=1):
    need(k in nodes and (2*k in nodes)==(2*k+1 in nodes))
    yield (),1<<k
    if 2*k in nodes:
        for a,x in policies(nodes,2*k):
            for b,y in policies(nodes,2*k+1):
                yield tuple(sorted((k,*a,*b))),x|y


def grade(raw):
    rows=raw["summary"]
    nodes=set(map(int,rows[0]["nodes"]))
    need(1 in nodes and len(nodes)<=31 and all(i==1 or i//2 in nodes for i in nodes))
    need(len({sum(n for _,n in r["items"]) for r in rows})==1)
    for r in rows:
        need(nodes==set(map(int,r["nodes"])))
        bits=sum(1<<k for k in nodes)
        need(all(type(m) is int and 0<=m<=bits and m&bits==m
                 and type(n) is int and n>0 for m,n in r["items"]))
    score={}
    for tree,end in policies(nodes):
        hits=tuple(sum(n for m,n in r["items"] if not m&end) for r in rows)
        probes=tuple(sum(r["nodes"][str(k)][0] for k in tree) for r in rows)
        score[tree]=(hits,probes)
    for name,t in raw["choices"]["selection"].items():
        h,q=score[tuple(t)]
        need(list(zip(h,q))==[(z[0],z[2]) for z in raw["named"][name]])
    return score


def solve(rows):
    # Exact Gauss-Jordan with a right-hand side in the final column.
    a=[list(map(F,r)) for r in rows]
    n=len(a)
    need(all(len(r)==n+1 for r in a))
    for i in range(n):
        j=next((j for j in range(i,n) if a[j][i]),None)
        if j is None:
            return
        a[i],a[j]=a[j],a[i]
        a[i]=[z/a[i][i] for z in a[i]]
        for j in range(n):
            if j!=i:
                a[j]=[x-a[j][i]*y for x,y in zip(a[j],a[i],strict=True)]
    return tuple(r[-1] for r in a)


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def verify(cost,p,w,value):
    need(len(cost)==len(p)>0 and len(w)>0)
    need(min(*p,*w)>=0 and sum(p)==sum(w)==1)
    need(max(dot(col,p) for col in zip(*cost,strict=True))==value)
    need(min(dot(row,w) for row in cost)==value)


def game(cost):
    # A basis is only a proposal. The two global inequalities certify the value.
    n=len(cost)
    m=len(cost[0])
    need(all(len(row)==m for row in cost))
    for width in range(1,min(n,m)+1):
        tail=([1]*width+[0,1],)
        for a in combinations(range(n),width):
            for b in combinations(range(m),width):
                x=solve([[cost[i][j] for i in a]+[-1,0] for j in b]+list(tail))
                if x is None or min(x[:-1])<0:
                    continue
                y=solve([[cost[i][j] for j in b]+[-1,0] for i in a]+list(tail))
                if y is None or min(y[:-1])<0 or y[-1]!=x[-1]:
                    continue
                p=[F()]*n
                w=[F()]*m
                for i,z in zip(a,x[:-1],strict=True):
                    p[i]=z
                for j,z in zip(b,y[:-1],strict=True):
                    w[j]=z
                if max(dot(col,p) for col in zip(*cost,strict=True))<=x[-1]<=min(dot(row,w) for row in cost):
                    verify(cost,p,w,x[-1])
                    return p,w,x[-1]
    raise ArithmeticError("no certifiable pair")


def ideal(board):
    return tuple(map(max,zip(*(v[0] for v in board.values()),strict=True)))


def regret(x,best):
    return tuple(a-b for a,b in zip(best,x,strict=True))


def evaluate(board,mix):
    goal=ideal(board)
    values=[sum(weight*board[t][0][i] for t,weight in mix) for i in range(len(goal))]
    probes=sum(weight*sum(board[t][1]) for t,weight in mix)
    return dict(hits=list(map(str,values)),total=str(sum(values)),probes=str(probes),
                worst=str(max(regret(values,goal))))


def route(board,leaves):
    best=ideal(board)
    legal={t:v for t,v in board.items() if len(t)<leaves}
    cheapest={}
    def key(t):
        return (sum(board[t][1]),len(t),t)
    for t,(x,_) in legal.items():
        cheapest[x]=min(t,cheapest.get(x,t),key=key)
    front=sorted(x for x in cheapest if not any(
        x!=y and all(a<=b for a,b in zip(x,y,strict=True)) for y in cheapest))
    p,w,value=game([regret(x,best) for x in front])
    mix=[(cheapest[x],u) for x,u in zip(front,p,strict=True) if u]
    # Independently check dual pricing across every original policy, including dominated ones.
    need(min(dot(regret(x,best),w) for x,_ in legal.values())==value)
    report=evaluate(board,mix)
    need(F(report["worst"])==value)
    return mix,dict(report,leaves=leaves,candidates=len(legal),ideal=best,
                    deterministic=min(max(regret(x,best)) for x,_ in legal.values()),
                    support=[(t,str(pr)) for t,pr in mix],dual=list(map(str,w)))


def study(dev,test):
    a,b=grade(dev),grade(test)
    need(a.keys()==b.keys() and len(ideal(a))==3 and len(ideal(b))==4)
    rows=[]
    for k in range(1,max(map(len,a))+2):
        mix,row=route(a,k)
        _,oracle=route(b,k)
        rows.append(dict(development=row,frozen_on_test=evaluate(b,mix),test_oracle=oracle))
    fixed=tuple(dev["choices"]["selection"]["main"])
    return dict(outcomes=rows,frozen_reference=evaluate(b,[(fixed,F(1))]))


def run(folder):
    return {domain:study(*(load(folder,oid) for oid in pair)) for domain,pair in PINS.items()}


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
