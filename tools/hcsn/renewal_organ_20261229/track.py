"""Sixteen-way differential assignment under up to two arbitrary bit errors per edge.
Guards against a nonlocal child and commits only globally unique assignments.
"""
from functools import lru_cache
from itertools import permutations,combinations
from hashlib import sha256
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
if sha256((ROOT/'hia_q38.py').read_bytes()).hexdigest()!='98a10bf13cff9c49918965a8fe41e3d10557f90dbf9053738b896b282af32268':
    raise ValueError('HIA pin')
import hia_q38 as h

N=16
ID=tuple(range(N))
ZERO=(0,)*20


def need(ok,msg):
    if not ok:raise ValueError(msg)


def perm(p):
    p=tuple(p)
    need(all(type(i) is int for i in p) and tuple(sorted(p))==ID,'permutation required')
    return p


def compose(first,second):
    return tuple(second[x] for x in first)


def distance(p):
    # Number of transpositions in a shortest factorization.
    seen=set()
    cycles=0
    for i in ID:
        if i not in seen:
            cycles+=1
            while i not in seen:
                seen.add(i)
                i=p[i]
    return N-cycles


def rows_for(p):
    p=perm(p)
    return tuple((p.index(i),p.index(i),h.S,0,0) for i in ID)+((0,0,0,0,0),)*4


def from_rows(rows):
    origins=perm(r[0] for r in rows[:N])
    p=tuple(origins.index(i) for i in ID)
    need(rows_for(p)==tuple(map(tuple,rows)),'foreign row set')
    return p


def write_rows(old,child):
    previous=from_rows(old)
    changed=list(old)
    patches=[]
    for i,j in enumerate(child):
        if j!=previous[i]:
            changed[j]=(i,i,h.S,0,0)
            patches.append((i,j))
    need(tuple(changed)==rows_for(child),'sparse assignment')
    return tuple(changed),tuple(patches)


def route(engine,rows,slot):
    x=(0,)*slot+(h.Q,)+(0,)*(31-slot)
    y,r=engine.step(x,rows,ZERO)
    need(not any(r) and y.count(h.Q)==1 and y.count(0)==19 and y.index(h.Q)<N,'Q38 route')
    return y.index(h.Q)


def possibilities(a,b):
    # a consensus negatives, b disagreements, remaining consensus positives.
    # Candidate supports follow exactly from the feedback Hamming distance.
    D=tuple(range(a))
    if b:
        U=tuple(range(a,a+b))
        for k in range(b+1):
            for z in combinations(U,k):yield D+z,b
    else:
        yield D,0
        for pos in D:yield tuple(i for i in D if i!=pos),2
        for pos in range(a,N):yield D+(pos,),2


def split(state,mask):
    a,b,c=state
    return (a&mask,(b&mask)|(a&~mask),(c&mask)|(b&~mask))


class Bank:
    def __init__(self,a,b):
        self.cases=[]
        self.labels=[]
        self.local=0
        self.cells=[[0]*N for _ in ID]
        initial=[0,0,0]
        for support,e in possibilities(a,b):
            for trial in permutations(support):
                if any(i==j for i,j in zip(support,trial)):continue
                p=list(ID)
                for i,j in zip(support,trial):p[i]=j
                p=tuple(p)
                index=1<<len(self.cases)
                self.cases.append(p)
                self.labels.append(len(support))
                initial[e]|=index
                if distance(p)<=2:self.local|=index
                for i,j in enumerate(p):self.cells[i][j]|=index
        self.start=tuple(initial)
        full=sum(initial)
        self.queries=tuple((i,j,self.cells[i][j]) for i in ID for j in ID if self.cells[i][j] not in (0,full))

    def size(self,state):
        return sum((k.bit_count()+16*(k&self.local).bit_count())*m for k,m in zip(state,(256,16,1)))

    @lru_cache(maxsize=65536)
    def decide(self,state):
        live=state[0]|state[1]|state[2]
        if not live:return ('reject','contradiction')
        if not (live&self.local):return ('reject','outside')
        if live.bit_count()==1:return ('accept',live.bit_length()-1)
        total=self.size(state)
        best=(-1,-1)
        chosen=None
        for i,j,mask in self.queries:
            if not live&mask or not live&~mask:continue
            w=self.size(tuple(x&mask for x in state))
            score=(min(w,total-w),min((live&mask).bit_count(),(live&~mask).bit_count()))
            if score>best:best=score;chosen=(i,j)
        need(chosen is not None,'separating question')
        return ('ask',chosen)


@lru_cache(maxsize=32)
def bank(a,b):
    need(0<=a<=5 and 0<=b<=2 and a+b<=6,'outside diagnostic grid')
    return Bank(a,b)


class Tracker:
    """The parent is a 16-way mapping. No method takes a child target."""
    def __init__(self,parent):
        self.parent=perm(parent)
        self._rows=rows_for(self.parent)
        self.history=[]
        self.edits=()
        self.reason=None
        self._child=None
        self._walk=self._strategy()
        self._next=next(self._walk)

    @property
    def calls(self):return len(self.history)

    def next_query(self):return self._next

    def hia_rows(self):return self._rows

    def mapping(self):
        if self._next is not None:raise RuntimeError('pending')
        return self._child

    def observe(self,bit):
        if self._next is None:raise RuntimeError('closed')
        need(type(bit) in (bool,int) and bit in (0,1),'one bit')
        self.history.append((*self._next,int(bit)))
        try:self._next=self._walk.send(int(bit))
        except StopIteration:self._next=None

    def _strategy(self):
        votes=[0]*N
        for _ in range(2):
            for i in ID:votes[i]+=(yield (i,self.parent[i]))
        order=tuple(sorted(ID,key=lambda i:votes[i]))
        a=votes.count(0)
        b=votes.count(1)
        if b>2 or a>5 or a+b>6:
            self.reason='outside_prefix'
            return
        B=bank(a,b)
        state=B.start
        while True:
            task,value=B.decide(state)
            if task=='reject':
                self.reason=value
                return
            if task=='accept':
                p=B.cases[value]
                child=list(self.parent)
                for i,j in enumerate(p):child[order[i]]=self.parent[order[j]]
                self._child=tuple(child)
                self._rows,self.edits=write_rows(self._rows,self._child)
                return
            i,j=value
            bit=yield (order[i],self.parent[order[j]])
            mask=B.cells[i][j]
            state=split(state,mask if bit else ~mask)
