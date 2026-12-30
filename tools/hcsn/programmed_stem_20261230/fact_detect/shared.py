"""Read-only interface to the earlier finite solver and synthetic environment."""
import sys,json,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'fact_induce'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def verify():
    raw=(HERE/'LOCK.json').read_bytes()
    doc=json.loads(raw)
    for key,path in [('parent',OLD),('files',HERE)]:
        for n,d in doc[key].items():
            if sha((path/n).read_bytes())!=d:raise ValueError('source changed')
    return sha(raw)


PIN=verify()
sys.path.insert(0,str(OLD))
from trial import (Inducer,World,worlds,select,Report,ensure,probes,alphabet,
                   X,WORDS,TOKENS,digest,materialize,trace)
from adaptive import planner,mask,ALL
from publish_adaptive import independent
import numpy as np


LIMIT={'position':6,'hit':11}


def synthesize(mode):
    allowed,win=planner(mode)
    d=LIMIT[mode]
    ensure(win(ALL,0,d-1) is None and win(ALL,0,d) is not None)
    def ask(m,turn):
        ensure(m.budget==1 and m.k>=2 and turn<d)
        code=win(mask(m.loss==0),mask(m.loss==1),d-turn)
        ensure(code is not None and code>=0)
        return allowed[code][0]
    return ask


def example(q,reply,rank):
    # rank in sorted legal alternatives, with the truth deleted. Coordinate
    # order is the frozen alphabet order, identical for both schedules.
    if rank is None:return reply
    return [z for z in alphabet(q) if z!=reply][rank]


def interact(m,act,mode,choose,errors=None,pad=False,policy='adaptive'):
    """Use only visible replies. Each call physically writes the candidate ledger."""
    ensure(m.k==24 and len(m.log)==0 and m.budget==1)
    history=[]
    identified_at=None
    available=probes(mode)
    for t in range(LIMIT[mode]):
        if m.k==1 and not pad:break
        if policy=='fixed':
            q=available[t]
        elif m.k==1:
            q=available[0]
        else:
            q=choose(m,t)
        raw=act(q)
        y=example(q,raw,errors.get(t) if errors is not None else None)
        m.observe(m.version,m.version,q,y)
        history.append((q,y))
        ensure(m.k>=1)
        if m.k==1 and identified_at is None:identified_at=t+1
    return history,identified_at


def words_match(m,truth):
    """Call only after writing and predicting. Basis rows checked by three repeated actions."""
    rows=tuple(m.read((w,w,w)) for w in TOKENS)
    return all(r==truth.score_target((i,i,i)) for i,r in enumerate(rows))


def reset(m):
    ensure(m.k==1)
    before=m.version
    for k in list(m.log):m.retract(m.version,k)
    ensure(m.k==24 and not m.log and not m.W.any() and not m.certain.any()
           and not m.loss.any() and m.version>before)
