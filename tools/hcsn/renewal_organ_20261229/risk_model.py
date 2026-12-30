"""Two 16-way maps, single-bit feedback. No target, error mask, or query to an oracle here."""
from collections import Counter
from functools import lru_cache
from itertools import permutations
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import track as t
from track_fast import Interleaved

STEPS=128
BUDGET=440
SPEC=176
MAJ=11
HIGH=4
LOW=2
ARMS=('majority','wald','wald_shared','cycle','legacy_full','legacy_mask')
POLICIES=ARMS[:4]


def inv(p):
    return tuple(p.index(i) for i in t.ID)


def rel(parent,child):
    return t.compose(child,inv(parent))


def transfer(a,b,new_a):
    return t.compose(inv(new_a),t.compose(a,b))


def hidden(parent,query):
    edge,i,j=query
    a,b=parent
    return a[i]>=8 if edge==0 else b.index(j)<8


@lru_cache(maxsize=4)
def choices(k):
    idx=tuple(range(k))
    return tuple(p for p in permutations(idx) if all(i!=j for i,j in enumerate(p)))


@lru_cache(maxsize=64)
def split(options):
    k=len(options[0])
    def quality(q):
        i,j=q
        return abs(2*sum(x[i]==j for x in options)-len(options)),i,j
    return min(((i,j) for i in range(k) for j in range(k) if i!=j),key=quality)


class Refuse(Exception):pass
class Restart(Exception):pass


class Policy:
    """All decisions depend on a trusted parent, the arm, and observed bits alone."""
    def __init__(self,parent,arm='cycle'):
        t.need(arm in ARMS,'unknown arm')
        a,b=parent
        self.parent=(t.perm(a),t.perm(b))
        self.arm=arm
        self.history=[]
        self.spent=Counter()
        self.flags=Counter()
        self._mapping=None
        self.memory=tuple(t.rows_for(x) for x in self.parent)
        self.patches=((),())
        self.status='pending'
        self.speculative=False
        self._walk=self._run()
        self._next=next(self._walk)

    @property
    def calls(self):return len(self.history)

    def next_query(self):return self._next

    def observe(self,bit):
        if self._next is None:raise RuntimeError('closed')
        t.need(type(bit) in (int,bool) and bit in (0,1),'one bit')
        self.history.append((*self._next,int(bit)))
        try:self._next=self._walk.send(int(bit))
        except StopIteration:self._next=None

    def mapping(self):
        if self._next is not None:raise RuntimeError('pending')
        return self._mapping

    def _bit(self,edge,i,j,tag):
        if self.speculative and self.calls>=SPEC:
            self.flags['reserve']+=1
            raise Restart('reserve')
        if self.calls>=BUDGET:raise Refuse('budget')
        self.spent[tag]+=1
        return (yield (edge,i,j))

    def _poll(self,e,i,j,tag,h=HIGH):
        if self.arm=='majority':
            yes=0
            for _ in range(MAJ):yes+=(yield from self._bit(e,i,j,tag))
            return 2*yes>MAJ
        score=0
        while abs(score)<h:
            bit=yield from self._bit(e,i,j,tag)
            score+=2*bit-1
        return score>0

    def _edge(self,e,fast=False):
        p=self.parent[e]
        h=LOW if fast else HIGH
        tag='screen' if fast else 'solve'+str(e)
        D=[]
        for i,j in enumerate(p):
            if not (yield from self._poll(e,i,j,tag,h)):
                D.append(i)
                if len(D)>4:raise Refuse('outside_support')
        if len(D)==1:raise Refuse('singleton')
        if not D:return p
        options=choices(len(D))
        while len(options)>1:
            i,j=split(options)
            ok=yield from self._poll(e,D[i],p[D[j]],tag,h)
            options=tuple(o for o in options if (o[i]==j)==ok)
        pred=list(p)
        for i,j in enumerate(options[0]):pred[D[i]]=p[D[j]]
        pred=tuple(pred)
        if t.distance(rel(p,pred))>2:raise Refuse('outside_orientation')
        if fast:
            # Fresh stream. Conditional on the prefix the proposed values are fixed.
            for i in D:
                if not (yield from self._poll(e,i,pred[i],'confirm_active',LOW)):
                    raise Restart('a_verification')
        return pred

    def _verify_b(self,a,h):
        pred=transfer(*self.parent,a)
        order=sorted(t.ID,key=lambda i:pred[i]==self.parent[1][i])
        for i in order:
            if not (yield from self._poll(1,i,pred[i],'audit_b',h)):return None
        return pred

    def _legacy(self,e=None):
        a,b=self.parent
        s=Interleaved(t.ID if e is None else self.parent[e])
        while s.next_query() is not None:
            if s.calls>=51:raise Refuse('legacy_cap')
            i,j=s.next_query()
            if e is None:
                q=(0,a.index(i),j) if i<8 else (1,j,b[i])
            else:q=(e,i,j)
            s.observe((yield from self._bit(*q,'legacy')))
        x=s.mapping()
        if x is None:raise Refuse('legacy_rejected')
        if e is not None:return x
        return t.compose(a,x),t.compose(inv(x),b)

    def _strategy(self):
        if self.arm=='legacy_mask':return (yield from self._legacy())
        if self.arm=='legacy_full':
            return (yield from self._legacy(0)),(yield from self._legacy(1))
        if self.arm=='cycle':
            self.speculative=True
            try:
                a=yield from self._edge(0,True)
            except (Restart,Refuse) as ex:
                self.flags['retry_both']+=1
                self.flags['a_'+str(ex)]+=1
                self.speculative=False
                return (yield from self._edge(0)),(yield from self._edge(1))
            try:b=yield from self._verify_b(a,LOW)
            except Restart:b=None
            self.speculative=False
            if b is None:
                self.flags['retry_b']+=1
                b=yield from self._edge(1)
            return a,b
        a=yield from self._edge(0)
        if self.arm=='wald_shared':
            b=yield from self._verify_b(a,HIGH)
            if b is not None:return a,b
            self.flags['retry_b']+=1
        return a,(yield from self._edge(1))

    def _run(self):
        try:a,b=yield from self._strategy()
        except Refuse as ex:
            self.status='reject'
            self.flags['reject_'+str(ex)]+=1
            return
        ra,pa=t.write_rows(self.memory[0],a)
        rb,pb=t.write_rows(self.memory[1],b)
        self.memory=(ra,rb)
        self.patches=(pa,pb)
        self._mapping=(a,b)
        self.status='shared' if t.compose(a,b)==t.compose(*self.parent) else 'shift'
