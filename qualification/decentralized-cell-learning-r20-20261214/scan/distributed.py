"""Four local spawn workers and byte-exact undo. Only sufficient statistics cross during rounds."""
from sparse import *
import multiprocessing as mp
from itertools import product

ORDER=tuple(product(ELEVELS,HLEVELS))

def envelopes(cache):
    return np.asarray([bounds(cache[k],slice(None)) for k in ORDER],dtype='<f8')

def counts(cache,bias):
    return np.asarray([diagnostics(cache[k],slice(None),float(b)) for k,b in zip(ORDER,bias)],dtype='<u4')

def worker(pipe,p,x,y,shards):
    try:
        assert len(set(shards.tolist()))==1
        cache=evidence_cache(p,x,y,shards)
        pipe.send_bytes(envelopes(cache).tobytes())
        while True:
            message=pipe.recv_bytes()
            if not message:break
            assert len(message)==4*len(ORDER)
            pipe.send_bytes(counts(cache,np.frombuffer(message,dtype='<f4')).tobytes())
    finally:pipe.close()

def send_patch(live,target):
    # Public row order. Offsets are in the canonical concatenation of the 70 tensors.
    base=canonical(live)
    before=[]
    skip=0
    patch=[]
    for key in sorted(live):
        a=live[key].view('<u4').ravel()
        b=target[key].view('<u4').ravel()
        ids=np.flatnonzero(a!=b)
        if len(ids):
            assert key in (EMB,HEAD,BIAS)
            block=np.column_stack((skip+ids,a[ids],b[ids])).astype('<u4')
            patch.append(block)
            before.append((key,skip,len(block)))
        skip+=len(a)
    assert skip==803975
    raw=b''.join(p.tobytes() for p in patch)
    records=np.frombuffer(raw,dtype='<u4').reshape(-1,3)
    def apply_words(order,expected):
        # Deserialize against current tensor layout, independently of the writer's segments.
        assert canonical(live)==expected
        i=0
        n=0
        for key in sorted(live):
            a=live[key].view('<u4').ravel()
            rows=records[(records[:,0]>=i)&(records[:,0]<i+len(a))]
            ix=rows[:,0]-i
            assert np.array_equal(a[ix],rows[:,order])
            a[ix]=rows[:,3-order]
            i+=len(a)
            n+=len(ix)
        assert n==len(records)
    after=canonical(target)
    apply_words(1,base)
    assert canonical(live)==after
    apply_words(2,after)
    assert canonical(live)==base
    apply_words(1,base)
    assert canonical(live)==after
    return dict(before=base,model=after,transitions=len(records),word_payload_bytes=len(raw),patch_sha=sha(raw))

def merge(anchor,links):
    env=envelopes(anchor)
    for _,_,a in links.values():
        env[:,0]=np.maximum(env[:,0],a[:,0])
        env[:,1]=np.minimum(env[:,1],a[:,1])
    bias=env.mean(1).astype('<f4')
    assert np.isfinite(bias).all()
    payload=bias.tobytes()
    for pipe,_,_ in links.values():pipe.send_bytes(payload)
    total=counts(anchor,bias).astype('i8')
    for pipe,_,_ in links.values():
        assert pipe.poll(120)
        reply=pipe.recv_bytes()
        assert len(reply)==12*len(ORDER)
        total+=np.frombuffer(reply,dtype='<u4').reshape(-1,3)
    candidates=[]
    for (k,h),b,(low,high),(errs,wrong,n) in zip(ORDER,bias,env,total):
        candidates.append(dict(k=k,h=h,support=k+h+1,bias=float(b),gap=float(high-low),
                     wrong_slots=int(errs),exact=int(n-wrong),n=int(n)))
    return candidates

def run(p,e,check,select,test,ref):
    start=time.perf_counter()
    x,y,g,_=data(e,check,select,test)
    anchor=evidence_cache(p,x[g<0],y[g<0],g[g<0])
    live={k:v.copy() for k,v in p.items()}
    ctx=mp.get_context('spawn')
    open_={}
    trace=[]
    def close(j):
        pipe,proc,_=open_.pop(j)
        pipe.send_bytes(b'')
        pipe.close()
        proc.join(120)
        assert proc.exitcode==0
    try:
        for r in ref:
            active=r['active']
            for j in sorted(set(open_)-set(active)):close(j)
            new=sorted(set(active)-set(open_))
            opening={}
            for j in new:
                own=g==j
                pipe,other=ctx.Pipe()
                proc=ctx.Process(target=worker,args=(other,p,x[own],y[own],g[own]))
                proc.start()
                other.close()
                opening[j]=(pipe,proc)
            for j,(pipe,proc) in opening.items():
                assert pipe.poll(120)
                packet=pipe.recv_bytes()
                assert len(packet)==16*len(ORDER)
                open_[j]=(pipe,proc,np.frombuffer(packet,dtype='<f8').reshape(-1,2))
            if active:
                grid=merge(anchor,open_)
                kept=np.isin(g,[-1,*active])
                rebuilt=candidates(evidence_cache(p,x[kept],y[kept],g[kept]),active)
                for candidate,again in zip(grid,rebuilt):
                    for k in ('k','h','support','bias','wrong_slots','exact','n'):assert candidate[k]==again[k]
                    assert abs(candidate['gap']-again['gap'])<1e-9
                for limit in BUDGETS:
                    expected=r['states'][str(limit)]['model']
                    assert canonical(apply(p,best(grid,limit)))==canonical(apply(p,best(rebuilt,limit)))==expected
                current=best(grid,128)
                target=apply(p,current)
            else:target=p
            delta=send_patch(live,target)
            assert delta['model']==r['states']['128']['model']
            payload=(len(new)*16+len(active)*(4+12))*len(ORDER)
            trace.append(dict(active=active,created=new,training_bytes=payload,**delta))
            print('cohorts',active,delta['transitions'],flush=True,file=sys.stderr)
    finally:
        for j in list(open_):close(j)
    assert trace[4]['model']==PARENT and trace[-1]['model']==trace[0]['model']
    return dict(trace=trace,bytes=sum(q['training_bytes'] for q in trace),
                seconds=round(time.perf_counter()-start,5))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=options()
    p,c,e,check,select,test=load(args.archive,args.index)
    ref=json.loads((ROOT/'sparse.json').read_text())['trace']
    result=run(p,e,check,select,test,ref)
    if args.verify:
        old=json.loads((ROOT/'distributed.json').read_text())
        assert old['trace']==result['trace']
        print('verified independent processes, sparse words and recovery')
    else:print(json.dumps(result,indent=2,sort_keys=True))
