"""Monotone cumulative rounding and inverse selection on a complete positive grid."""
import json
from pathlib import Path
import struct
import sys
from time import perf_counter_ns as clock

import numpy as np
from generation.discount.probability import build as index,levels,evaluate
from generation.discount.study import views
from generation.suffix import ORDERS,fit_sparse,suffix,lookup
from generation.teachers.fit import DOMAINS,SOURCES,fit
from generation.collisions import observations
from generation.data import HERE as GEN
from .continuation import S,MAX,ROWS
from .sparse_io import build
from .check import require


def gather(bank,q):
    r = q&511
    require(np.all(r<=257),"rank")
    x = np.empty((len(q),23),dtype=np.int64)
    x[:,0] = r
    x[:,1] = np.r_[0,bank[0].cumsum()][r]
    x[:,2] = int(bank[0].sum())
    for j in ORDERS:
        k,v,h,total,t = bank[j]
        end = suffix(q,j)
        b = np.searchsorted(k,end)
        a = np.searchsorted(k,(end>>9)<<9)
        c = np.r_[0,v.cumsum()]
        x[:,4*j-1] = c[b]-c[a]
        x[:,4*j] = lookup(h,total,end>>9)
        x[:,4*j+1] = b-a
        x[:,4*j+2] = lookup(h,t,end>>9)
    return x


def reference(data):
    def rnd(x,d):
        q,r = divmod(x,d)
        return q+int(2*r>=d)
    def total(row):
        r,c,n = row[:3]
        p = rnd((256*c+r)*S,256*n+257)
        for j in range(3,23,4):
            u,m,a,b = row[j:j+4]
            if m:
                p = rnd(S*(4*u-3*a)+3*b*p,4*m)
        return r+rnd((S-257)*p,S)
    return np.array([total(row) for row in data.tolist()],np.int64)


def wire(a):
    require(a.shape[1:]==(23,) and 0<len(a)<=ROWS and np.issubdtype(a.dtype,np.integer)
            and np.all((0<=a)&(a<1<<32)),"wire")
    return struct.pack('<4sI',b'HIC1',len(a))+a.astype('<u4').tobytes()


def cases():
    valid = np.array([[257,66049,66049]+[0,0,0,0]*5,[256,65792,66049]+[0,0,0,0]*5,
                      [0,0,0]+[0,0,0,0]*5,[257,66049,66049]+[MAX,MAX,257,257]*5,
                      [128,128,256]+[1,2,1,2]*5,[1,0,65792]+[0,MAX,0,1]*5,
                      [256,65792,65792]+[MAX,MAX,256,256]*5],dtype=np.int64)
    f = wire(valid)
    n = 8*len(valid)
    tests = {"valid":(f,n+9,0,reference(valid))}
    for name,fields in [('wide',[258,0,0]),('count',[1,258,258]),('base',[256,0,258]),
                        ('sum',[256,3,2]),('limit',[257,66050,66050]),('left',[2,1,1,1]),
                        ('missing',[1,2,0,1]),('mass',[1,1,1,2]),('right',[1,5,1,1]),
                        ('outside',[1,5,1,4]),('headroom',[2,2,3,3]),('prefix',[1,2,1,0]),
                        ('range',[MAX+1,MAX+1,1,1]),('last',[0,0,0,257])]:
        bad = valid.copy()
        if len(fields)==3:
            bad[-1,:3] = fields
        else:
            bad[-1,-4:] = fields
        tests[name] = wire(bad),n,103,None
    tests['empty'] = b'',n,101,None
    tests['short'] = f[:-1],n,101,None
    tests['long'] = f+b'Z',n,101,None
    tests['cap'] = f,n-1,101,None
    tests['magic'] = b'HIK1'+f[4:],n,102,None
    tests['n'] = b'HIC1'+struct.pack('<I',4097)+f[8:],n,102,None
    return tests


