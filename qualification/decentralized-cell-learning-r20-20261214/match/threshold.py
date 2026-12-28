"""Paired timing for one bias, holding both the representation and all slopes fixed."""
from scalar import *
from adam import SEED,BATCH
from additional import scalar_models,measure,GROUPS

METHODS=['interval','fast','newton','adam']
ROUNDS=13

def fast_cuts(s,best,rival):
    # A float64 sum gets rounded to float32 before comparing against the other fixed logits.
    # A tie favours jump iff all maximising rival IDs exceed 3.
    best=np.asarray(best,'f4')
    prefer=rival>3
    direction=np.where(prefer,-np.inf,np.inf).astype('f4')
    adjacent=np.nextafter(best,direction)
    threshold=(best.astype('f8')+adjacent)*.5-s
    candidate=order32(threshold)
    lo,hi=int(order32(-256)),int(order32(256))
    assert np.isfinite(threshold).all() and (candidate>lo).all() and (candidate<hi).all()
    def wins(index):
        observed=(s+value32(index).astype('f8')).astype('f4')
        return (observed>best)|((observed==best)&prefer)
    q=candidate+(~wins(candidate)).astype('u4')
    q-=wins(q-1).astype('u4')
    miss=~wins(q)|wins(q-1)
    if miss.any():q[miss]=cutpoints(s[miss],best[miss],rival[miss])
    assert wins(q).all() and not wins(q-1).any()
    return q,int(miss.sum())

def adam_bias(m,y,bias,rate):
    rng=np.random.default_rng(SEED)
    labels=(y==3).reshape(-1,48).astype('f8')
    values=m.reshape(-1,48)
    b=float(bias)
    first=second=0.
    steps=0
    for _ in range(16):
        ix=rng.permutation(len(labels))
        def ordered(x):return x[ix].ravel()
        x=ordered(values)
        t=ordered(labels)
        for start in range(0,len(t),BATCH*48):
            ids=slice(start,start+BATCH*48)
            grad=float((expit(x[ids]+b)-t[ids]).mean())
            first=.9*first+.1*grad
            second=.999*second+.001*(grad*grad)
            steps+=1
            b-=rate*(first/(1.-.9**steps))/(np.sqrt(second/(1.-.999**steps))+1.e-8)
    b=float(np.float32(b))
    return b,dict(rate=rate,steps=steps,epochs=16,post_gradient=float((expit(m+b)-labels.ravel()).mean()))

def trial(data,start,md,s,scores,y,W,base,method):
    ts=clock()
    nold=len(data.arrays['trainold']['ids'])
    slow=method in ('interval','fast')
    details={}
    if slow:
        other=scores.astype('f4')
        best=other.max(1)
        rival=other.argmax(1)
        if method=='interval':keys=cutpoints(s,best,rival)
        else:
            keys,n=fast_cuts(s,best,rival)
            details['fallback']=n
        low,high,bad=intervals(keys.reshape(-1,48),rival.reshape(-1,48),y.reshape(-1,48))
        assert not bad[:nold].any()
        details['n']=len(keys)
        details['cut_digest']=canonical({'cut':keys})
    else:
        margin=s-logsumexp(scores,axis=1)
    charge={'setup':elapsed(ts)}
    choices=[]
    charge['cases']=[]
    for j in (0,1):
        b=clock()
        if method=='newton':bias,diag=newton(margin,y,nold*48,W[3,128],bool(j))
        elif method=='adam':bias,diag=adam_bias(margin,y,W[3,128],(.02,.1)[j])
        else:bias,diag=sweep(low,high,nold,bool(j))
        fit=elapsed(b)
        b=clock()
        candidate=W.copy()
        candidate[3,128]=bias
        child=assign(md[start],candidate)
        digest=canonical(child)
        write=elapsed(b)
        b=clock()
        metrics=dev(data,start,head(child))
        validation=elapsed(b)
        choices.append(dict(id=j,bias=bias,diagnosis=diag,dev=metrics,model=digest,
                   changed=support(md[start],child),total=support(md['raw'],child),
                   change=float(np.linalg.norm(candidate-head(md[start])))))
        charge['cases'].append(dict(fit=fit,write=write,dev=validation))
    selection=choose(choices,base)
    charge['elapsed']=elapsed(ts)
    return dict(candidates=choices,selected=selection,diagnosis=details),charge

def initial(args):
    stamp=clock()
    md=models(args)
    data=Material(args.work,['trainold','trainnew','devold','devnew'])
    spent={'load':elapsed(stamp)}
    stamp=clock()
    start='embed'
    X,y=data.train(start)
    W=head(md[start])
    base=dev(data,start,W)
    W[3,:128]=W[:3,:128].mean(0).astype('f4')
    b0=W[3,128]
    W[3,128]=0.
    z=score(X[:,:128],W)
    raw=z[:,3].copy()
    z[:,3]=-np.inf
    W[3,128]=b0
    spent['common']=elapsed(stamp)
    args_=(data,start,md,raw,z,y,W,base)
    candidates={}
    records={key:[] for key in METHODS}
    warm={}
    for key in METHODS:
        candidates[key],warm[key]=trial(*args_,key)
    first=candidates['interval']
    fast=candidates['fast']
    assert first['diagnosis']['cut_digest']==fast['diagnosis']['cut_digest']
    assert first['candidates']==fast['candidates'] and first['selected']==fast['selected']
    existing=read_json('scalar')['results'][start]['mean']
    for key in ('newton','interval'):
        for name in ('selected','candidates'):assert existing[key][name]==candidates[key][name]
    rng=np.random.default_rng(33207)
    orders=[]
    for i in range(ROUNDS):
        order=rng.permutation(METHODS).tolist()
        orders.append(order)
        for key in order:
            current,time_used=trial(*args_,key)
            assert current==candidates[key]
            records[key].append(time_used)
        print('round',i+1,'of',ROUNDS,file=sys.stderr,flush=True)
    # The previous partial mean cases are the only conditions evaluated in this timing study.
    return dict(results={start:dict(baseline=base,mean=candidates)},orders=orders,
                 timing=spent|dict(repeated=records,warm=warm))

def evaluate(args,proposal):
    stamp=clock()
    md=models(args)
    data=Material(args.work,GROUPS)
    with np.load(args.work/'audit.npz',allow_pickle=False) as fp:
        old={k:fp[k] for k in fp.files}
    assert canonical(old)==read_json('preparation')['audit_sha']
    keys={}
    models_out={}
    audit={}
    for method,current in proposal['results']['embed']['mean'].items():
        keys[method]={}
        for policy,j in current['selected'].items():
            model=md['embed']
            expected=None
            if j>=0:
                chosen=current['candidates'][j]
                W=head(model)
                W[3,:128]=W[:3,:128].mean(0).astype('f4')
                W[3,128]=chosen['bias']
                model=assign(model,W)
                expected=chosen['dev']
                assert canonical(model)==chosen['model']
                edits=receipt(md['embed'],model)
                assert canonical(replay(edits,replay(edits,md['embed']),True))==canonical(md['embed'])
            h=canonical(model)
            keys[method][policy]=h
            if h not in models_out:
                record,bill=measure(data,'embed',model,expected,old['old'],old['truth'])
                models_out[h]=record
                audit[h]=bill
    proposal['keys']=keys
    proposal['models']=models_out
    proposal['timing'].update(models=audit,check=elapsed(stamp),peak_rss_kib=rss())
    return proposal

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=CLI().parse_args()
    t=clock()
    out=evaluate(a,initial(a))
    out['timing']['total']=elapsed(t)
    emit('threshold',out,a.verify,['timing'])
