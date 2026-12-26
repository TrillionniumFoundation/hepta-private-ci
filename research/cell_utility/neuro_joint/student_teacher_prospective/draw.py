"""Visible simulation codes. Never pass hidden teacher, source or outcome to a policy."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from ..student_teacher_paired import draw as d

HERE=Path(__file__).parent
np,g,t,check=d.np,d.g,d.t,d.check
CASES=("low","high","switch")
LABELS=("independent","sizes","hidden","one")
PATH,PROFILE,TEACHER,PREFIX,SUFFIX=range(5)
HISTORY,FUTURE,BATCH,ENDPOINTS=1625,4096,64,48
BATCHES=FUTURE//BATCH
SCALE=1<<46


@dataclass
class Trial:
    local:np.ndarray
    peer:np.ndarray
    own:np.ndarray
    state:np.ndarray
    teacher:np.ndarray
    path:np.ndarray
    digest:str


def entropy():
    raw=(HERE/"seed.txt").read_bytes()
    check(len(raw)==65 and raw[-1:]==b"\n" and all(x in b"0123456789abcdef" for x in raw[:-1]))
    words=np.frombuffer(bytes.fromhex(raw[:-1].decode()),dtype="<u4").tolist()
    check(len(words)==8)
    return words,sha256(raw).hexdigest()


def source(words,case,history,batch,role):
    check(len(words)==8 and all(type(x)==int and 0<=x<1<<32 for x in words))
    check(case in CASES and type(history)==bool and role in range(5))
    check(0<=batch<(1 if history else BATCHES) and not (history and role==SUFFIX))
    seq=np.random.SeedSequence([0x50535043,*words,CASES.index(case),int(history),batch,role])
    return np.random.Generator(np.random.PCG64(seq))


def law():
    base=json.loads((HERE/"../student_teacher_ratio/fit.json").read_bytes())
    paths=np.array([[LABELS.index(name) for name in x.split("_")] for x in base["labels"]],dtype=np.uint8)
    check(paths.shape==(12,2) and paths.tolist()[0]==[0,2])
    check(((paths[:,0]<2)&(paths[:,1]>=2)).tolist()==[True]*4+[False]*8)
    weights=np.array(base["choices"],dtype=np.int64)
    check(weights.shape==(2,12) and (weights>=0).all())
    check((weights[:,:4].sum(axis=1)==SCALE).all() and (weights[:,4:].sum(axis=1)==SCALE).all())
    projection,_=d.k.public()
    return g.tables(projection),paths,weights


def pick(case,weights,u,v):
    check(case in CASES and u.shape==v.shape and u.ndim==1)
    check((0<=u).all() and (u<20).all() and (0<=v).all() and (v<SCALE).all())
    if case=="switch":
        return np.zeros(len(u),dtype=np.uint8)
    w=weights[CASES.index(case)]
    f=np.searchsorted(w[:4].cumsum(),v,side="right")
    other=4+np.searchsorted(w[4:].cumsum(),v,side="right")
    return np.where(u<(15 if case=="low" else 19),f,other).astype(np.uint8)


def population(random,roles):
    lower,upper=np.array([0,8,32]),np.array([8,32,96])
    check(roles.ndim==1 and roles.min()>=0 and roles.max()<=3)
    state=np.full((len(roles),ENDPOINTS),-1,dtype=np.int32)
    for k in range(4):
        ids=np.flatnonzero(roles==k)
        if not len(ids):
            continue
        m=len(ids)
        if k==2:
            triplet=random.integers(lower,upper,size=(m,3),dtype=np.int32)
            state[ids]=random.permuted(np.repeat(triplet,16,axis=1),axis=1)
        else:
            group=random.integers(0,3,size=(m,1 if k==3 else ENDPOINTS))
            z=random.integers(lower[group],upper[group],dtype=np.int32)
            if k==1:
                z+=96*random.integers(0,3,size=z.shape,dtype=np.int32)
            state[ids]=z
    check(state.min()>=0 and state.max()<288)
    return state.reshape(-1)


def reports(prefix):
    check(prefix.dtype==np.uint8 and prefix.shape==(len(prefix),32) and len(prefix)%ENDPOINTS==0)
    check(prefix.max()<=4)
    counts=[(prefix<i).sum(axis=1) for i in range(1,5)]
    local=d.ranks(counts,32).reshape(-1,ENDPOINTS)
    own=d.fit.letters(32-counts[-1],(1,2,6)).reshape(-1,ENDPOINTS)
    masks=[own<i for i in range(1,4)]
    peer=d.ranks([m.sum(axis=1,keepdims=True)-m for m in masks],47)
    check(np.array_equal(peer,d.l.indices(own,4)))
    return local,peer,own


def visible(fn,model,words,case,history,batch):
    law_,paths,weights=model
    n=HISTORY if history else BATCH
    def use(role):
        return source(words,case,history,batch,role)
    rand=use(PATH)
    path=pick(case,weights,rand.integers(0,20,n),rand.integers(0,SCALE,n))
    roles=np.repeat(paths[path],1 if history else 32,axis=1).reshape(-1)
    state=population(use(PROFILE),roles)
    m=len(state)
    initial=use(TEACHER).integers(0,132,m,dtype=np.int32)
    random=use(PREFIX)
    prefix=np.empty((m,32),dtype=np.uint8)
    teacher=np.empty_like(initial)
    for j in range(0,m,49152):
        cut=slice(j,j+49152)
        draws=random.integers(0,law_[0],size=(len(state[cut]),32),dtype=np.uint64)
        prefix[cut],teacher[cut]=g.simulate(fn,law_,state[cut],initial[cut],draws)
    local,peer,own=reports(prefix)
    check(local.shape==peer.shape==own.shape==(n*(2 if history else 64),48))
    digest=sha256()
    for a in (path,state,initial,prefix,teacher,local,peer,own):
        digest.update(a.tobytes())
    return Trial(local,peer,own,state,teacher,path,digest.hexdigest())
