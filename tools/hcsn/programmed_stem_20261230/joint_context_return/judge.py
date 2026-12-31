"""Score the frozen intervention after verifying the old control and independently rebuilt keys."""
import sys,struct,json,tempfile
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import harness as h
from harness import sha,run
NAMES=['pool','near','growing','share10','unbound_s','top_s','bounded_s','unbound_g','top_g','bounded_g']
CATEGORIES=['short','new_context','base_match','stream_match','new_successor','join']
STOPS=[32768,131072]

def packed(scores,which):
    sel=scores[which]
    if not len(sel):return {}
    return {name:[len(sel),*[round(float(v),11) for v in row]]
              for name,row in zip(NAMES,sel.mean(axis=0),strict=True)}

def groups(raw,data,plan,base,scores):
    seen=set()
    old=set()
    known=set()
    for n,key,y,mass in struct.iter_unpack('<B Q B I',memoryview(base)[4:]):
        if n==8:
            k=key.to_bytes(8,'big')
            known.add(k)
            old.add(k+bytes((y,)))
    starts={part['t'] for part in plan['pieces']}
    tag=[]
    for i in range(len(data)):
        if i in starts:start=i
        if not i or (i-1)%64+1<8:z=0
        else:
            a,b=data[i-8:i],data[i-8:i+1]
            if a not in known:z=1
            elif b in old:z=2
            elif b in seen:z=3
            else:z=4
            known.add(a)
            seen.add(b)
        assert raw[i,30]==z
        if z and i-start<8:z=5
        tag.append(z)
    tag=np.array(tag)
    source=np.zeros(len(data),int)
    piece=[]
    for part in plan['pieces']:
        l=part['t']
        r=l+part['hi']-part['lo']
        source[l:r]=part['title']
        piece.append(dict(t=l,book=part['title'],arms=packed(scores,slice(l,r))))
    cats={name:packed(scores,tag==j) for j,name in enumerate(CATEGORIES)}
    books={str(code):packed(scores,source==code) for code in h.editions.BOOKS}
    return tag,dict(fields=['n','nll','brier','accuracy'],piece=piece,category=cats,book=books)

def effects(raw,scores,tag):
    # The candidate and its parent see the same outcome. Check the probability
    # ratio, debit accounting, per-prefix bounds, leaders and intervention schedule.
    target=tag==4
    t=np.arange(1,len(raw)+1)
    all_data={}
    for arm,parent,j in [(6,3,0),(9,2,1)]:
        u=raw[:,31+j]
        activated=np.isin(raw[:,30],[2,3,4])
        assert np.all(u[activated]>0) and np.all(u<=1+1.e-10)
        laws=[]
        for op in range(3):
            pos=arm-2+op
            delta=raw[:,33+3*j+op]
            assert (delta>=0).all() and (delta<=1/16).all() and not delta[~activated].any()
            if op==0:assert (delta[activated]==1/16).all()
            ratio=1.-delta
            use=raw[:,30]==4
            ratio[use]+=delta[use]/u[use]
            observed=scores[:,pos,0]-scores[:,parent,0]
            assert np.max(abs(observed+np.log(ratio)))<1.e-11
            flips=int(np.count_nonzero(raw[:,3*pos+2]!=raw[:,3*parent+2]))
            if op:assert flips==0
            laws.append(dict(arm=NAMES[pos],flips=flips,positive=int(np.count_nonzero(delta>0)),
                  new_mean_delta=float(delta[target].mean()),hit_change=int(scores[:,pos,2].sum()-scores[:,parent,2].sum())))
        loss=scores[:,arm,:2]-scores[:,parent,:2]
        credit=1.+t/65536.
        spent=np.cumsum(loss,axis=0)
        wallet=raw[:,39+2*j:41+2*j]
        residual=credit[:,None]-spent-wallet
        assert abs(residual).max()<1.e-7 and wallet.min()>=-1e-7
        selected=loss[target,0]
        available=np.vstack(([1.,1.],wallet[:-1]))+1/65536
        d0=raw[:,34+3*j]
        expected=np.minimum.reduce([d0,-np.expm1(-available[:,0]/2),available[:,1]/8])
        actual=raw[:,35+3*j]
        assert np.max(abs(expected-actual))<1.e-10
        assert np.max(loss[:,0]-(-np.log1p(-actual)))<1.e-11
        assert np.max(loss[:,1]-4*actual)<1.e-11
        assert len(selected)>0 and selected.max()<=1.e-11
        widened=int(np.sum(actual<d0-1.e-12))
        all_data[NAMES[arm]]=dict(controls=laws,ratio_verified=True,cap_active=widened,
            wallet_min=wallet.min(axis=0).tolist(),accounting_error=float(abs(residual).max()),
            max_per_step=loss.max(axis=0).tolist(),max_prefix=spent.max(axis=0).tolist(),total=spent[-1].tolist(),
            strict_whole=bool((spent[-1]<=0.).all()),
            new=dict(n=len(selected),better=int((selected<0.).sum()),equal=int((selected==0.).sum()),
                     worse=int((selected>0.).sum()),mean_improvement=float(-selected.mean()),
                     passed=bool(-selected.mean()>=.01)))
    return all_data

