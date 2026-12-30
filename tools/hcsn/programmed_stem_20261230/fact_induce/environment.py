"""The environment holds the hidden mapping. The reader receives only probe replies."""
import hashlib,itertools
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'fact_online'/'online.py'
if hashlib.sha256(OLD.read_bytes()).hexdigest()!='663819f9c47d2b22e07599bee67e27462ff972d5a1303561dacd36c17cee2541':
    raise ValueError('world dynamics')
sys.path.insert(0,str(ROOT.parent))
from fact_online.online import Cell

AXIS=((0,1),(1,0),(0,-1),(-1,0))


class World:
    def __init__(self,senses):
        self._senses=tuple(senses)
        self.calls=0

    def act(self,probe):
        mode,i,j,goal=probe
        # A reset, then two successive actions. The intermediate state never leaves this method.
        cell=Cell(3)
        cell.submit(0,('put',0,0,self._senses[i],1,None))
        cell.submit(1,('put',1,1,self._senses[j],2,None))
        status,(x,y),_,_=cell.read(0,2)
        self.calls+=1
        if status!='unique':raise ValueError('environment')
        if mode=='radius':return x*x+y*y
        if mode=='hit':return int((x,y)==goal)
        return x,y

    def score_target(self,word_ids):
        # Evaluation only, never called by the learner. Sequential arithmetic,
        # no reuse of its candidate table or key counts.
        x=y=0
        for i in word_ids:
            a,b=AXIS[self._senses[i]]
            x+=a
            y+=b
        return x,y


def worlds(free=False):
    return list(itertools.product(range(4),repeat=4) if free else itertools.permutations(range(4)))
