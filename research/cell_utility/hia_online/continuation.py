"""Evaluate a frozen compact continuation table with an isolated HIA worker."""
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
from .sparse_io import build
from .check import require

S = 1<<40
MAX = 1<<21
ROWS = 4096


def gather(bank,q):
    a = np.zeros((len(q),17),np.int64)
    a[:,0] = bank[0][q&511]
    a[:,1] = bank[0].sum()
    for j in ORDERS:
        k,v,h,n,t = bank[j]
        x = suffix(q,j)
        a[:,3*j-1] = lookup(k,v,x)
        a[:,3*j] = lookup(h,n,x>>9)
        a[:,3*j+1] = lookup(h,t,x>>9)
    return a


def wire(a):
    require(a.shape[1:]==(17,) and 0<len(a)<=ROWS and np.issubdtype(a.dtype,np.integer)
            and np.all((0<=a)&(a<1<<32)),"wire")
    return struct.pack('<4sI',b'HIK1',len(a))+a.astype('<u4').tobytes()


def reference(a):
    """Scalar Python integer calculation, exact half-up division by comparison of remainders."""
    def ratio(x,z):
        q,r = divmod(x,z)
        return q+int(2*r>=z)
    def row(y):
        v = ratio((256*y[0]+1)*S,256*y[1]+257)
        for j in range(2,17,3):
            c,n,t = y[j:j+3]
            if n:
                v = ratio(max(0,4*c-3)*S+3*t*v,4*n)
        return v
    return np.array([row(r) for r in a.tolist()],np.int64)


def cases():
    hi = [257,66049]+[MAX,MAX,1]*5
    zero = [0]*17
    rare = [0,65792]+[0,MAX,1]*5
    data = np.array([zero,hi,rare,[257,257]+[1,257,257]*5,[1,1]+[1,2,2]*5],np.int64)
    for n in range(1,512):
        p = int(reference(data[:1])[0])
        if 3*p%(4*n)==2*n:
            tie = [0,0]+[0]*12+[0,n,1]
            break
    else:
        # Construct an exact half tie with an alternative valid base.
        for b in range(1,258):
            p = ((256*b+1)*S+(256*b+257)//2)//(256*b+257)
            if p%4==2:
                tie = [b,b]+[0]*12+[0,1,1]
                break
    data = np.vstack([data,tie])
    frame = wire(data)
    size = len(data)*8
    out = dict(legal=(frame,size+11,0,reference(data)))
    large = np.tile(data[:1],(ROWS,1))
    out['max_rows'] = wire(large),ROWS*8,0,reference(large)
    for k,raw in [('cut',frame[:-1]),('extra',frame+b'x'),('none',b'')]:
        out[k] = raw,size,101,None
    out['short_output'] = frame,size-1,101,None
    for k,i in [('bad_magic',0),('no_rows',4),('too_many',4)]:
        out[k] = frame[:i]+struct.pack('<I',4097 if k=='too_many' else 0)+frame[i+4:],size,102,None
    for name,fields in [('base_count',[258,258]),('base_low',[1,0]),('base_total',[257,66050]),
                        ('other_symbols',[0,65793]),('large',[0,MAX+1,1]),('excess',[8,7,1]),
                        ('empty',[0,0,1]),('missing',[1,1,0]),('many',[1,258,258]),
                        ('absent',[0,257,257]),('crowded',[4,5,3]),('one',[3,5,1]),('width',[0,1,2])]:
        bad = data.copy()
        if len(fields)==3:
            bad[-1,-3:] = fields
        else:
            bad[-1,:2] = fields
        out[name] = wire(bad),size,103,None
    out["late"] = frame[:-4]+struct.pack('<I',258),size,103,None
    return out


def exact(run,bank,q):
    t = clock()
    a = gather(bank,q)
    require(a[:,3::3].max()<=MAX,"count range")
    raw = []
    for j in range(0,len(a),ROWS):
        raw.append(wire(a[j:j+ROWS]))
    u = clock()
    prior = reference(a)
    w = clock()
    rec = []
    for j in range(0,len(raw),4):
        cases_ = {}
        for b,block in enumerate(raw[j:j+4],j):
            values = prior[b*ROWS:(b+1)*ROWS]
            cases_[str(b)] = block,len(values)*8,0,values
        rec += run(cases_)
    finish = clock()
    cost = dict(gather_wire=u-t,integer_reference=w-u,isolated=finish-w,native=sum(r[2] for r in rec))
    return prior,dict(rows=len(q),batches=len(raw),wire=sum(map(len,raw)),output=len(prior)*8,
                      max_n=int(a[:,3::3].max())),cost


def panel(run,bank,q,idx,expected):
    refs,info,cost = exact(run,bank,q)
    estimate = refs/S
    base = evaluate(bank,q,.75)[0]
    delta = np.abs(estimate-base)
    require(delta.max()<=3/S+1e-15,"absolute error")
    current = -np.log2(base[idx]).mean()
    require(abs(current-expected)<1e-10,"frozen loss")
    zeros = int((refs[idx]==0).sum())
    loss = None if zeros else float(-np.log2(estimate[idx]).mean())
    histories = np.unique(q>>9)
    selected = histories[np.linspace(0,len(histories)-1,64,dtype=np.int64)]
    all_q = (selected[:,None]*512+np.arange(257)).ravel()
    sums,extra,more = exact(run,bank,all_q)
    deviation = np.abs(sums.reshape(-1,257).sum(axis=1)-S)
    require(deviation.max()<=3*257,"alphabet bound")
    return (dict(**info,targets=len(idx),max_abs=float(delta.max()),zero_targets=zeros,loss=loss,
                 true=float(current),min_word=int(refs.min()),alphabet=extra,
                 max_normalization_units=int(deviation.max())),dict(queries=cost,alphabet=more))


def study(chain,toolchain,compiler,repo,sgd):
    checks = json.loads((GEN/'discount/results.json').read_bytes())
    times,out,layout = {},{},{}
    with build(chain,toolchain,compiler,continuation=True) as (run,meta,compile_time):
        smoke = run(cases())
        for d in DOMAINS:
            (counts,_,_,seen),_ = fit(repo,d)
            t = clock()
            bank = index(levels(counts))
            layout[d] = clock()-t
            for s in SOURCES:
                k = d+'_'+s
                q,idx,*_ = views(repo,d,s,seen)
                out[k],times[k] = panel(run,bank,q,idx,checks['panels'][k]['metrics']['KN']['loss'])
                print(k,file=sys.stderr,flush=True)
        _,counts,seen = fit_sparse(sgd)
        t = clock()
        bank = index(levels(counts))
        layout['sgd'] = clock()-t
        for k in ('dev','test'):
            q,idx,*_ = observations(sgd,k,seen)
            out[k],times[k] = panel(run,bank,q,idx,checks['panels'][k]['metrics']['KN']['loss'])
            print(k,file=sys.stderr,flush=True)
    return dict(panels=out,identity=meta,wall_ns=dict(layout=layout,compiler=compile_time,panels=times),
                smoke={k:s for k,s,_ in smoke})


if __name__=='__main__':
    print(json.dumps(study(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
