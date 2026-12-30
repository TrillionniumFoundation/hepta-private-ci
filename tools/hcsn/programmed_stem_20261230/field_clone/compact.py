"""Evaluate the frozen two-slot variant from only its six selected conditions."""
from pathlib import Path
import sys,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from slots import deploy,load
from observe import Dictionary,manual,Weights,Logic,parse,words,relations,X

TRIPLET='a984502b9dcb1173871ebfd91d52cc1502f68208d3f27d3645aad86265a93a30'
SELECTED=(15,24,106,146,156,172)

class Gate:
    def __init__(self,groups):
        self.parent=deploy.snapshot()
        self.child=load('triplet')
        if hashlib.sha256(self.child.binary()).hexdigest()!=TRIPLET:raise ValueError('unexpected child')
        edges=sorted({tuple(e) for batch in groups for e in batch})
        self.lex=Dictionary([*manual(),*edges])
        self.world=Weights(self.lex,groups,Logic(),Logic())
    def conditions(self,obs,question,candidate):
        h=obs[1]
        trail=tuple(map(tuple,candidate['bound'][1]['winner']))
        tokens=words(question)
        terms,_,links,_=parse(tokens,self.lex.locate(tokens))
        rels=set(relations(trail))
        missed=[u for u in terms if not rels.intersection(u)]
        fork=any(t[0]==trail[0] and t[-1][-1]!=trail[-1][-1] for t in self.world.trace(trail[0][0]))
        values=(bool(h&8),bool(h&4096),fork,len(missed)>=2,links>=4,any(len(u)==1 for u in missed))
        return sum(int(v)<<(k-1) for v,k in zip(values,SELECTED,strict=True))
    def sample(self,address,question,candidate):
        obs=X.encode(address,candidate,question)
        if obs is None:return None,None
        before=deploy.score(obs,self.parent)
        bits=self.conditions(obs,question,candidate)
        return self.child.score(before,bits),bits
    def allow(self,address,question,candidate):
        value,_=self.sample(address,question,candidate)
        return value is not None and value>0
