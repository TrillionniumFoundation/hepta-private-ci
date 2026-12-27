"""Offline factorial replay of disjoint students. Each student only uses its own selected old rows."""
from collections import defaultdict
import numpy as np

from ..student_teacher_crossfields.reader import require

FAMILIES=("full","demand","matched")
LEVELS=("H","R")
COSTS=("read","wire","index","scan","empty","calls")
SPLITS=tuple((i,j,24-i-j) for i in range(25) for j in range(25-i))
UNIFORM=[SPLITS.index(tuple((24//m.bit_count())*int(bool(m&(1<<t))) for t in range(3)))
         for m in range(1,8)]
PER_SOURCE=np.array(SPLITS,dtype=np.int64).T
require(len(SPLITS)==325 and len(set(UNIFORM))==7)


def totals():
    return np.zeros((3,2,3,25,len(COSTS)),dtype=np.int64)


def initial():
    return np.zeros((3,25),dtype=np.uint16)


class Endpoint:
    """One level, one source. Each column k has exactly k slots. No sharing of predictor votes."""
    def __init__(self,j,chosen,archive,account):
        self.j=j
        self.account=account
        self.archive=archive
        self.rows=defaultdict(initial)
        self.last={}
        self.issued=set()
        self.used=0
        self.schedule=[None]
        require(len(chosen)>=24)
        extra=0
        for serial in chosen:
            key=archive[serial][0][j]
            self.last[key]=serial
            if j:
                extra+=len(key)
        size=4+(8 if j else 4)*len(self.last)
        if j:
            size+=sum(map(len,self.last))
        account[1:,1:,2]+=size
        account[1:,1:,3]+=4*len(chosen)+extra
        for k in range(1,25):
            picks=[chosen[(2*i+1)*len(chosen)//(2*k)] for i in range(k)]
            self.schedule.append(picks)
            account[0,k,0]+=k
            for serial in picks:
                point,bit=archive[serial]
                key=point[j]
                self.rows[key][0,k]+=1+32*bit
                account[0,k,1]+=5+(len(key) if j else 0)

    def step(self,key):
        if self.used<24 and key not in self.issued:
            self.issued.add(key)
            k=self.used+1
            cost=self.account
            cost[1:,k:,5]+=1
            cost[1:,k:,1]+=3+(len(key) if self.j else 0)
            if key not in self.last:
                cost[1:,k:,1]+=1
                cost[1:,k:,4]+=1
            else:
                self.used=k
                old=self.last[key]
                self.rows[key][1,k:]+=1+32*self.archive[old][1]
                cost[1:,k:,0]+=1
                cost[1,k:,1]+=3
                for limit in range(k,25):
                    alternative=self.schedule[limit][k-1]
                    point,bit=self.archive[alternative]
                    victim=point[self.j]
                    self.rows[victim][2,limit]+=1+32*bit
                    cost[2,limit,1]+=6+(len(victim) if self.j else 0)
        return self.rows[key]


def invoice(charges,blocks):
    # Sum three lane arrays without charging the full-frame count byte per source.
    result=sum(np.take(charges[:,:,t],q,axis=2) for t,q in enumerate(PER_SOURCE))
    result[0,:,:,1]+=blocks+1
    require(np.all(result[:,:,:,0]<=24*blocks))
    return result


class Block:
    def __init__(self,archive,lanes,charges):
        self.open=min(map(len,lanes))>=24
        self.engines=[]
        if self.open:
            self.engines=[[Endpoint(j,ids,archive,charges[:,j,t]) for t,ids in enumerate(lanes)]
                          for j in range(2)]

    def query(self,point):
        if not self.open:
            return np.zeros((3,2,325),dtype=np.uint16)
        combined=[]
        for key,pool in zip(point,self.engines,strict=True):
            pair=sum(engine.step(key)[:,q] for engine,q in zip(pool,PER_SOURCE,strict=True))
            combined.append(pair)
        return np.stack(combined,axis=1)


def finalize(votes):
    # At most 24 rows. In base 32 the low digit counts all votes, the high digit positives.
    size=votes&31
    yes=votes>>5
    require(np.all(size<=24) and np.all(yes<=size))
    known=size>0
    choices=np.stack(((yes==size)&known,5*yes>size),axis=-1)
    return choices,known


def legacy(choices,known):
    bits=choices[:,:,UNIFORM,:].reshape(3,28)
    found=known[:,:,UNIFORM].reshape(3,14)
    return np.concatenate([np.packbits(x,axis=1,bitorder="little") for x in (bits,found)],axis=1)


def serialize(choices):
    require(choices.shape==(3,2,325,2))
    return np.packbits(choices.reshape(-1),bitorder="little").tobytes()
