"""Retrospective conservative wrapper. It never changes a nonempty prior answer."""
from mq_syntax import Grammar
from mq_orbit_single import decide

def choose(vectors,images):
    prior=decide({q:x[0] for q,x in vectors.items()},images,'feasible')[0]
    if prior is not None:answer=prior
    else:answer=decide({q:x[0]+x[1]-x[3] for q,x in vectors.items()},images,'feasible')[0]
    return {'rank_cover':prior,'fill':answer}

class Filler(Grammar):
    def infer(self,question,actions,parent):
        return choose(*self.options(question,actions,parent))['fill']

def fill(question,actions,parent,parser):
    return Filler(parser).infer(question,actions,parent)
