"""Fixed local pipes. Channel provenance and terminal truth are simulator assumptions."""
from hashlib import sha256
from pathlib import Path
from struct import Struct
from .certify import M,B,CUT,START,PREFIX
from .simultaneous import up,check,ALPHA,RESERVE,Q
from ..power import tails
from ..trial.gate import normalize
from ..trial.simulator import GROUPS

HERE=Path(__file__).resolve().parent
OBS=Struct("<IBBH")
WAIT=65535
FULL_CUT=up(M*CUT,M-1)
FULL_START=up(M*START,M-1)
FILES=("PLAN.md","protocol.py","worker.py","collect.py","evaluate.py","test_live.py",
       "thresholds.json","certify.py","../support.py","../trial/simulator.py",
       "../trial/gate.py","../trial/score.py","../trial/account.py")


def pins():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def tag(group):
    return 3400+GROUPS.index(group)


def sign(n,k,t):
    check(all(type(i) is int for i in (n,k,t)) and 0<=k<=n and n<2*t<=2*n)
    return int(k>=t)-int(n-k>=t)


def one(k):
    # Separate marginal comparator, never used to pick a producer.
    check(tails(B,Q,3669)[0][1]<ALPHA-RESERVE)
    return sign(B,k,3670)


class Node:
    def __init__(self,j):
        check(type(j) is int and 0<=j<M)
        self.j=j
        self.pilot=0
        self.hits=0
        self.n=0

    def choose(self,tie):
        check(type(tie) is int and tie in (0,1))
        return bool(tie if 2*self.hits==self.n else 2*self.hits<self.n)

    def accept(self,index,symbol,action,right,allowed):
        check(allowed is True and type(index) is int and index==self.n<B)
        self.hits+=normalize(symbol,action,right)
        self.n+=1
        if self.n<=PREFIX:
            self.pilot=self.hits

    def record(self,group):
        check(self.n in (PREFIX,B))
        return OBS.pack(tag(group),self.j,self.pilot,self.hits if self.n==B else WAIT)


class Round:
    def __init__(self,group):
        self.scope=object()
        self.tag=tag(group)
        self.live=set(range(M))
        self.early={}
        self.counts={}
        self.advance=None
        self.generation=0

    def receive(self,j,frame):
        check(type(j) is int and j in self.live and self.generation==0)
        check(type(frame) is bytes and len(frame)==OBS.size)
        key,i,p,k=OBS.unpack(frame)
        check(self.tag==key and i==j and p<=PREFIX)
        if self.advance is None:
            check(k==WAIT and i not in self.early)
            self.early[i]=p
        else:
            check(self.advance and i not in self.counts and self.early[i]==p)
            check(p<=k<=p+B-PREFIX)
            self.counts[i]=k

    def seal(self):
        check(self.advance is None and self.live==set(self.early))
        self.advance=sign(M*PREFIX,sum(self.early.values()),FULL_START)!=0
        return self.advance

    def ready(self):
        check(self.advance is not None and (not self.advance or self.live==set(self.counts)))

    def revoke(self,j):
        self.ready()
        check(type(j) is int and j in self.live and self.generation==0)
        self.live.remove(j)
        self.early.pop(j)
        self.counts.pop(j,None)
        self.generation+=1

    def decide(self):
        self.ready()
        size=len(self.live)
        first=sign(size*PREFIX,sum(self.early.values()),START if size<M else FULL_START)
        last=sign(size*B,sum(self.counts.values()),CUT if size<M else FULL_CUT) if self.advance else 0
        return self.scope,self.tag,tuple(sorted(self.live)),self.generation,4*last if first==last else 0

    def use(self,receipt):
        check(receipt==self.decide())
        return self.decide()[-1]
