"""Locked CF2400 inputs only. Never use reference answers or additional questions."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_branch as b,mq_branch_patch as p
from mq_branch_shared import from_seal,load
from mq_future import Envelope

def prepare(source,sealed):
    D,tasks=load(source)
    E=b.union(*(t[2] for t in tasks))
    base={**D,**E}
    old=[];starts=[];edits=[]
    for t,case in zip(tasks,from_seal(sealed),strict=True):
        rr=[t[-1]]
        for q in case['english']:
            if q['parse']:rr.append(b.walk(D,t[2],*q['parse'])[1])
        old.append(b.union(*rr))
        starts.append(t[0]);edits.append(t[2])
    locked=p.joint(base,old)
    p.verify_joint(base,old,locked)
    b.check(locked['jointly_optimal'] and (locked['branches'],locked['entries'])==(3,46),'old optimum')
    return D,E,base,Envelope(D,E,edits),starts,old,locked['colors']
