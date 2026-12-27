"""Construct and seal real candidate weights without reading any scoring texts."""
from identity import *
from prompts import TASKS,panels,KEEP,GENERAL
from solver import solve,target,quality,ARMS,GRID
import sys
DST=Path('fit-v1')
def sources():
    return {k:sha(Path(k).read_bytes()) for k in ['acquire.py','model.py','identity.py','compile_plan.py',
      'prompts.py','solver.py','PROTOCOL.md','alignment.json','smoke.json']}
def sl(z,idx):return tuple(v[idx] for v in z)
def stack(*zs):return tuple(torch.cat(v) for v in zip(*zs))
def tail_check(m,z):
    r=m.residual(z)
    return dict(equal=digest(r)==digest(z[2]),error=float((r-z[2]).abs().max()))
def milliseconds(clock):return (time.process_time_ns()-clock)/1.e6
def getnet():
    m=Net()
    assert json.loads(Path('alignment.json').read_bytes())['meta']==m.meta
    assert m.h==896 and m.d==4864
    return m
def fit_task(m,key,p,w,on):
    idx=list(TASKS).index(key)
    check()
    t0=time.process_time_ns()
    words,x,ids,n=panels(key)
    output=np.asarray(list(map(m.token,words)))
    assert all(m.tok.encode(q,add_special_tokens=False)[-1]==m.token(' '+q.split()[-1]) for q in x)
    z=m.extract(x+n)
    k=len(x)
    val_words,v,iy,o=panels(key,True)
    assert val_words==words
    batch=m.extract(v+o)
    b=m.score(batch,iy,output,w)
    first=(v+o)[:8]
    initial=twin(m,first,sl(batch,slice(8)))
    assert initial['equal'],initial
    input_ms=milliseconds(t0)
    clock=time.process_time_ns()
    vec,r,note=target(z[2][:k].float().numpy(),on,output,ids,m.eps)
    elapsed=milliseconds(clock)
    meta=dict(name=key,meta=m.meta,code=sources(),target=note,first=initial,before=b,
             prep_ms=input_ms,target_ms=elapsed,tails=[tail_check(m,v0) for v0 in [z,batch,w]],arms={})
    hold={}
    for mode,h,info in solve(z[0][:k].float().numpy(),r,p,z[0][k:].float().numpy(),333127+idx):
        c=time.process_time_ns()
        grid=[]
        for gain in GRID:
            new=m.proposed(h,vec,gain)
            with m.apply(new):
                q=m.score(batch,iy,output,w)
                diff=q['nll']-b['nll']
                val=quality(q['hit'],q['fp'],diff)
                grid.append(dict(gain=gain,value=val,sha=digest(new),right=q['right'],false=q['false'],delta=diff))
        pick=max(grid,key=lambda t:t['value'])
        new=m.proposed(h,vec,pick['gain'])
        assert digest(new)==pick['sha']
        with m.apply(new):
            fresh=twin(m,first,sl(batch,slice(8)))
            assert fresh['equal'],fresh
            changed=int((new!=m.base).sum())
            length=float((new.float()-m.base.float()).norm())
        assert digest(m.w)==m.pin
        meta['arms'][mode]=dict(details=info,validation_ms=milliseconds(c),grid=grid,sha=pick['sha'],
                  selected=pick['gain'],value=pick['value'],n=changed,length=length,check=fresh)
        hold[mode]=h
        print('validated',key,mode,flush=True)
    assert list(meta['arms'])==ARMS
    assert initial==twin(m,first,sl(batch,slice(8)))
    buf=io.BytesIO();np.savez(buf,vec=vec,**hold)
    data=buf.getvalue()
    meta.update(deployment=False,payload=sha(data),rollback=digest(m.w),forward_ms=milliseconds(t0))
    store(DST/(key+'.npz'),data)
    store(DST/(key+'.json'),pack(meta))
def verify(key):
    d=json.loads((DST/(key+'.json')).read_bytes())
    assert d['name']==key and d['code']==sources()
    assert d['payload']==sha((DST/(key+'.npz')).read_bytes())
    assert d['rollback']==d['meta']['projection'] and set(d['arms'])==set(ARMS)
    return d
def main():
    assert __debug__
    DST.mkdir(exist_ok=True,mode=0o700)
    m=getnet()
    p=m.extract(KEEP,True)[0].float().numpy()
    w=m.extract(GENERAL,True)
    on=(m.out.weight.detach().float()*m.norm.weight.detach().float()).numpy()
    done={}
    for k in TASKS:
        if not (DST/(k+'.json')).exists():fit_task(m,k,p,w,on)
        d=verify(k)
        assert d['meta']==m.meta
        done[k]=sha(pack(d))
        print('sealed',k,done[k],flush=True)
    seal=pack(dict(tasks=done,inputs=sources(),model=m.meta))
    store(DST/'seal.json',seal)
    print(pack(dict(sha=sha(seal),arms=len(ARMS),tasks=len(TASKS))).decode())
if __name__=='__main__':main()
