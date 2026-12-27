"""Verify a fixed plan, replay real BF16 writes and roll back. No optimizer here."""
import zlib
from compile_plan import *
from prompts import STRESS
from contexts import contexts,decoder
PIN='151e2af1c6ab0a192cb8a3b677c49ae2da1811b0b15324e811d2d501744ee7fc'
DATA='cbbe3564078b46ff87936c011c25aa7b5d67d289ae0d752e2a02c8c9fbe13198'
R=Path('score-v1')

def bind(m):
    pin=(DST/'seal.json').read_bytes()
    assert sha(pin)==PIN
    meta=json.loads(pin)
    assert m.meta==meta['model'] and meta['inputs']==sources()
    assert meta['tasks']=={k:sha(pack(verify(k))) for k in TASKS}
    data=Path('score.z').read_bytes()
    assert sha(data)==DATA
    d=json.loads(zlib.decompress(data))
    assert set(d['keys'])==set(TASKS)
    return d,dict(fit=PIN,score=DATA,code={f:sha(Path(f).read_bytes()) for f in ('contexts.py','evaluate.py')})

@torch.no_grad()
def summary(pred,sizes,y,ids,nll,stress,base,offset):
    n=len(y)
    assert sum(sizes)==len(pred) and sizes[-1]==60 and n+60==len(pred)
    good=pred[:n]==ids[y]
    bad=np.isin(pred[n:],ids)
    hits=[int(sum(g)) for g in np.split(good,np.cumsum(sizes[:-2]))]
    assert len(hits)+1==len(sizes)
    delta=nll-base
    pos=float(good.mean())
    fp=float(bad.mean())
    return dict(n=n,right=int(good.sum()),hit=pos,by_group=hits,fp=fp,false=int(bad.sum()),neg=len(bad),
          top=sha(pred.tobytes()),nll=nll,delta=delta,stress=stress-offset,
          quality=quality(pos,fp,delta),odd_even=[int(bad[j::2].sum()) for j in (0,1)])
def task(m,k,d,z0,z1,baseline,binds):
    assert digest(m.w)==m.pin
    p=R/(k+'.json')
    if p.exists():
        v=json.loads(p.read_bytes())
        assert v['binds']==binds and v['task']==k and v['restored']==m.pin and v['baseline']==baseline
        return v
    t=time.process_time_ns()
    groups,words,y=contexts(d,k)
    ids=np.array([m.token(s) for s in words])
    batches=[m.extract(q,bs=64) for q in groups]
    assert all(tail_check(m,z)['equal'] for z in batches)
    sizes=list(map(len,groups))
    texts=sum(groups,[])
    def predict():
        return np.concatenate([m.logits(z).argmax(1).numpy() for z in batches])
    def result(pred,nll,stress):
        return summary(pred,sizes,y,ids,nll,stress,*baseline)
    base=predict()
    match=twin(m,groups[0],batches[0])
    assert match['equal']
    original=result(base,*baseline)
    # Postprocessing affects the greedy decision only. Its probability distribution is unmodified.
    fixed=base.copy();fire=0
    for i,q in enumerate(texts):
        out=decoder(q,TASKS[k])
        if out:
            fixed[i]=m.token(out)
            fire+=1
    outside=[sum(decoder(a[:j],TASKS[k]) is not None for a in part for j in range(1,len(a)+1))
             for part in [d['nll'],STRESS]]
    plan=verify(k)
    w=np.load(DST/(k+'.npz'),allow_pickle=False)
    assert set(w.files)=={'vec',*ARMS}
    entry=dict(task=k,baseline=baseline,binds=binds,source=d['pins'][k],sizes=sizes,
              input=sha(pack(texts)),before=original,decoder=result(fixed,*baseline),fires=fire,
              extra_character_prefix_matches=outside,original=match,methods={},extract_cpu_ms=milliseconds(t))
    seen={}
    for mode in ARMS:
        t=time.process_time_ns()
        a=plan['arms'][mode]
        edit=m.proposed(w[mode],w['vec'],a['selected'])
        sig=digest(edit)
        assert sig==a['sha'] and int((edit!=m.base).sum())==a['n']
        with m.apply(edit):
            pred=predict()
            parity=twin(m,groups[0],batches[0]) if mode=='full' else None
            if parity:assert parity['equal']
            if sig not in seen:
                ll,c=m.nll(z0)
                st,e=m.nll(z1)
                seen[sig]=(ll/c,st/e)
            res=result(pred,*seen[sig])
        assert digest(m.w)==m.pin
        entry['methods'][mode]=dict(res,sha=sig,parity=parity,ms=milliseconds(t))
        print('scored',k,mode,flush=True)
    assert np.array_equal(base,predict())
    entry.update(restored=digest(m.w),unique=len(seen))
    store(p,pack(entry))
    return entry
def main():
    assert __debug__
    R.mkdir(exist_ok=True,mode=0o700)
    m=getnet()
    d,meta=bind(m)
    t=time.process_time_ns()
    z=m.extract(d['nll'],all_tokens=True,bs=32)
    s=m.extract(STRESS,all_tokens=True,bs=32)
    checks=[tail_check(m,q) for q in (z,s)]
    assert all(c['equal'] for c in checks)
    a,n=m.nll(z)
    b,l=m.nll(s)
    baseline=[a/n,b/l]
    groups={}
    print('ready',n,l,flush=True)
    ms=milliseconds(t)
    for k in TASKS:
        v=task(m,k,d,z,s,baseline,meta)
        groups[k]=sha(pack(v))
        print('recorded',k,groups[k],flush=True)
    assert bind(m)[1]==meta and digest(m.w)==m.pin
    doc=pack(dict(binds=meta,model=m.meta,checks=checks,n=n,stress=l,baseline=baseline,
                  base_cpu_ms=ms,tasks=groups,restored=m.pin,active=False))
    store(R/'report.json',doc)
    print(pack(dict(sha=sha(doc),tasks=len(groups))).decode())
if __name__=='__main__':main()
