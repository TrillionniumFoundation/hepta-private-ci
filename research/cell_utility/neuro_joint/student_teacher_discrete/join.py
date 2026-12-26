"""Integer meet in the middle. Keep tied alternatives, including dominated declarations."""
from bisect import bisect_right
from dataclasses import dataclass
from math import prod

from . import cuts as c

BITS=12
PAD=1071
check=c.check


@dataclass(frozen=True,slots=True)
class Point:
    risk:int
    score:int
    code:int


def unpack(key,m):
    return [((key>>(BITS*j))%2**BITS)-PAD for j in range(m)]


def split(rows):
    sizes=[1,1]
    groups=[[],[]]
    for j in sorted(range(len(rows)),key=lambda k:-len(rows[k])):
        side=int(sizes[0]>=sizes[1])
        sizes[side]*=len(rows[j])
        groups[side].append(j)
    check(prod(sizes)==prod(map(len,rows)))
    return sorted(groups,key=lambda ids:-prod(len(rows[k]) for k in ids))


def half(rows,ids,slack):
    def visit(position,spare,risk,score,bits):
        if position==len(ids):
            yield Point(risk,score,bits)
            return
        index=ids[position]
        for u in rows[index]:
            if u.deficit>spare:
                break
            check(-PAD<=u.code<=PAD)
            yield from visit(position+1,spare-u.deficit,risk+u.risk,score+u.score,
                             bits|((u.code+PAD)<<(BITS*index)))
    return visit(0,slack,0,0,0)


class Available:
    def __init__(self,points):
        self.items=sorted(points,key=lambda v:v.risk)
        self.risks=[u.risk for u in self.items]
        self.size=1<<(len(self.items)-1).bit_length()
        self.tree=[-10**30]*(2*self.size)
        for j,v in enumerate(self.items):
            check(abs(v.score)<10**30)
            self.tree[self.size+j]=v.score
        for j in range(self.size-1,0,-1):
            self.tree[j]=max(self.tree[2*j],self.tree[2*j+1])

    def find(self,limit,profit):
        upto=bisect_right(self.risks,limit)
        if not upto or self.tree[1]<profit:
            return
        stack=[(1,0,self.size)]
        while stack:
            j,left,right=stack.pop()
            if left>=upto or self.tree[j]<profit:
                continue
            if j>=self.size:
                yield self.items[left]
            else:
                mid=(left+right)//2
                stack.extend(((2*j+1,mid,right),(2*j,left,mid)))


def join(branch,target,limit=400000,keep=10000):
    rows=c.trim(branch,target)
    if not rows:
        return [],dict(rejected=True)
    margin=branch.hi-target*c.UNIT
    left,right=split(rows)
    stats=dict(rejected=False,sizes=list(map(len,rows)),left=left,right=right,margin=margin)
    held=[]
    for item in half(rows,right,margin):
        held.append(item)
        if len(held)>limit:
            return None,dict(**stats,held=len(held),large="right")
    index=Available(held)
    found=[]
    count=0
    for item in half(rows,left,margin):
        count+=1
        if count>limit:
            return None,dict(**stats,held=len(held),streamed=count,large="left")
        for peer in index.find(c.BUDGET-item.risk,target+branch.fee-item.score):
            total=item.score+peer.score-branch.fee
            amount=item.risk+peer.risk
            check(amount<=c.BUDGET and total>=target)
            found.append(Point(amount,total,item.code|peer.code))
            if len(found)>keep:
                return None,dict(**stats,held=len(held),streamed=count,large="pairs")
    found.sort(key=lambda v:(-v.score,v.risk,v.code))
    return found,dict(**stats,held=len(held),streamed=count,count=len(found))
