"""Use identical histogram messages for an extra BP baseline, without original row order."""
from temporal import tx,rx
from summarize import *

def expand(active):
    rows=[]
    for account,step,z in active.records():
        u,v,w=z
        rows.append((np.repeat(u,w.astype(int)),np.repeat(v,w.astype(int)),np.full(int(w.sum()),step==0)))
    m,y0,base=map(np.concatenate,zip(*rows))
    x=np.column_stack([unpack(m),np.ones(len(m))])
    return x,np.eye(27)[y0],base

def fit(x,t,base,seed):
    q,r=np.flatnonzero(base),np.flatnonzero(~base)
    if seed is None:seed=compare.bp(x[q],t[q],8)
    if not len(r):return seed,seed
    picks=np.random.default_rng(731).choice(q,min(len(q),len(r)),replace=False)
    a=np.sort(np.r_[picks,r])
    return seed,compare.bp(x[a],t[a],1,seed)

def run():
    rows,_,_=read()
    pred=np.full((len(FRAMES),3,len(y)),255,dtype='u1')
    records=[]
    for i,blocks,te in d.splits(True):
        reg=Registry('hist',i)
        rr=blocks[0]
        blocks=blocks+[rr[owner[rr]==np.random.default_rng(7573+i).choice(np.unique(owner[rr]))]]
        prev={}
        seed=None
        for j,step in enumerate(FRAMES):
            r=blocks[abs(step)]
            w=0
            for o in sorted(set(owner[r])):
                q=r[owner[r]==o] if step>=0 else []
                msg=frame(UPLINK.index('hist'),i,j,int(o),len(q),encode('hist',q) if len(q) else b'')
                reg.update(msg,j)
                w+=len(msg)+ACK
            n=len(reg.packets)
            assert [w,reg.size()]==rows[12*i+j]['wire']['hist'][:2]
            if j==11:seed=None
            t0=time.process_time_ns()
            x,t,base=expand(reg)
            seed,m=fit(x,t,base,seed)
            dt=time.process_time_ns()-t0
            # Original vs new cohort is already encoded in the registration step.
            backup=frame(61,i,j,65535,n,compare.serialize(seed,False))
            if j==0:initial=digest(m,'bp')
            if j==10:assert digest(m,'bp')==initial
            if j==11:
                a=rr[~np.isin(owner[rr],owner[r])]
                mask=X[a]@BINARY
                h=a[np.lexsort((y[a],mask,owner[a]))]
                assert digest(m,'bp')==digest(compare.bp(compare.bpx(h),Y[h],8),'bp')
            choices=[]
            for b,bits in enumerate(BITS):
                raw=pack_model(m,'bp',bits)
                orig=frame(47+b,i,j,65535,len(te),raw)
                actual=len(orig)+ACK
                cost=actual
                if bits<64 and j:
                    delta=frame(79,i,j,65535,len(te),tx(raw,prev[bits],'bp',bits))
                    assert rx(parse(delta)[-1],prev[bits],'bp',bits)==raw
                    cost=min(cost,len(delta)+ACK)
                prev[bits]=raw
                p=receive(parse(orig)[-1],'bp',bits,te)
                pred[j,b,te]=p
                copy=n*ACK+reg.size()+len(backup)+ACK+actual
                choices.append([actual,cost,copy,int(np.sum(p==y[te]))])
            records.append([w,dt,choices])
    totals={}
    for b,bits in enumerate(BITS):
        stream=[q for j,q in enumerate(records) if j%12<11]
        fees=np.array([[u,*m[b]]for u,dt,m in stream])
        up,full,delta,cold,ok=map(int,fees.sum(0))
        mid=fees[5::11]
        totals[bits]=dict(online=up+full,temporal=up+delta,ok=ok,
           full_with_mid=up+full+int(mid[:,3].sum()),
           temporal_with_mid=up+delta+int(mid[:,3].sum()+mid[:,1].sum()) if bits<64 else None,
           full_with_all=up+full+cold,
           temporal_with_all=up+delta+cold+full if bits<64 else None,
           fit_seconds=sum(q[1] for q in stream)/1e9,
           founder=int((pred[11,b]==y).sum()))
    assert np.all(pred<27)
    np.savez_compressed(HERE/'fairbp.npz',p=pred)
    (HERE/'fairbp.json').write_text(json.dumps(dict(totals=totals,records=records),separators=(',',':'))+'\n')
    print(totals)
if __name__=='__main__':run()