def exact(run,bank,q):
    start = clock()
    packed,inv = np.unique(q,return_inverse=True)
    x = gather(bank,packed)
    frames = [wire(x[i:i+ROWS]) for i in range(0,len(x),ROWS)]
    prepared = clock()
    want = reference(x)
    prior = clock()
    logs = []
    for i in range(0,len(frames),4):
        bundles = {}
        for j,f in enumerate(frames[i:i+4],i):
            values = want[j*ROWS:(j+1)*ROWS]
            bundles[str(j)] = f,len(values)*8,0,values
        logs.extend(run(bundles))
    result = want[inv.ravel()].reshape(q.shape)
    return (result,dict(rows=len(x),bytes_in=sum(map(len,frames)),bytes_out=len(x)*8,batches=len(frames)),
            dict(pack=prepared-start,reference=prior-prepared,worker=clock()-prior,native=sum(v[2] for v in logs)))


def ticket_checks(cdfs):
    widths = np.diff(cdfs,axis=1)
    require((widths>0).all() and (cdfs[:,0]==0).all() and (cdfs[:,-1]==S).all(),"positive CDF")
    require((widths.sum(axis=1)==S).all(),"sum")
    for row in cdfs:
        for tickets in (row[:-1],row[1:]-1):
            require(np.array_equal(np.searchsorted(row,tickets,side='right')-1,np.arange(257)),"tickets")
    return widths


def panel(run,bank,q,idx,expected):
    boundaries,io,cost = exact(run,bank,np.c_[q,q+1])
    mass = boundaries[:,1]-boundaries[:,0]
    before = evaluate(bank,q,.75)[0]
    abs_err = np.abs(mass/S-before)
    require(abs_err.max()<=263/S+1e-15 and mass.min()>0,"positivity or absolute error")
    loss = -np.log2(before[idx]).mean()
    fixed = -np.log2(mass[idx]/S).mean()
    require(abs(loss-expected)<1e-10,"float loss")
    heads = np.unique(q>>9)
    sample = heads[np.linspace(0,len(heads)-1,64,dtype=np.int64)]
    grid = sample[:,None]*512+np.arange(258)
    cdfs,extra,more = exact(run,bank,grid)
    widths = ticket_checks(cdfs)
    values = evaluate(bank,(grid[:,:-1]).ravel(),.75)[0]
    discrepancy = np.abs(widths.ravel()/S-values)
    require(discrepancy.max()<=263/S+1e-15,"alphabet error")
    return (dict(queries=len(q),targets=len(idx),min=int(mass.min()),max_abs=float(abs_err.max()),
                 max_relative=float((abs_err/before).max()),base=float(loss),loss=float(fixed),
                 transmitted=io,alphabet=extra,alphabet_min=int(widths.min()),tickets=2*widths.size,
                 max_all=float(discrepancy.max())),dict(queries=cost,alphabet=more))


def study(chain,toolchain,compiler,repo,sgd):
    golden = json.loads((GEN/'discount/results.json').read_bytes())['panels']
    times,out = {},{}
    with build(chain,toolchain,compiler,cumulative=True) as (run,meta,compile_time):
        smoke = run(cases())
        for d in DOMAINS:
            (counts,_,_,seen),_ = fit(repo,d)
            bank = index(levels(counts))
            for s in SOURCES:
                k = d+'_'+s
                q,idx,*_ = views(repo,d,s,seen)
                out[k],times[k] = panel(run,bank,q,idx,golden[k]['metrics']['KN']['loss'])
                print(k,file=sys.stderr,flush=True)
        _,counts,seen = fit_sparse(sgd)
        bank = index(levels(counts))
        for k in ('dev','test'):
            q,idx,*_ = observations(sgd,k,seen)
            out[k],times[k] = panel(run,bank,q,idx,golden[k]['metrics']['KN']['loss'])
            print(k,file=sys.stderr,flush=True)
    return dict(panels=out,identity=meta,wall_ns=dict(compiler=compile_time,panels=times),
                smoke={k:s for k,s,_ in smoke})


if __name__=='__main__':
    print(json.dumps(study(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
