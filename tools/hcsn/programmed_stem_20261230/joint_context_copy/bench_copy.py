"""Score held-out streams. No annotations or file offsets are passed to the predictor."""
from pathlib import Path
import sys,json,hashlib,tempfile,math
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import windows
import setup as engine
from setup import run,ARMS,sha,check,STOPS

def source():
    raw=(D/'SOURCE.sha256').read_bytes()
    for row in raw.decode().splitlines():
        digest,name=row.split()
        assert name==Path(name).name
        check(D/name,digest)
    return sha(raw)

def audit(seq,y,data,a):
    # Independent rolling dictionary and literal position-by-position one-hot similarity.
    last={}
    dictionary=np.full(len(y),-1)
    for t in range(8,len(seq)):
        key=seq[t-8:t]
        if key in last and t-last[key]<=1024:
            dictionary[t]=seq[last[key]]
        last[key]=t
    assert np.array_equal(dictionary,a[:,7,4])
    assert np.array_equal(dictionary>=0,data[:,52])
    queries=np.lib.stride_tricks.sliding_window_view(y,8)
    sampled=sorted(set([9,10,1023,1024,1032,1033,*np.linspace(11,len(y)-1,257,dtype=int)]))
    err=0.
    for t in sampled:
        k=np.arange(max(8,t-1024),t)
        same=(queries[k-8]==queries[t-8]).sum(axis=1)
        logit=4.*same-(t-1-k)/256.
        u=np.exp(logit-logit.max())
        p=np.bincount(y[k],weights=u/u.sum(),minlength=256)
        err=max(err,abs(float(data[t,53]-p.max())),abs(float(data[t,54]-p[y[t]])))
    assert err<1.e-11
    active=a[:,:,3].astype(bool)
    assert np.array_equal(active,a[:,:,4]>=0)
    assert np.array_equal(active[:,8],np.arange(len(y))>=9)
    assert np.array_equal(active[:,9],(data[:,52]==1)&(data[:,53]>=.7))
    assert np.array_equal(active[:,1],active[:,2]|active[:,3])
    assert not (active[:,2]&active[:,3]).any()
    assert not (active[:,3]&(data[:,50]==1)).any()
    assert np.isfinite(data).all()
    p=np.exp(-a[:,0,0])
    residual=0.
    for j in range(1,len(ARMS)):
        on=active[:,j]
        assert np.array_equal(a[~on,j,:3],a[~on,0,:3])
        if j<8:
            assert np.array_equal(a[on,j,2],a[on,j,4])
            value=(a[:,j,4]==y)
        else:value=data[:,54]
        q=np.where(on,.25*p+.75*value,p)
        residual=max(residual,float(abs(-np.log(q)-a[:,j,0]).max()))
    assert residual<1.e-11
    return dict(dictionary_rows=len(y),softmax_rows=len(sampled),softmax_max_abs=err,nll_max_abs=residual)

