"""Count signed outcomes, compare fixed critical values, invalidate on withdrawal."""
from fractions import Fraction as F
from functools import lru_cache
import json
from pathlib import Path
from struct import Struct

from ..support import check,LEVELS,terms
from ..power import tails,propose

N=4096
MEMBERS=tuple(range(8))
HEADER=Struct("<IBH")
EPOCH=33
CRITERIA=("breakeven","pointwise")
ALPHA=F(1,1000)-F(1,10**15)
HERE=Path(__file__).resolve().parent


def normalize(observed,submitted,succeeded):
    check(type(succeeded) is bool and all(type(x) is int and x in (0,1) for x in (observed,submitted)))
    return int((observed==submitted)==succeeded)


def verify(n,criterion,values):
    check(n in (N,7*N,8*N) and criterion in CRITERIA)
    check(len(values)==len(LEVELS) and list(values)==sorted(values))
    for b,count in zip(LEVELS,values,strict=True):
        q=terms(b)[criterion]
        (low,high),(mass,_)=tails(n,q,count-1)
        check(high<=ALPHA<low+mass and 2*count>n)
        check(3**100<2**159 and 100*(n+count)-159*n>=5100)
    return True


def make():
    result={}
    for n in (N,7*N,8*N):
        out=result[str(n)]={}
        for criterion in CRITERIA:
            thresholds=[propose(n,terms(level)[criterion],ALPHA)[0]+1 for level in LEVELS]
            verify(n,criterion,thresholds)
            out[criterion]=thresholds
    return result


@lru_cache(maxsize=1)
def thresholds():
    raw=json.loads((HERE/"critical.json").read_bytes())
    for n in (N,7*N,8*N):
        for name in CRITERIA:
            verify(n,name,raw[str(n)][name])
    return raw


def direction(n,k,criterion="breakeven"):
    check(type(n) is type(k) is int and 0<=k<=n and n in (N,7*N,8*N))
    check(criterion in CRITERIA)
    counts=thresholds()[str(n)][criterion]
    maximum=max(k,n-k)
    return (1 if 2*k>=n else -1)*sum(maximum>=v for v in counts)


class Window:
    def __init__(self,j):
        check(type(j) is int and j in MEMBERS)
        self.node=j
        self.next=0
        self.correct=0

    def append(self,index,observed,submitted,succeeded,allowed):
        check(allowed is True and type(index) is int and index==self.next<N)
        self.correct+=normalize(observed,submitted,succeeded)
        self.next+=1

    def report(self):
        check(self.next==N)
        return HEADER.pack(EPOCH,self.node,self.correct)


class Pool:
    def __init__(self,roster):
        check(type(roster) is tuple and len(roster) in (1,7,8))
        check(all(type(j) is int and j in MEMBERS for j in roster))
        check(len(set(roster))==len(roster))
        self.live=set(roster)
        self.items={}
        self.generation=0

    def receive(self,frame):
        check(type(frame) is bytes and len(frame)==HEADER.size)
        epoch,j,k=HEADER.unpack(frame)
        check(epoch==EPOCH and j in self.live and j not in self.items and k<=N)
        self.items[j]=k

    def revoke(self,j):
        check(type(j) is int and j in self.live)
        self.live.remove(j)
        self.items.pop(j,None)
        self.generation+=1

    def produce(self,criterion="breakeven"):
        check(self.live==set(self.items))
        n=N*len(self.live)
        return (self.generation,criterion,direction(n,sum(self.items.values()),criterion))

    def use(self,decision):
        check(type(decision) is tuple and len(decision)==3)
        check(decision==self.produce(decision[1]))
        return decision[2]


if __name__=="__main__":
    print(json.dumps(make(),sort_keys=True,indent=2))
