"""Joint Q40 evaluation of a single interval. Only aggregate diagnostics leave the process."""
import json
from pathlib import Path
import struct
import sys
from time import perf_counter_ns as clock

import numpy as np
from . import cumulative as prior
from .check import require
from .sparse_io import build
from generation.suffix import ORDERS,lookup,suffix


def collect(bank,q):
    r=q&511
    require(np.all(r<257),'symbol')
    a=np.empty((len(q),17),np.int64)
    c=np.r_[0,bank[0].cumsum()]
    a[:,0]=(c[r]<<9)|r
    a[:,1]=(c[-1]<<9)|bank[0][r]
    require(bank[0].max()<=257,'left contexts')
    for j in ORDERS:
        k,v,h,total,t=bank[j]
        p=suffix(q,j)
        b=np.searchsorted(k,p)
        first=np.searchsorted(k,(p>>9)<<9)
        c=np.r_[0,v.cumsum()]
        require(total.max()<=prior.MAX,'count')
        a[:,3*j-1]=((b-first)<<22)|(c[b]-c[first])
        a[:,3*j]=(lookup(h,t,p>>9)<<22)|lookup(h,total,p>>9)
        a[:,3*j+1]=lookup(k,v,p)
    return a


def wire(a):
    require(a.shape[1:]==(17,) and 0<len(a)<=prior.ROWS and np.issubdtype(a.dtype,np.integer)
            and np.all((0<=a)&(a<1<<32)),'wire')
    return struct.pack('<4sI',b'HIP1',len(a))+a.astype('<u4').tobytes()


def oracle(rows):
    parts=[]
    for side in (0,1):
        a=np.empty((len(rows),23),np.int64)
        a[:,0]=(rows[:,0]&511)+side
        a[:,1]=(rows[:,0]>>9)+side*(rows[:,1]&511)
        a[:,2]=rows[:,1]>>9
        for j in ORDERS:
            x,y,d=rows[:,3*j-1:3*j+2].T
            a[:,4*j-1]=(x%4194304)+side*d
            a[:,4*j]=y%4194304
            a[:,4*j+1]=(x>>22)+side*(d!=0)
            a[:,4*j+2]=y>>22
        parts.append(prior.reference(a))
    return parts[1]-parts[0]


def examples():
    cap=prior.MAX
    s=1<<22
    valid=np.array([[0,0]+[0,0,0]*5,
                    [256+65792*512,257+66049*512]+[256*s+256,257*s+cap,cap-256]*5,
                    [0,65792*512]+[0,s+cap,0]*5,
                    [256,257+257*512]+[0,s+cap,cap]*5,
                    [256+65792*512,65792*512]+[0,0,0]*5,
                    [2+512,2+5*512]+[1+s,4+3*s,1]*5],dtype=np.int64)
    w=wire(valid)
    n=5*len(valid)
    out=dict(valid=(w,n+8,0,oracle(valid)),empty=(b'',n,101,None),short=(w[:-1],n,101,None),
             long=(w+b'a',n,101,None),cap=(w,n-1,101,None),magic=(b'HIC1'+w[4:],n,102,None),
             rows=(w[:4]+struct.pack('<I',4097)+w[8:],n,102,None))
    for label,values in [('symbol',[257,0]),('before',[512,512]),('count',[0,258+258*512]),
                         ('after',[256,512]),('base',[2,1]),('top',[2**32-1,2**32-1]),
                         ('prefix',[3*s+3,3*s+3,0]),('suffix',[0,255*s+255,0]),
                         ('underflow',[s+1,s+2,1]),('right_mass',[0,2*s+1,0]),
                         ('empty_support',[0,1,0]),('empty_left',[s,2*s+2,1]),
                         ('full_support',[0,257*s+257,1]),('extra',[s+2,2*s+2,1]),
                         ('limit',[0,s+cap+1,0]),('overflow',[0,s+cap,2**32-1]),
                         ('reserved',[0,1<<31,0]),('left_missing',[1,s+2,1])]:
        a=valid.copy()
        if len(values)==2:
            a[-1,:2]=values
        else:
            a[-1,-3:]=values
        out[label]=(wire(a),n,103,None)
    return out


def evaluate(run,bank,q):
    t0=clock()
    a=collect(bank,q)
    step=prior.ROWS
    packets=[wire(a[i:i+step]) for i in range(0,len(q),step)]
    t1=clock()
    # Independent path from raw counts without decoding any packed field.
    values=prior.reference(prior.gather(bank,q+1))-prior.reference(prior.gather(bank,q))
    require(values.min()>0,'interval')
    t2=clock()
    logs=[]
    for i in range(0,len(packets),4):
        group={}
        for j,p in enumerate(packets[i:i+4],i):
            expected=values[j*step:(j+1)*step]
            group[str(j)]=p,len(expected)*5,0,expected
        logs.extend(run(group))
    t3=clock()
    return (values,dict(rows=len(q),batches=len(packets),bytes_in=sum(map(len,packets)),bytes_out=5*len(q)),
            dict(pack=t1-t0,reference=t2-t1,worker=t3-t2,native=sum(x[2] for x in logs)))


def panel(run,bank,q,idx,old):
    mass,io,time=evaluate(run,bank,q)
    heads=np.unique(q>>9)
    sample=heads[np.linspace(0,len(heads)-1,64,dtype=np.int64)]
    grid=(sample[:,None]<<9)+np.arange(257)
    other,check,more=evaluate(run,bank,grid.ravel())
    widths=other.reshape(grid.shape)
    prior.ticket_checks(np.column_stack((np.zeros(64,np.int64),widths.cumsum(axis=1))))
    loss=-np.log2(mass[idx]/prior.S).mean()
    require(len(idx)==old['targets'] and len(q)==old['queries'] and abs(loss-old['loss'])<1e-12
            and int(mass.min())==old['min'] and int(other.min())==old['alphabet_min'],'panel drift')
    return dict(queries=io,alphabet=check,targets=len(idx),tickets=2*len(other),loss=float(loss)),dict(queries=time,alphabet=more)


def study(chain,toolchain,compiler,repo,sgd):
    old=json.loads(Path(__file__).with_name('cumulative_results.json').read_bytes())['panels']
    out,times={},{}
    with build(chain,toolchain,compiler,adjacent=True) as (run,meta,compile_time):
        smoke=run(examples())
        for d in prior.DOMAINS:
            (counts,_,_,seen),_=prior.fit(repo,d)
            bank=prior.index(prior.levels(counts))
            for s in prior.SOURCES:
                k=d+'_'+s
                q,idx,*_=prior.views(repo,d,s,seen)
                out[k],times[k]=panel(run,bank,q,idx,old[k])
                print(k,file=sys.stderr,flush=True)
        _,counts,seen=prior.fit_sparse(sgd)
        bank=prior.index(prior.levels(counts))
        for k in ('dev','test'):
            q,idx,*_=prior.observations(sgd,k,seen)
            out[k],times[k]=panel(run,bank,q,idx,old[k])
            print(k,file=sys.stderr,flush=True)
    require(out.keys()==old.keys(),'missing panel')
    for field in ('bytes_in','bytes_out'):
        require(2*sum(m['queries'][field] for m in out.values())<=
                sum(m['transmitted'][field] for m in old.values()),'target missed')
    return dict(panels=out,identity=meta,wall_ns=dict(compiler=compile_time,panels=times),smoke={k:s for k,s,_ in smoke})


if __name__=='__main__':
    print(json.dumps(study(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
