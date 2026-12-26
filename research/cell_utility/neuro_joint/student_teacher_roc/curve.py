"""Whole ROC envelope for a fixed binary pilot. All DP values use integers."""
from fractions import Fraction as Q
from hashlib import sha256
import heapq
import struct

from ..student_teacher_pilot import tree as b
from ..student_teacher_decide import power

P,N,M=b.SCALE,b.EPOCH,b.LAST
UNIT=P**M
check=b.check


def upper(positive,negative):
    # One per-path probability at each state. Later t includes the cost of earlier pilots.
    check(0<=negative<=positive<=P)
    if positive==negative:
        return 0
    # Terminal actions have value (N-t) f_h - N f_i or -t f_i.
    # This representation charges all prior pilots at the stopping node.
    levels=[]
    for p in (positive,negative):
        fail=P-p
        yes=[1]
        no=[1]
        for j in range(M):
            yes.append(yes[-1]*p)
            no.append(no[-1]*fail)
        levels.append((yes,no))
    values=[]
    multiplier=1
    for t in range(M,-1,-1):
        row=[]
        for k in range(t+1):
            h=levels[0][0][k]*levels[0][1][t-k]
            i=levels[1][0][k]*levels[1][1][t-k]
            choice=max((N-t)*h-N*i,-t*i)*multiplier
            if t<M:
                choice=max(choice,values[k]+values[k+1])
            row.append(choice)
        multiplier*=P
        values=row
    check(0<=values[0]<=N*UNIT)
    return values[0]


def order(first,second):
    ids=list(power.order(first,second))
    check(len(ids)==len(first) and sorted(ids)==list(range(len(ids))))
    for i,j in zip(ids,ids[1:]):
        a=first[i]*second[j]
        c=first[j]*second[i]
        check(a>c or (a==c and i<j))
    return ids


def prefix(row,indices):
    vector=[0]
    for j in indices:
        vector.append(vector[-1]+row[j])
    return vector


def ranges(rows,indices,unit):
    total=tuple(prefix(row,indices) for row in rows)
    check(all(data[-1]==unit for data in total))
    return total


def digest(indices):
    check(all(0<=j<1<<16 for j in indices))
    return sha256(struct.pack("<"+"H"*len(indices),*indices)).hexdigest()


def interval(h,i,j,depth,index,total):
    # Fractional positions [index/2^depth,(index+1)/2^depth] on the j-th segment.
    denominator=total<<depth
    first=(h[j]<<depth)+(index+1)*(h[j+1]-h[j])
    second=(i[j]<<depth)+index*(i[j+1]-i[j])
    pos=-((-P*first)//denominator)
    neg=(P*second)//denominator
    return upper(pos,neg)


def cover(h,i,total):
    check(len(h)==len(i) and h[-1]==i[-1]==total)
    return [(-interval(h,i,j,0,0,total),j,0,0) for j in range(len(h)-1)]


def refine(h,i,total,root,lower,allowance,goal=Q(1,10000),extra=8192):
    # The heap is a disjoint dyadic cover. The certificate lists every interior split.
    heap=list(root)
    heapq.heapify(heap)
    sequence=[]
    while len(sequence)<extra and Q(-heap[0][0],UNIT)+allowance-lower>goal:
        high,j,depth,index=heapq.heappop(heap)
        sequence.append((j,depth,index))
        for code in (index*2,index*2+1):
            score=interval(h,i,j,depth+1,code,total)
            check(score<=-high)
            heapq.heappush(heap,(-score,j,depth+1,code))
    check(len(heap)==len(root)+len(sequence))
    return Q(-heap[0][0],UNIT)+allowance,sequence,heap[0][1:]
