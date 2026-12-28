"""Sufficient statistics and the current integer readout are supplied by the caller."""
from functools import lru_cache
from struct import pack,unpack_from

import numpy as np

from feedback_experts import ORIGIN
from feedback_readout import S,Q,wire
from native_entry import WordMachine

MODE=b"HMFL1001"
OUT=1312
WORK=144


def need(test,why):
    if not test:
        raise ValueError(why)


def initial():
    return stats(0,np.eye(9,dtype=np.int64)*Q,np.zeros((9,4),dtype=np.int64))


def stats(n,A,B):
    return pack("<Q",n)+A.astype("<i8").tobytes()+B.astype("<i8").tobytes()


def state(raw):
    n=unpack_from("<Q",raw)[0]
    A=np.frombuffer(raw,dtype="<i8",offset=8,count=81).reshape(9,9)
    B=np.frombuffer(raw,dtype="<i8",offset=656,count=36).reshape(9,4)
    return n,A,B


def head(model):
    return np.frombuffer(model,dtype="<i2",offset=168,count=36).reshape(9,4).astype(np.int64)


def model(w):
    need(w.shape==(9,4) and w.max()<=32767 and w.min()>=-32768,"readout")
    return ORIGIN[:168]+w.astype("<i2").tobytes()


def frame(live,x,target,prior):
    need(len(live)==240 and len(prior)==944,"endpoint length")
    return wire(live,x,MODE)+pack("<4q",*target)+prior


def answer(data):
    return data[:944],[unpack_from("<4Q",data,944+32*j) for j in range(4)],data[1072:]


class Update(WordMachine):
    image="aabccb6b86be375d41cadf0019bf27fd4ef5668c17388f5edaaff25fe0319ec5"

    def step(self,live,x,target,prior):
        raw=frame(live,x,target,prior)
        rc,data=self.invoke(raw,OUT,WORK)
        if rc:
            raise ValueError(f"prefix refusal {rc}")
        return answer(data)


@lru_cache(maxsize=1)
def lattice():
    def points(prefix,left):
        if len(prefix)==9:
            yield prefix
        else:
            for n in range(-left,left+1):
                yield from points(prefix+[n],left-abs(n))
    def key(d):
        return tuple([0]*(3-sum(map(abs,d)))+
                     [2*i+1+int(v>0) for i,v in enumerate(d) for _ in range(abs(v))])
    rows=list(points([],3))
    rows.sort(key=key)
    codes=[key(d) for d in rows]
    need(len(rows)==len(set(codes))==1159 and codes[0]==(0,0,0),"lattice")
    return np.array(rows,dtype=np.int64),codes


def brute(raw,out=OUT,work=WORK):
    if len(raw)!=1288 or out<OUT or work<WORK:
        return 1,None
    prior=raw[344:]
    old=raw[72:312]
    n,A,B=state(prior)
    x=unpack_from("<8Q",raw,8)
    y=unpack_from("<4q",raw,312)
    if (raw[:8]!=MODE or old[:168]!=ORIGIN[:168] or n>=256 or
            max(x)>Q or max(map(abs,y))>Q):
        return 2,None
    w=head(old)
    if np.abs(w).sum(0).max()>3*n:
        return 3,None
    # Use Python absolute values for possible signed-64 endpoints.
    if (not np.array_equal(A,A.T) or A[-1,-1]!=(n+1)*Q or
            any(not Q<=int(A[i,i])<=(n+1)*Q for i in range(9)) or
            any(abs(int(A[i,j]))>n*Q for i in range(9) for j in range(i)) or
            max(abs(int(v)) for v in B.ravel())>n*S*Q):
        return 2,None
    h=np.array([(2*v+S//2)//S-S for v in x]+[S],dtype=np.int64)
    gram=A+np.outer(h,h)
    rhs=B+np.outer(h,np.array(y,dtype=np.int64))
    moves,labels=lattice()
    result=w.copy()
    report=[]
    for j in range(4):
        values=w[:,j]+moves
        # Full objective with the common target norm omitted.
        losses=((values@gram-2*rhs[:,j])*values).sum(1)
        index=int(losses.argmin())
        decrease=int(losses[0]-losses[index])
        result[:,j]=values[index]
        report.append(pack("<4Q",decrease,*labels[index]))
    return 0,stats(n+1,gram,rhs)+b"".join(report)+model(result)
