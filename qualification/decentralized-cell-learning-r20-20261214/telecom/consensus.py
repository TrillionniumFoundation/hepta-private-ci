"""Multiprocess, signed pair-support voting for exactly realizable readouts."""
import run
import hashlib, argparse, json
from itertools import combinations, permutations, product
from multiprocessing import get_context
from pathlib import Path
import numpy as np
from shift import training
from world import Suite

def summary(x,y):
    # Aggregate local existence (not counts) of any two signed literals and
    # an output. The diagonal contains the one-literal projections.
    z=np.stack([1-x,x],axis=2).reshape(len(x),2*x.shape[1])
    support=np.stack([z.T@(z*col[:,None]) for col in np.stack([1-y,y],axis=2).reshape(len(y),2*y.shape[1]).T])
    u,v=np.triu_indices(2*x.shape[1])
    return np.packbits(support[:,u,v]>0,bitorder='little').tobytes()

def worker(pipe,x,y):
    try:
        pipe.send_bytes(summary(x,y))
    finally:
        pipe.close()

def join(chunks):
    assert chunks and len(set(map(len,chunks)))==1
    return np.bitwise_or.reduce([np.frombuffer(a,dtype='u1') for a in chunks]).tobytes()

def decode(buf,p,m):
    u,v=np.triu_indices(2*p)
    z=np.unpackbits(np.frombuffer(buf,dtype='u1'),bitorder='little')
    if len(z)!=(len(u)*2*m+7)//8*8 or z[len(u)*2*m:].any():
        raise ValueError('bad summary length or padding')
    s=np.zeros((2*m,2*p,2*p),bool)
    s[:,u,v]=s[:,v,u]=z[:len(u)*2*m].reshape(2*m,-1)
    return s.reshape(m,2,2*p,2*p)

def gates(t):
    neg,pos=t
    if not pos.any():return (),1
    if not neg.any():return (),0
    L=range(len(pos))
    for a in L:
        if not (neg[a,a] or pos[a^1,a^1]):return (a,),1
    for a,b in combinations(L,2):
        if a//2==b//2:continue
        if not (neg[a,b] or pos[a^1,a^1] or pos[b^1,b^1]):return (a,b),2
        if not (pos[a^1,b^1] or neg[a,a] or neg[b,b]):return (a,b),1
    # No pure three-way AND or OR in this class: those need a third-order query.
    for ix in combinations(range(len(pos)//2),3):
        for signs in product(range(2),repeat=3):
            abc=tuple(2*i+b for i,b in zip(ix,signs))
            if all(not(neg[a,b] or pos[a^1,b^1]) for a,b in combinations(abc,2)):
                return abc,2
            for j in range(3):
                a,b,c=abc[j:]+abc[:j]
                if not (neg[a,a] or neg[b,c] or pos[a^1,b^1] or pos[a^1,c^1]):
                    return (a,a,b,c),2
                if not (pos[a^1,a^1] or pos[b^1,c^1] or neg[a,b] or neg[a,c]):
                    return (a,a,b,c),3
    return None

def materialize(buf,p,m):
    weights=np.zeros((p+1,m),np.int64)
    for j,t in enumerate(decode(buf,p,m)):
        row=gates(t)
        if row is None:return None
        lits,threshold=row
        weights[-1,j]=1-2*threshold
        for a in lits:
            weights[a//2,j]+=2 if a%2 else -2
            weights[-1,j]+=2*(not a%2)
    return weights

def tests():
    x=(np.arange(8)[:,None]>>np.arange(3))&1
    y=(np.arange(256)[:,None]>>np.arange(8))&1
    feasible=0
    for col in y:
        r=materialize(summary(x,col[:,None]),3,1)
        if r is not None:
            assert np.array_equal((x@r[:-1]+r[-1]>0).ravel(),col)
            feasible+=1
    # 2 constants, 6 literals, 24 binary, 8 majorities, 48 asymmetric.
    assert feasible==88
    # Two different negative supports with identical pair projections.
    # Only the even-parity one is consistent with ternary AND plus positive 111.
    panels=[np.vstack([x[x.sum(1)%2==i],[1,1,1]]) for i in (0,1)]
    labels=np.array([0,0,0,0,1])[:,None]
    assert summary(panels[0],labels)==summary(panels[1],labels)
    assert np.array_equal(panels[0].all(1),labels[:,0])
    assert not np.array_equal(panels[1].all(1),labels[:,0])
    return feasible

def experiment(s):
    x,y,group=training(s,groups=True)
    p,m=x.shape[1],y.shape[1]
    ctx=get_context('spawn')
    owners=group%4
    jobs=[]
    for j in range(4):
        r,w=ctx.Pipe(False)
        job=ctx.Process(target=worker,args=(w,x[owners==j],y[owners==j]))
        job.start()
        w.close()
        jobs.append((r,job))
    chunks=[]
    for r,job in jobs:
        chunks.append(r.recv_bytes())
        r.close()
        job.join()
        assert job.exitcode==0
    result={}
    for mask in range(1,16):
        rows=np.array([bool(mask>>j&1) for j in owners])
        packet=join([a for j,a in enumerate(chunks) if mask>>j&1])
        assert packet==summary(x[rows],y[rows])
        assert packet==join([packet,packet])
        w=materialize(packet,p,m)
        assert w is not None
        miss=((x@w[:-1]+w[-1]>0)!=y)
        assert not miss[rows].any()
        result[mask]=dict(rows=int(rows.sum()),errors_205=int(miss.sum()),
          sha256=hashlib.sha256(packet).hexdigest(),head=hashlib.sha256(w.astype('<i8').tobytes()).hexdigest())
    ref=w.tolist()
    for order in permutations(range(4)):
        live={}
        for j in (*order,*order):
            if j in live:del live[j]
            else:live[j]=chunks[j]
            if live:
                assert hashlib.sha256(join(list(live.values()))).hexdigest()==result[sum(1<<i for i in live)]['sha256']
        assert not live
    return dict(full=ref,panels=result,workers=4,task_groups=len(set(group)),summary_bytes=sum(map(len,chunks)),
        pooled_bytes=len(chunks[0]),packed_input_bits=int(x.size+y.size),reordered_nonempty_steps=24*7,
        realizable_cube_labels=tests())

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    d=experiment(Suite(a.repo))
    (a.out/'consensus.json').write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
    print('passed')
