"""Two independent construction routes. Production of reference fixtures only."""
from reduced import (F,serial,plan,tag,np,enumerate_tapes)
from rescue import secants,features,sqp,joint_sqp,joint_read,subset
from writer import Edit,compile_target,CLEAN,sha256,reload_actor
from planner import choose_member
from dataclasses import dataclass
import random


@dataclass(frozen=True)
class Schedule:
    task:str
    receipt:str
    fallback:str
    choices:tuple

    def activate(self,p,bit=None):
        if tag(p)!=self.task:
            raise ValueError('schedule changed')
        if bit is None:
            source=random.SystemRandom()
            bit=lambda:source.getrandbits(1)
        choice=choose_member(self.choices,bit)
        delta=np.frombuffer(choice.words,dtype='<f8')
        if len(delta)==196:
            actor,r=reload_actor(delta.reshape(4,49))
        elif len(delta)==244:
            x=np.zeros(4324)
            x[subset([8])]=delta
            actor,r=joint_read(x)
        else:
            raise ValueError('unrecognized edit')
        if r['archive']!=choice.archive or not r['restored']:
            raise ValueError('changed weights')
        return actor


def compile_schedule(p,arms,method='direct'):
    if method not in ('direct','gradient'):
        raise ValueError('unknown solver')
    old=arms['e6'][0][1]
    empty=Edit(np.zeros(196,dtype='<f8').tobytes(),sha256(CLEAN).hexdigest())
    known={old:empty}
    records=[]
    for key in ('reduced','one','e6'):
        choices=[]
        for w,t in arms[key]:
            if t not in known:
                d,r=compile_target(p,t,'hard' if method=='gradient' else 'direct')
                note=dict(stage=key,first=r,extended=False)
                if d is None:
                    solver=secants if method=='direct' else sqp
                    d,r=solver(p,t,features(p,t))
                    note.update(extended=True,second=r)
                if d is None:
                    c=features(p,t)
                    if method=='direct':
                        d,r=secants(p,t,c,4324,subset([8]))
                    else:
                        d,r=joint_sqp(p,t,c)
                    note['expanded']=r
                    if d is not None:
                        d=d[subset([8])]
                records.append(dict(**note,passed=d is not None))
                known[t]=None if d is None else Edit(np.asarray(d,dtype='<f8').tobytes(),
                                                      r['archive'])
            if known[t] is not None:
                choices.append((w,known[t]))
        if len(choices)==len(arms[key]):
            assert sum(w for w,e in choices)==1 and min(w for w,e in choices)>0
            return Schedule(tag(p),tag(serial(arms[key])),key,tuple(choices)),records
    raise AssertionError('original removed')


def direct_public(p):
    arms,_=plan(p)
    for (v,t),(w,y) in zip(arms['one'],arms['reduced'],strict=True):
        assert v==w and enumerate_tapes(p,t,y)[0]>=0
    return compile_schedule(p,arms)[0]
