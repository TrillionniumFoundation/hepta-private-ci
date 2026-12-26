"""The integer grid is part of the problem. Every line has an enclosure at every price."""
from fractions import Fraction as F
from ...reproduce import require

LAST = 8192
DEN = 64000


def lines(boxes):
    def make(row,side):
        a = row["mean"][side]-row["pooled_CVaR95"][1-side]/4
        return a,-row["calls"][1-side]/DEN
    return tuple([make(r,i) for r in boxes.values()] for i in range(2))


def first(prev,i,lower):
    a,b = lower[prev]
    c,d = lower[i]
    require(d>b,"increasing slope")
    x = F(a-c,d-b)
    # At integral equality the lower input index wins.
    return -((-x)//1) if i<prev else (x//1)+1


def hull(lower,end=LAST):
    require(len(lower)>0 and type(end) is int and end>=0,"grid")
    order = sorted(range(len(lower)),key=lambda k:(lower[k][1],-lower[k][0],k))
    slope = None
    stack = []
    for k in order:
        if lower[k][1]==slope:
            continue
        slope = lower[k][1]
        while stack:
            q = first(stack[-1][1],k,lower)
            if q>stack[-1][0]:
                break
            stack.pop()
        if not stack:
            stack.append((0,k))
        elif q<=end:
            stack.append((q,k))
    return [(left,stack[j+1][0]-1 if j+1<len(stack) else end,i)
            for j,(left,i) in enumerate(stack)]


def value(row,q):
    return row[0]+q*row[1]


def certify(pieces,lower,upper,end=LAST):
    require(len(lower)==len(upper)>1 and all(value(x,q)<=value(y,q)
            for x,y in zip(lower,upper,strict=True) for q in (0,end)),"valid intervals")
    pos = 0
    proof = []
    for left,right,index in pieces:
        require(type(left) is int and type(right) is int and left==pos and
                left<=right<=end and 0<=index<len(lower),"partition")
        minimum = min(value(lower[index],q)-max(value(u,q) for j,u in enumerate(upper) if j!=index)
                      for q in (left,right))
        require(minimum>0,"unresolved intervals or tie")
        proof.append(dict(left=left,right=right,index=index,minimum=str(minimum)))
        pos = right+1
    require(pos==end+1,"coverage")
    return proof
