"""Frozen round-two rules, decided after aggregate exploration; no labels here."""
from mq_syntax import Grammar,decisions
from mq_orbit_single import OPEN,EMPTY,terminal,join

def challenge(features,images):
    prior=decisions(features,images)
    old=prior['rank_cover']
    valid=[q for q in features if images[q]!=EMPTY]
    out=dict(base=old,allocation=prior['allocation'])
    for name,indices in [('direct',(6,)),('range',(5,)),('combined',(5,6))]:
        if old is None:
            out[name]=prior['allocation']
            out[name+'_risk']=prior['allocation']
            continue
        def support(q):
            return max(features[q][j] for j in indices)>0 and min(features[q][j] for j in indices)>=0
        def excluded(q):
            return min(features[q][j] for j in indices)<0 and max(features[q][j] for j in indices)<=0
        # A challenge is admissible only if every singleton path to the
        # incumbent contradicts the cue, regardless of its prior score.
        incumbents=[q for q in valid if terminal(images[q])==old]
        if incumbents and all(excluded(q) for q in incumbents):
            selected=join(images[q] for q in valid if support(q))
            y=terminal(selected)
            out[name]=old if y is None else y
            out[name+'_risk']=y
        else:out[name]=out[name+'_risk']=old
    return out

class Challenge(Grammar):
    def infer(self,question,actions,parent):
        return challenge(*self.options(question,actions,parent))