def score(seq,items,data,tag):
    y=np.frombuffer(seq,dtype='u1')
    n=len(y)
    a=data[:,:50].reshape(n,10,5)
    tests=audit(seq,y,data,a)
    def table(ids,starts=None,old=None):
        r=a[ids]
        hit=r[:,:,2]==y[ids,None]
        active=r[:,:,3]>0
        lost=(~hit)&hit[:,0,None]
        gained=hit&(~hit[:,0,None])
        wrong=active&(~hit)
        values=dict(hits=hit,offers=active,wrong=wrong,lost=lost,gained=gained)
        group={'n':len(r)}
        if starts is not None:
            group['spans']=len(starts)
            any_span=lambda v:np.logical_or.reduceat(v,starts,axis=0)
            ok=~any_span(~hit)
            values.update(complete=ok,broken=~ok&ok[:,0,None],fixed=ok&~ok[:,0,None],
                          used=any_span(active),wrong_spans=any_span(wrong))
        if old is not None:
            stale=wrong&(r[:,:,2]==y[old,None])
            values.update(stale=stale,stale_spans=any_span(stale))
        sums={k:v.sum(axis=0)for k,v in values.items()}
        losses=r[:,:,:2].sum(axis=0)
        group['arms']={name:dict(nll=float(losses[j,0]),brier=float(losses[j,1]),
                              **{k:int(v[j])for k,v in sums.items()})for j,name in enumerate(ARMS)}
        return group
    groups={'stream':table(slice(None))}
    def part(name,rows,key='target',stale=False):
        starts=np.cumsum([0]+[it['width']for it in rows[:-1]])
        def coords(label):
            return np.concatenate([np.arange(it[label],it[label]+it['width']) for it in rows])
        groups[name]=table(coords(key),starts,coords('source') if stale else None)
    full=tag!='code'
    part('all',items,stale=full)
    for mode in sorted(set(it['mode'] for it in items)):
        part('kind_'+mode,[it for it in items if it['mode']==mode],stale=full)
    if full:part('first_value',items,'source')
    if tag=='mixed':
        def positive(it):return it['mode'] in ('exact','style','latest')
        good=[it for it in items if positive(it)]
        part('in_range',[it for it in good if it['gap']<=1024],stale=True)
        part('out_of_range',[it for it in good if it['gap']>1024],stale=True)
        for gap in windows.GAPS:
            part('gap_'+str(gap),[it for it in good if it['gap']==gap],stale=True)
        for length in windows.LENGTHS:
            part('width_'+str(length),[it for it in good if it['width']==length and it['gap']<=1024],stale=True)
        for mode in windows.MODES:
            part('within_'+mode,[it for it in items if it['mode']==mode and it['gap']<=1024],stale=True)
        latest=[dict(width=it['width'],target=it['source'],source=it['source']-13-it['width'])for it in items if it['mode']=='latest']
        part('same_key_update',latest,stale=True)
        part('old_value',latest,'source')
        part('before_space',[dict(width=2,target=it['target']-2)for it in items if it['mode']=='space'])
    return dict(length=n,sequence_sha256=sha(seq),raw_sha256=sha(memoryview(data).cast('B')),
                groups=groups,independent=tests)

def evaluate(work,stage,seq,items,tag):
    y=np.frombuffer(seq,dtype='u1')
    assert len(y)%64==0 and len(y)>STOPS[-1]
    data,cost=engine.evaluate(stage,seq,'live')
    control,base=engine.evaluate(stage,seq,'control')
    assert np.array_equal(data,control)
    del control
    tail,_=engine.evaluate(stage,seq[:16384]+b'X'*139,'control')
    assert np.array_equal(tail[:16384],data[:16384])
    ref=run.decode(run.invoke(stage,seq,'control'))
    assert np.array_equal(ref[:,17,:2],data[:,:2])
    assert np.array_equal(ref[:,17,2],data[:,2]==y)
    result=score(seq,items,data,tag)
    result.update(control=True,tail=16384,matched_share10=True,
                  snapshots=engine.h.inputs.snapshots(work,stage,seq,ref,points=(*STOPS,len(seq))))
    return result,dict(with_rollback=cost,control=base)

def decisions(all_results):
    old=all_results['legacy']['groups']
    a,b=[old[k]['arms']['share10'] for k in ('first_value','all')]
    assert (a['hits'],a['complete'],b['hits'],b['complete'])==(2862,0,40331,2)
    main=all_results['mixed']['groups']
    pos=main['in_range']
    v=pos['arms']
    assert pos['spans']==168
    plus=v['copy']['complete']
    code=all_results['code']['groups']
    rec=code['kind_recent']['arms']
    entire=code['stream']['arms']
    return dict(mixed95=plus>=.95*pos['spans'],
                mixed_strict=all(plus>v[k]['complete']for k in ['share10','dictionary','attention']),
                no_transfer=all(main['kind_'+k]['arms']['copy']['offers']==0 for k in ('scope','near_key')),
                code_recent=all(rec['copy'][k]>rec['share10'][k]for k in ('complete','hits')),
                code_stream=entire['copy']['hits']>=entire['share10']['hits'] and all(
                    entire['copy'][k]<=entire['share10'][k]for k in ('nll','brier')))

def main(root,dest):
    global np
    work=root/'joint_context_copy'
    source_digest=source()
    lock,held=windows.lock(work)
    assert lock==json.loads((D/'REGISTER.json').read_bytes())
    dest.mkdir()
    results={}
    stats={}
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage=Path(tmp)
        engine.build(root,stage)
        np=engine.h.inputs.np
        for tag,(seq,items) in {'legacy':engine.old(),**held}.items():
            report,stats[tag]=evaluate(root,stage,seq,items,tag)
            results[tag]=report
            run.write(dest,tag+'.json',report)
    run.write(dest,'timing.json',stats)
    run.write(dest,'decision.json',dict(source=source_digest,passed=decisions(results)))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    main(*(Path(v).resolve()for v in sys.argv[1:]))