def measure(temp,work,plan):
    seq=h.stream(work,plan)
    raw=h.execute(temp,seq,'live')
    assert np.isfinite(raw).all()
    no_intervention=h.execute(temp,seq,'control')
    assert (raw[:,:43]==no_intervention[:,:43]).all()
    del no_intervention
    prefix=16384
    tail=h.execute(temp,seq[:prefix]+bytes([0x54])*129,'control')
    assert np.array_equal(tail[:prefix,:43],raw[:prefix,:43])
    y=np.frombuffer(seq,'u1')
    scores=raw[:,:30].reshape(-1,10,3).copy()
    scores[:,:,2]=(scores[:,:,2]==y[:,None])
    old=run.invoke(temp,seq,'control')
    ref=run.decode(old)
    assert np.array_equal(ref[:,[7,8,9,17]],scores[:,:4])
    previous=sha(old[:,:336].tobytes())
    del old
    verify=h.inputs.snapshots(work,temp,seq,ref,points=(*STOPS,len(seq)))
    del ref
    tag,summary=groups(raw,seq,plan,(temp/'base').read_bytes(),scores)
    effect=effects(raw,scores,tag)
    withdraw=[]
    assert np.array_equal(np.flatnonzero(raw[:,43]),np.concatenate([np.arange(s,s+257) for s in STOPS]))
    for t in STOPS:
        ix=slice(t,t+257)
        entry={k:dict(law_changed=int(raw[ix,44+2*j].sum()),delta_nll=float(raw[ix,45+2*j].sum()))
               for j,k in enumerate(['bounded_s','bounded_g'])}
        withdraw.append(dict(t=t,stale=entry))
    scores_full={k:run.metrics(scores[:,i]) for i,k in enumerate(NAMES)}
    return dict(forecast=sha(raw[:,:43].tobytes()),with_shadow=sha(raw.tobytes()),original=previous,
                prefix=prefix,verified=verify,withdraw=withdraw,scores=scores_full,effects=effect),summary

def main(work,out):
    global np
    work=work.resolve()
    identity=h.seal()
    assert h.REG==h.editions.register(work/'context_return/new')
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=work/'context_return') as tmp:
        d=Path(tmp)
        projection=h.build(work,d)
        np=h.inputs.np
        main={}
        for k,plan in zip('AB',h.REG['streams'],strict=True):
            trial,section=measure(d,work,plan)
            trial['strata']=run.write(out,'PARTS_'+k+'.json',section)
            main[k]=trial
        run.write(out,'RESULTS.json',dict(source=identity,projection=projection,streams=main))
if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit('WORK_ROOT NEW_DIR')
    main(*map(Path,sys.argv[1:]))
