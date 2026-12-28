"""Prequential decisions and direct predictions frozen without C."""
from hashlib import sha256
from lineage_source import check,digest,wire
from reg84_cases import data,PROJECTS,WEIGHTS
from reg88_core import stats,LEVELS
from reg89_core import propose
from fractions import Fraction as F
import sys


def fixed(v):
    return round(v*10**12)


def run():
    decisions={}
    for i,batches in data():
        visible=[[(g,t[:3]) for g,t in batch] for batch in batches]
        trace=[]
        active=full=2
        for step in range(1,4):
            past=stats(visible[:step])
            # Future project counts are schedule metadata, no target outcomes.
            groups=[sum(h==g for h,_ in visible[step]) for g in range(len(PROJECTS))]
            losses,pred,posterior=propose(past,groups)
            def local(base):
                return min((j for j in LEVELS if abs(base-j)<=1),key=lambda j:(losses[j],j!=base,j))
            winners=[local(active),local(2),min(LEVELS,key=lambda j:(losses[j],j!=full,j))]
            snapshot=digest([list(map(str,losses)),list(map(str,posterior))])
            trace.append(dict(old=active,win=winners,pin=snapshot,risk=list(map(fixed,losses)),
                              posterior=list(map(fixed,posterior)),prediction=pred))
            active,_,full=winners
        decisions[i]=trace
    return dict(scale=10**12,levels=WEIGHTS,records=decisions)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
