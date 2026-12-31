"""Volatile single-writer snapshots of an actual 24-block model. No external actions."""
from copy import copy
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from threading import Lock
import json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import redial_serve as r
import redial_undo as u
from redial_bank_hia import compile_bank

KEY='blocks.0.out.weight'
SLOTS=list(range(64))
AT=np.ix_(r.ROWS,np.arange(77,141))
EMPTY='ad15f05bc04f4c5e3abc1acce76ddb9962d47a6f459cce7b26a8ffdda7cc4dcc'
END='0f1175b7dce1d21a6ac5e06d596e229e0560f991f62a9eefa0abc8ebc89ba476'
def need(ok,k):
    if not ok:
        raise ValueError(k)
def digest(x):
    return sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()
def digits(row):
    u.triple(row)
    return [(x>>(4*j))&15 for x in row for j in range(4)]
def integer(row):
    t=[sum(x<<(4*j) for j,x in enumerate(row[i:i+4])) for i in (0,4,8)]
    need(digits(t)==row,'digits')
    return t
def gain(m):
    return np.float32(r.f.scale(m)*r.UNIT/r.f.UNIT)
def extract(m):
    words,err=r.bank_read(m,SLOTS)
    need(err<.25,'margin')
    result=[integer(d) for d in words]
    seen=m.w[KEY][AT]
    target=np.asarray(words,dtype='<f4').T*gain(m)
    need(seen.tobytes()==target.tobytes(),'physical')
    return result
def clone(m,rows,fault=0):
    need(len(rows)==64,'count')
    child=copy(m)
    child.w=dict(m.w)
    field=m.w[KEY].copy()
    child.w[KEY]=field
    values=np.asarray([digits(t) for t in rows],dtype='<f4').T*gain(m)
    if 1<=fault<=64:
        field[np.ix_(r.ROWS,np.arange(77,77+fault))]=values[:,:fault]
        raise InterruptedError('staging')
    field[AT]=values
    if fault==65:
        field.view('<u4')[r.ROWS[0],77]^=np.uint32(1)
    field.flags.writeable=False
    need(extract(child)==rows,'readback')
    if fault==66:
        raise InterruptedError('after readback')
    return child

@dataclass(frozen=True)
class Live:
    model:object
    sequence:int
    stack:tuple
    stamp:str

class Owner:
    def __init__(self,base):
        self._lock=Lock()
        self.step,_,self.log=compile_bank()
        seed=clone(base,[[0]*3 for _ in SLOTS])
        need(seed.digest()==EMPTY,'clear')
        self._v=Live(seed,0,(),digest(extract(seed)))
    def snapshot(self):
        with self._lock:
            v=self._v
            return v.sequence,v.stamp,v.stack[-1][0] if v.stack else None
    def _before(self,expected):
        v=self._v
        need(type(expected) is int and expected==v.sequence,'stale')
        rows=extract(v.model)
        need(digest(rows)==v.stamp,'diverged')
        return v,rows
    def commit(self,expected,delta,age=0,fault=0):
        with self._lock:
            v,before=self._before(expected)
            need(len(delta)==64 and 0<=fault<=66,'arguments')
            d=tuple(tuple(x) for x in delta)
            entries=[]
            after=[]
            shifts=bits=changed=0
            for old,inc in zip(before,d,strict=True):
                plan=u.pack(old,inc,age)
                tokens=plan['shift'],plan['residue']
                entries.append(tokens)
                shifts+=int(plan['shift']>age)
                bits+=plan['bits']
                result=self.step(digits(plan['kept']),list(inc))
                need(integer(result)==plan['after'],'HIA')
                after.append(plan['after'])
                changed+=sum(x!=y for x,y in zip(result,digits(old),strict=True))
            child=clone(v.model,after,fault)
            stamp=digest(after)
            record=(expected+1,v.stamp,stamp,age,d,tuple(entries))
            identity=digest(record)
            self._v=Live(child,expected+1,v.stack+((identity,record),),stamp)
            return identity,shifts,bits,changed
    def undo(self,expected,identity,fault=0):
        with self._lock:
            v,after=self._before(expected)
            need(v.stack and type(identity) is str and 0<=fault<=66,'arguments')
            stamp,record=v.stack[-1]
            need(stamp==identity==digest(record),'order')
            version,prior,post,age,delta,entries=record
            need(version<=expected and post==v.stamp,'history')
            before=[]
            for row,inc,(k,z) in zip(after,delta,entries,strict=True):
                before.append(u.unpack(row,inc,age,dict(shift=k,residue=z)))
            need(digest(before)==prior,'inverse')
            model=clone(v.model,before,fault)
            self._v=Live(model,expected+1,v.stack[:-1],prior)

