"""A direct-only entry point. The runtime actor is the original NumpyPolicy class."""
from dataclasses import dataclass
import random
from task import (np,CTX,Counter,tag,serial,baseline,retime,singleton,
                  deterministic,sha256)
from planner import choose_member
from native import CLEAN,compile_one,reload_actor
from robust import plan_lp,compare


@dataclass(frozen=True)
class Edit:
    words: bytes
    archive: str


@dataclass(frozen=True)
class Schedule:
    task: str
    receipt: str
    fallback: str
    choices: tuple

    def activate(self,public,bit=None):
        """Pick once before observing any possible sensor data, then use just the actor."""
        if self.task!=tag(public):
            raise ValueError('different public schedule')
        if bit is None:
            source=random.SystemRandom()
            bit=lambda:source.getrandbits(1)
        selected=choose_member(self.choices,bit)
        d=np.frombuffer(selected.words,dtype='<f8').reshape(4,49)
        actor,record=reload_actor(d)
        if not record['restored'] or record['archive']!=selected.archive:
            raise ValueError('stale or malformed schedule artifact')
        return actor


def prepare(p,kind='conditional'):
    if kind not in ('conditional','single','tape'):
        raise ValueError('unsupported policy family')
    CTX.validate_public(p)
    original,_,act=baseline(p)
    reference=retime(p,act)
    old=deterministic(reference)
    attempts=[]
    if kind=='tape':
        from tape import candidate,enumerate_tapes
        requested=[]
        for weight,t in old:
            target,gain,_=candidate(p,t)
            assert enumerate_tapes(p,t,target)[0]==gain
            requested.append((weight,target))
        attempts.append(('tape',tuple(requested)))
    else:
        pure,mix=plan_lp(p,reference,Counter())
        if kind=='conditional' and mix:
            attempts.append(('enhanced',mix[0]))
        if pure:
            attempts.append(('deterministic',pure[0]))
        if kind=='conditional' or len(old)==1:
            attempts.append(('previous',old))
    attempts.append(('original',singleton(original)))
    zero=Edit(np.zeros((4,49),dtype='<f8').tobytes(),sha256(CLEAN).hexdigest())
    stored={original:zero}
    for stage,batch in attempts:
        edits=[]
        for weight,t in batch:
            if t not in stored:
                d,info=compile_one(p,t,'direct')
                stored[t]=None if d is None else Edit(np.asarray(d,dtype='<f8').tobytes(),
                                                      info['archive'])
            if stored[t] is None:
                break
            edits.append((weight,stored[t]))
        if len(edits)!=len(batch):
            continue
        assert sum(w for w,_ in batch)==1 and all(w>0 for w,_ in batch)
        assert kind!='single' or len(batch)==1
        if stage in ('enhanced','deterministic'):
            bounds=compare(p,singleton(reference),batch)
            assert min(bounds)>=0 and bounds[-1]>0
        schedule=Schedule(tag(p),tag(serial(batch)),stage,tuple(edits))
        return schedule,batch
    raise AssertionError('identity fallback missing')


def compile_public(public,kind='conditional'):
    return prepare(public,kind)[0]
