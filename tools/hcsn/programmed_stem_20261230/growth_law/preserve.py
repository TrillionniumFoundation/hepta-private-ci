"""Additional constructive counterexample and causal local-state alternative."""
from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations
from collections import Counter
import re
from common import output,g,ht,np
from paths import ask,doc,retention,single,A,B,U,V,K,Q,ADDR,UNIT,tick


@dataclass(frozen=True)
class Local:
    """Immutable accumulator for an existing, pinned set of admitted event families."""
    keys:tuple
    seen:frozenset=frozenset()
    counts:tuple=()
    def advance(self,block):
        records=frozenset(s for p in block for s in re.split(r'(?<=[.!?])\s+',g.fold(p)) if s)
        fresh=records-self.seen
        increments=g.evidence(fresh)
        totals=tuple((self.counts[i] if self.counts else 0)+increments[k] for i,k in enumerate(self.keys))
        return Local(self.keys,self.seen|records,totals)
    def materialize(self):
        # Replay from the canonical count, independent of all interleavings.
        rows=[]
        for i,k in enumerate(self.keys):
            t=ht.ThetaMemory(backend='hia')
            level=0
            for _ in range(self.counts[i] if self.counts else 0):
                level=tick(t.step(.5,dt=.27))
            rows.append((k,ADDR+i,level))
        return g.Field(tuple(rows))


def laws():
    x=Local((K,))
    z=x.advance([A,B,U,V])
    assert x.counts==() and z.counts==(2,)
    v=z.materialize()
    total=0
    for order in permutations((A,B,U,V)):
        for split in range(1<<3):
            chunks=[[]]
            for i,s in enumerate(order):
                if i and split>>(i-1)&1:chunks.append([])
                chunks[-1].append(s)
            for join in (False,True):
                stream=x
                for c in chunks:stream=stream.advance([' '.join(c)] if join else c)
                assert stream==z and stream.materialize()==v
                assert stream.advance(chunks[0])==z
                total+=1
    assert x.advance([A])==x.advance([A.replace('praised','praiſed')])
    return dict(cases=total,repeated_unchanged=total,version=v.version,rows=v.rows)


def plateau():
    t=ht.ThetaMemory(backend='hia')
    S=ht.Q
    vals=-np.expm1(-t.rates*.27)
    ticks=np.rint(vals*S).astype('i8').tolist()
    assert min(ticks)>0
    d=[min(S//2,(S-1)//u) for u in ticks]
    upper=[S//2-y for y in d]
    # Test the exact fixed point directly via the native primitive.
    for a,u in zip(upper,ticks):
        assert t._fn(a,S//2,u)==a
        if a>0:assert t._fn(a-1,S//2,u)>a-1
    alpha=sum(Fraction(2*a,S)*Fraction.from_float(float(w)) for a,w in zip(upper,t.weights))
    return dict(terminal_q16=round(UNIT*alpha),units=float(UNIT*alpha),residual=d,
                endpoint_calls=2*len(d),max_steps_weak_bound=S//2)


def certificate():
    pos=doc()
    negative='Alba was someone Miro praised. Miro never once in his entire life publicly praised Dara.'
    distant='Alba praised Miro. Miro later in the same week publicly praised Dara.'
    origin=Local((K,)).advance([A])
    grown=origin.advance([B])
    v,w=origin.materialize(),grown.materialize()
    assert (v.weights[ADDR],w.weights[ADDR])==(25823,31943)
    intervals=[retention(pos,Q,v),retention(negative,Q,v),retention(distant,Q,w)]
    a,b=max(i[0] for i in intervals[:2]),min(i[1] for i in intervals[:2])
    assert a<=b<intervals[2][0]
    def response(n):return [ask(single(n),text)['answer'] for text in (pos,negative,distant)]
    assert response(v.weights[ADDR])==['Dara','Alba','Alba']
    assert response(w.weights[ADDR])==['Dara','Dara','Dara']
    scores={}
    for proposed in (6120,25823,31943):
        selected=min(b,max(a,proposed))
        before=response(proposed)
        after=response(selected)
        assert after[:2]==['Dara','Alba']
        scores[proposed]=dict(uncapped=before,selected=selected,protected=after)
    return dict(texts=[pos,negative,distant],q=Q,semantic_targets=['Dara','Alba','Dara'],
        target_intervals=intervals,protected_intersection=[a,b],
        impossible_joint=True,proposal=scores)


def minimal():
    blocks=[['was praised'],['Blue'],[]]
    v=g.grow(blocks,backend='hia')[0]
    answers=[ask(z,doc()) for z in v]
    assert [x['answer'] for x in answers]==['Dara','Alba','Alba']
    return dict(blocks=blocks,answers=answers,doc=doc(),q=Q)


if __name__=='__main__':output(lambda:dict(canonical=laws(),plateau=plateau(),answers=certificate(),minimal=minimal()))
