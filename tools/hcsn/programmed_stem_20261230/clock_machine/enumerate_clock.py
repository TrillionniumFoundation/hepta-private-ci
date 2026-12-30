"""Generate and certify all reachable input prefixes without using text or label data."""
from pathlib import Path
from hashlib import sha256
import argparse,json,sys
import numpy as np
from bindings import Kernel,guard,Q,ThetaMemory
from clock import H,start,minimize,compact,pack,encode,decode

D=12

def sha(b):return sha256(b).hexdigest()
def save(dst,a):
    dst.write_text(json.dumps(a,sort_keys=True,indent=1)+'\n',encoding='utf-8')

def expand_all(kernel):
    levels=[np.zeros(1,dtype='<u4')]
    states=np.zeros((1,27),dtype='<u4')
    counts=0
    runs=[]
    orig=ThetaMemory(backend='q24')
    # Compare every HIA mode and published gain on every edge to unmodified ThetaMemory.step.
    for k in range(1,D+1):
        rows,g,calls=kernel.expand(states)
        counts+=calls
        closest=1.
        for lo in range(0,len(states),2048):
            end=min(len(states),lo+2048)
            s=slice(3*lo,3*end)
            orig.reset()
            orig._state=np.repeat(states[lo:end],3,axis=0).astype(np.int64)
            y=orig.step(.5*np.tile(np.arange(3),end-lo),dt=.27)
            guard(np.array_equal(orig._state,rows[s]))
            exact=np.minimum(1.,2*y)*65536
            guard(np.array_equal(g[s],np.rint(exact)))
            closest=min(closest,float(np.min(np.abs(exact-np.floor(exact)-.5))))
        runs.append(dict(k=k,prefixes=len(rows),hia=calls,closest_half_tick=closest,
                         saturation=int(np.sum(g==65536)),published_sha256=sha(g.tobytes())))
        states=rows
        levels.append(g)
    guard(counts==27*(start(D+1)-1))
    u=2.**-53
    gamma=54*u/(1-54*u)
    bound=gamma*(1+gamma)*131072*1.000001
    guard(all(r['closest_half_tick']>2*bound for r in runs))
    return levels,dict(steps=runs,total_hia=counts,modes=27,dt=.27,
        t=kernel.T.tolist(),weights_hex=[float(w).hex() for w in kernel.W],
        float_error_tick_upper=bound,states_mismatched=0,gains_mismatched=0)

def as_trits(i,k):
    return ''.join(str(i//(3**r)%3) for r in reversed(range(k)))

def prove(levels):
    # Independent equivalence test by comparing all published suffix vectors as contiguous bytes.
    widths={}
    splits=[]
    witnesses={}
    for cap in range(D+1):
        layers=minimize(levels[:cap+1])
        widths[cap]=[len(a) for a,b in layers]
        for k,(r,ix) in enumerate(layers):
            n=3**k
            sig=np.concatenate([x.reshape(n,-1) for x in levels[k:cap+1]],axis=1)
            view=np.ascontiguousarray(sig).view(np.dtype(('V',sig.shape[1]*4))).reshape(-1)
            independent,idx=np.unique(view,return_index=True)
            guard(len(r)==len(independent) and len(np.unique(ix[idx]))==len(r))
            # Exact coverage of all continuations. Prefix codes may differ from class ids.
            if cap==k:continue
            more=len(r)-widths[cap-1][k]
            guard(more>=0)
            if not more:continue
            d=cap-k
            splits.append(dict(age=k,future=d,new_classes=more))
            if d in witnesses:continue
            old=np.ascontiguousarray(sig[:,:-3**d])
            old=old.view(np.dtype(('V',old.shape[1]*4))).reshape(-1)
            order=np.argsort(old,kind='stable')
            cut=np.flatnonzero((old[order[:-1]]==old[order[1:]]) & (ix[order[:-1]]!=ix[order[1:]]))[0]
            i,j=map(int,order[cut:cut+2])
            v=levels[cap].reshape(n,-1)
            delta=int(np.flatnonzero(v[i]!=v[j])[0])
            witnesses[d]=dict(age=k,a=as_trits(i,k),b=as_trits(j,k),future=d,
                suffix=as_trits(delta,d),gain=int(levels[k][i]),after=[int(v[i,delta]),int(v[j,delta])])
    report=[]
    for k in range(D+1):
        y=[widths[h][k] for h in range(k,D+1)]
        report.append(dict(age=k,prefixes=3**k,by_remaining=y,
            bits=[(x-1).bit_length() for x in y],full_history_bits=(3**k-1).bit_length(),
            exact_history_if_remaining_at_least=y.index(3**k) if 3**k in y else None))
    return dict(through=D,widths=report,distinguishing_witnesses=witnesses,new_classes=splits)

def build(root):
    kernel=Kernel()
    levels,checks=expand_all(kernel)
    minimal=prove(levels)
    payload=pack(levels[:H+1])
    table=encode(payload)
    bank=decode(table,sha(payload))
    reload=bank.levels()
    guard(all(np.array_equal(a,b) for a,b in zip(reload,levels[:H+1],strict=True)))
    off,readout,next_=compact(reload)
    shared=dict(horizon=H,ternary_nodes=start(H+1),history_bytes=len(payload),
        payload_sha256=sha(payload),compiled_bytes=off.nbytes+readout.nbytes+next_.nbytes,
        compact_offsets=off.tolist(),compact_nodes=len(readout),compact_transitions=next_.size,
        packed_runtime_column=2,reference_numpy_i64=216,reference_native_u32=108)
    save(root/'NUMERIC.json',checks)
    save(root/'MINIMUM.json',minimal)
    save(root/'SHARED.json',shared)
    (root/'GAINS.z.base64').write_bytes(table)
    (root/'TABLE.sha256').write_text(sha(payload)+'\n')
    print(json.dumps(shared,sort_keys=True))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    build(p.parse_args().folder)