def experiment(path):
    companion=u.selftest()
    parent,act=r.bind(path)
    delta=extract(parent)
    need(sum(row[0] for row in delta)==11551,'source')
    owner=Owner(parent)
    zero=owner._v
    controls=0
    def reject(fn):
        nonlocal controls
        v=owner._v
        old=v.model.w[KEY].tobytes()
        try:
            fn()
        except (ValueError,InterruptedError):
            need(owner._v is v and old==v.model.w[KEY].tobytes(),'leak')
            controls+=1
            return
        raise AssertionError('fault ignored')
    reject(lambda:owner.commit(0,delta[:-1]))
    reject(lambda:owner.commit(0,delta[:-1]+[[0,0,1]]))
    for cut in (1,2,16,32,63,64,65,66):
        reject(lambda:owner.commit(0,delta,fault=cut))
    rejected_updates=owner.log['updates']
    ids=[]
    changes=forced=low=0
    first=None
    for i in range(64):
        ident,k,bits,n=owner.commit(i,delta)
        ids.append(ident)
        if k and first is None:
            first=i+1
        forced+=k
        changes+=n
        low+=bits
        if not i:
            need(owner._v.model.digest()==parent.digest()==r.PIN,'one')
            reject(lambda:owner.commit(0,delta))
    peak=owner._v
    rows=extract(peak.model)
    need(peak.stamp==END and (changes,first,forced,low)==(15771,18,10,30),'reference')
    need(owner.log['updates']==4096+rejected_updates,'vm count')
    held=sum(a[0] for a in rows)
    need(held==418433,'retention')
    q,p,_=r.serve(parent)
    need(np.array_equal(r.f.read(parent)[0],r.f.read(peak.model)[0]),'fixed')
    old=r.h.read(parent)
    new=r.h.read(peak.model)
    need(old[0].tobytes()==new[0].tobytes() and old[2].tobytes()==new[2].tobytes(),'latent')
    need(act==peak.model.actions(),'protection')
    _,ask,pred_log=compile_bank()
    forecast=[ask(digits(row),prior) for row,prior in zip(rows,q,strict=True)]
    need(pred_log['proposals']==64,'forecast')
    reject(lambda:owner.undo(64,ids[0]))
    for cut in (1,32,64,65,66):
        reject(lambda:owner.undo(64,ids[-1],cut))
    for j,ident in enumerate(reversed(ids)):
        owner.undo(64+j,ident)
    seq,stamp,top=owner.snapshot()
    need((seq,stamp,top)==(128,zero.stamp,None),'empty')
    reject(lambda:owner.commit(0,delta))
    need(owner._v.model.digest()==zero.model.digest()==EMPTY and parent.digest()==r.PIN,'intact')
    need(extract(peak.model)==rows,'snapshot')
    r.SOURCE.check()
    return dict(seen=64*11551,copies=64,retained=held,first=first,shifts=forced,rank_bits=low,
        writes=changes,undo=64,version=seq,refusals=controls,final_counts=peak.stamp,
        saturated_model=peak.model.digest(),input=parent.digest(),restored=EMPTY,vm=owner.log,probes=rejected_updates,
        transaction_order=digest(ids),companion=companion,candidate_before=digest(p),
        candidate_after=digest(forecast),predictions=pred_log,changed_forecasts=sum(a!=b for a,b in zip(p,forecast)),
        original=digest(q),old_action=act['integer'])
if __name__=='__main__':
    print(json.dumps(experiment(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
