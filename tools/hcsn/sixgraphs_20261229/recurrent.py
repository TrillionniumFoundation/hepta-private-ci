"""A single physically identical 24-page bank, queried up to four times per task."""
import math,json,os,sys,tempfile,resource
from pathlib import Path
from time import perf_counter as now
from hashlib import sha256
import numpy as np
from .panel import panel,describe,coverage,direct,bind,check
from ..multihop_20261229.facts import codes,encode,decode,START,USED,D,L
from ..multihop_20261229.native import Writer
from ..multihop_20261229.physical import Resident,block,destination,GAIN,CLOCK,NORMAL


def install(kit,keys,values,writer):
    model=Resident(kit)
    check(0<len(keys)<=L*D and len(set(keys))==len(keys)==len(values),'bank')
    bits=writer.emit(values)
    check(bits.tobytes()==(NORMAL*codes(values,32)).tobytes(),'native values')
    v=np.concatenate([codes([s for s,p in keys],32),codes([p for s,p in keys],16)],axis=1)
    gain=np.float32(GAIN*math.sqrt((512+64+32)/D+1.e-6))
    changes=nonzero=unused=0
    pages=[]
    for i in range(L):
        idx=slice(i*D,(i+1)*D)
        k=v[idx]
        n=len(k)
        pages.append(n)
        for op in ('drive','time','gate','out'):
            w=model.tensors[block(i,op+'.weight')]
            b=model.tensors[block(i,op+'.bias')]
            view=w if op=='out' else w[:,:USED]
            before=view.copy()
            old=b.copy()
            view.fill(0)
            b.fill(0)
            if op=='drive':
                w[:n,START:START+32]=gain*k[:,:32]
                w[:n,1:17]=gain*k[:,32:]
                b[:n]=-47*GAIN
                b[n:]=-GAIN
            elif op=='time':
                b.fill(CLOCK)
            elif op=='out':
                w[destination(0),:n]=bits[idx].T
            changes+=int(np.count_nonzero(before!=view)+np.count_nonzero(b!=old))
            nonzero+=int(np.count_nonzero(view)+np.count_nonzero(b))
            if op!='out':unused+=int(np.count_nonzero(w[:,USED:]))
    return model,dict(scalars=sum(a.size for a in model.tensors.values()),changed=changes,occupied=pages,
                active_fields=len(keys)*82,rewritten_region_nonzero=nonzero,reserved_nonzero=unused,
                tensors=len(model.tensors),parent=model.parent,edited=model.digest())


def rollout(model,queries,reencode=False,batch=256):
    t=now()
    steps=[]
    live=list(range(len(queries)))
    carried=None
    paths=[[] for _ in queries]
    for step in range(4):
        if not live:break
        digest=[sha256() for _ in range(3)]
        dest=[]
        future=[]
        changed=0
        drift=0.
        exact=0
        for offset in range(0,len(live),batch):
            js=live[offset:offset+batch]
            q=[(paths[j][-1] if step else queries[j][0],(queries[j][1][step],)) for j in js]
            addr=encode(q)
            if step and not reencode:
                addr[:,0,START:START+32]=carried[offset:offset+len(js)]
            x=np.zeros((len(q),1,32),dtype='<f4')
            h,heads,state=model.forward(x,address=addr)
            for a,d in zip((h,np.concatenate(list(heads.values()),axis=-1),state),digest):
                d.update(np.ascontiguousarray(a).data)
            y=decode(h,q)
            for row,(j,out) in enumerate(zip(js,y)):
                if not out:continue
                raw=h[row,0,destination(0)]
                codes_ref=codes(out,32)[0]
                err=float(np.max(np.abs(raw-codes_ref)))
                drift=max(drift,err)
                changed+=int(np.count_nonzero(raw!=codes_ref))
                exact+=1
                paths[j].append(out[0])
                if step+1<len(queries[j][1]):
                    future.append(j)
                    dest.append(raw.copy())
        steps.append(dict(hop=step+1,attempts=len(live),answered=exact,next_inputs=len(future),
                          max_deviation=drift,noncanonical_words=changed,hashes=[d.hexdigest() for d in digest]))
        live=future
        carried=np.asarray(dest)
    check(not live,'hop cap')
    return list(map(tuple,paths)),dict(steps=steps,attempts=sum(r['attempts'] for r in steps),seconds=now()-t)


def run(kit,mq,pq,out):
    db,keys,queries,order=panel(mq,pq)
    t=now()
    with tempfile.TemporaryDirectory() as tmp:
        writer=Writer(tmp)
        m,phys=install(kit,keys,[db[k] for k in keys],writer)
    build=now()-t
    a,raw=rollout(m,queries)
    print('carried',raw['seconds'],bind(a),file=sys.stderr,flush=True)
    b,snap=rollout(m,queries,True)
    check(m.digest()==phys['edited'],'mutated')
    t=now()
    ref=direct(db,queries)
    table=now()-t
    receipt=dict(size='0.1B',slots=D*L,panel=describe(db,keys,queries,order),physical=phys,
             threads=os.environ['OPENBLAS_NUM_THREADS'],peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             build=build,hia=writer.report,through=raw,requantized=snap,table_seconds=table,
             paths=bind(a),snapped=bind(b),reference=bind(ref),raw_unequal=sum(x!=y for x,y in zip(a,ref)),
             snapped_unequal=sum(x!=y for x,y in zip(b,ref)),coverage=coverage(queries,a,ref,order))
    for name,y in [('loop',a),('snap',b)]:
        (out/(name+'.paths')).write_text(json.dumps(y,separators=(',',':')))
    (out/'loop.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print('reencoded',snap['seconds'],bind(b),bind(ref),file=sys.stderr,flush=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:5]))
