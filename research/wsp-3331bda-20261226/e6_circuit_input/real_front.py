"""Real-valued layer control. Point fits below are diagnostic only."""
from excite import *
from cases import variant,joined,add_draws,SEEDS,Patch,apply,contaminate,fits,encode
from study_input import save
from dense_solver import design,project,data
from evaluation import evaluate

BUDGETS=(24,36,44)
SECOND=711340813
METRIC=85417511
EXTRAS=['CONTINUOUS.md','COMPLEMENT.md','rank_input.py','excite.py','real_front.py','seal.json']
INPUT_KEYS=[j for j in range(86)if j!=6]


def make_manifest():
    return dict(files={p:sha256((HERE_I/p).read_bytes()).hexdigest()for p in EXTRAS},
                seeds=[SECOND,ASEED,METRIC],bits=BUDGETS)


def replace(cfg,t):
    _,_,v,d=arrays(cfg['network'])
    return reload_cfg(dict(cfg,network=mapping(t[:,:85],t[:,85],v,d)))


def defect(cfg,index):
    noisy=add_draws(cfg,index)
    t=joined(noisy['network'])
    delta=np.random.default_rng(METRIC+index).normal(0.,.03,t.shape)
    assert np.count_nonzero(delta)==4128
    return replace(noisy,t+delta)


def log_front(cfg,panel,x,index,bits):
    w,b,v,d=arrays(cfg['network'])
    a=actor(cfg)
    y=[]
    for (p,s),r in zip(panel,x,strict=True):
        assert np.array_equal(bus_values(p,s,a),r[:-1])
        y.append(w@r[:-1]+b)
    y=np.stack(y)
    n,d=y.shape
    rng=np.random.default_rng(METRIC+500+index)
    c=encode(y,bits)+rng.integers(-1,2,(n,d))
    gone=int(rng.integers(n))
    deleted=np.arange(n)!=gone
    packed=c[deleted]
    bad=rng.integers(n-1,size=d)
    packed[bad,np.arange(d)]+=(1<<(bits-4))*rng.choice([-1,1],d)
    return packed*(2.**-bits),deleted,bad


def decode_front(H,y,bits):
    # Omit one row per channel. Computing each SVD only once supports all 48
    # hidden rows even if the outliers occupy different states.
    n,d=y.shape
    eps=8.*2.**-bits
    loss=np.full((2,d),np.inf)
    params=np.zeros((2,H.shape[1],d))
    culprit=np.full((2,d),-1)
    for j in range(-1,n):
        selected=np.arange(n)!=j
        A=H[selected]
        B=y[selected]
        u,s,v=np.linalg.svd(A,full_matrices=False)
        rhs=u.T@B
        for i,lam in enumerate((0.,eps)):
            fit=v.T@(rhs*(s/(s*s+lam**2))[:,None])
            score=np.sum((A@fit-B)**2,0)+np.sum(fit**2,0)*lam**2
            if j<0:
                if i==1:ordinary=fit
                continue
            mask=score<loss[i]
            params[i][:,mask]=fit[:,mask]
            culprit[i,mask]=j
            loss[i,mask]=score[mask]
    return {'ridge':(params[1].T,culprit[1]),'plain':(ordinary.T,None),
            'free':(params[0].T,culprit[0])}


def head(cfg,obs):
    matrices=design(cfg['network'],obs.x)
    params=[]
    for k,h in enumerate(matrices):
        y,_=data(obs.y[k],obs.bits,k)
        loss=np.inf
        for i in range(len(y)):
            used=np.arange(len(y))!=i
            t=np.linalg.lstsq(h[used],y[used],rcond=None)[0]
            rss=float(np.sum((h[used]@t-y[used])**2))
            if rss<loss:loss=rss;best=t
        params.append(best)
    net=project(cfg['network'],params)
    return reload_cfg(dict(cfg,network=net))


def true_coordinates(t,keys):
    q=t.copy()
    q[:,5]+=.5*q[:,6]
    if 75 not in keys:
        q[:,43:75]-=q[:,75:76]
        q[:,85]+=q[:,75]
    return q[:,keys]


def assess(cfg,H,y,bad,proxy,obs,bits,base,cases,stats,keys):
    t=joined(cfg['network'])
    for mode,(estimate,removed)in decode_front(H,y,bits).items():
        ident=base+'/'+str(bits)+'/'+mode
        p=np.zeros((48,86))
        p[:,keys]=estimate
        err=proxy@(p-t).T
        stats[ident]=dict(pre=float(abs(err).max()),rms=float(np.mean(err**2)**.5),
             words=float(abs(estimate-true_coordinates(t,keys)).max()),
             hits=int(sum(removed==bad))if removed is not None else None)
        if mode=='free':continue
        # The inverse ignores every entry from the damaged network. Keep the
        # healthy readout only for the explicit privileged control.
        fitted=replace(cfg,p)
        cases[ident]=head(fitted,obs)
        if mode=='ridge':cases[ident+'+oracle']=fitted


def fronts(cfg):
    result={}
    stats={}
    tests=all_designs(cfg)
    tests['actual88']=panel(ASEED,88)
    for key,q in tests.items():
        h,x=columns(cfg,q)
        stats[key]=diagnose(h,x,q)
        keys=KEEP
        if key=='actual88':
            A=actual(x)
            stats[key]['certificate']=certificate(A)
            stats[key]['scaled_sigma_min']=float(np.linalg.svd(A,compute_uv=False)[-1])
            keys=INPUT_KEYS
            h=x[:,keys]
            s=np.linalg.svd(h,compute_uv=False)
            stats[key]['actual_sigma_min']=float(s[-1])
        z=np.linalg.svd(h,full_matrices=False)[2][-1]
        delta=.125*z/abs(z).max()
        stats[key]['word_0125_peak']=float(abs(h@delta).max())
        result[key]=q,x,h,keys
    return stats,result


def one(index,designs,heldout):
    ref,pin=make_parent(index)
    plans=probes(SEEDS[0],52)
    x=inputs(ref,plans)
    obs=noisy(x,measure(ref,plans,x),SEEDS[1]+index,24)
    z=x.reshape(-1,85)
    proxy=np.column_stack((z,np.ones(len(z))))
    raw=defect(ref,index)
    cases={'healthy':ref,'retained':raw,'head_only':head(raw,obs)}
    stats={}
    for base,(q,X,A,keys)in designs.items():
        for bits in BUDGETS:
            y,idx,bad=log_front(ref,q,X,index,bits)
            assess(ref,A[idx],y,bad,proxy,obs,bits,base,cases,stats,keys)
    print('fit',index,max(v['pre']for v in stats.values()),flush=True)
    return stats,evaluate(cases,heldout)


def average(stats,scores):
    out={}
    for key in scores[0]:
        out[key]={s:float(np.mean([t[key][s]for t in scores])) if s!='plans'
                  else sum(t[key][s]for t in scores)for s in scores[0][key]}
    err={}
    for key in stats[0]:
        row=[t[key]for t in stats]
        err[key]=dict(max_word=max(t['words']for t in row),max_pre=max(t['pre']for t in row),
                      mean_rms=float(np.mean([t['rms']for t in row])),
                      hits=sum(t['hits']for t in row)if row[0]['hits']is not None else None)
    return dict(errors=err,metrics=out)


def indistinguishable(cfg,panel):
    def network(b,scale):
        w=np.zeros((48,85))
        w[0,15]=scale
        h=np.zeros(48);h[0]=b
        v=np.zeros((4,48));v[3,0]=1.
        return reload_cfg(dict(cfg,network=mapping(w,h,v,np.zeros(4))))
    m=network(.5,0.)
    n=network(-1.5,2.)
    p=network(2.**-46,0.)
    q=network(-2.**-46,0.)
    for k in (.5,1.):
        assert abs(-1.5+2*k)==.5
    a=probes(SEEDS[0],52)
    b,d=[measure(z,a)for z in (p,q)]
    assert np.array_equal(encode(b,44),encode(d,44))
    assert np.array_equal(encode(np.array([-2.**-46,2.**-46]),44),[0,0])
    return dict(absolute=evaluate({'healthy':m,'twin':n},panel),
            finite=evaluate({'healthy':p,'twin':q},panel),max_q=float(abs(b-d).max()))


def physical(index):
    # Evaluator side may read the source. Localization gets only the proposal
    # from the persisted scalar run and four repetitions of a single address.
    cfg,_=make_parent(index)
    bad,_,_,clean=variant(cfg,index,'lag')
    log=json.loads((HERE_I/'diagnostics.json').read_bytes())[NAMES[index]]
    pair,j,k,m=log['modes']['lag']['36']['proposed']
    assert k==5 and 0<abs(m)<=4
    def reference(net):
        x=joined(net)
        assert len(np.unique(abs(x[:,85])))==48 and np.all(x[:,85]!=0)
        return x[np.argsort(abs(x[:,85]))]
    original=reference(cfg['network'])
    def read(arr):return arr[5]*np.sign(arr[85])
    damaged=joined(bad['network'])
    pos=int(np.argsort(np.argsort(abs(damaged[:,85])))[j])
    query=read(original[pos])
    rec=contaminate([np.full(4,query)],METRIC+750+index,24)[0]
    labels=[]
    for col,delta in ((5,m),(6,m*2)):
        patch=Patch(tuple(pair),j,col,delta)
        new=apply(bad['network'],patch)
        value=read(reference(new)[pos])
        if fits(np.full(4,value),rec):labels.append((new,col))
    assert len(labels)==1
    new,col=labels[0]
    err=float(abs(joined(new)-joined(clean['network'])).max())
    assert err<1.e-13 and col==6
    return dict(rank=pos,col=col,max_delta=err,gap=abs(m)/32)


def main():
    if sys.argv[1:]==['seal']:
        save('real_seal.json',make_manifest());return
    assert sys.argv[1:]==['confirm']
    assert canonical(make_manifest())+b'\n'==(HERE_I/'real_seal.json').read_bytes()
    cfg=make_parent(0)[0]
    info,designs=fronts(cfg)
    held=worlds.sample(SECOND,96,'new-real-front')
    limits=indistinguishable(cfg,held)
    alias={k:physical(i)for i,k in enumerate(NAMES)}
    errors=[];scores=[]
    for index,k in enumerate(NAMES):
        a,b=one(index,designs,held)
        errors.append(a);scores.append(b)
        print(k,b['retained']['plans'],flush=True)
    save('real_design.json',dict(designs=info,limits=limits,physical=alias))
    save('real_errors.json',dict(zip(NAMES,errors,strict=True)))
    save('real_scores.json',dict(zip(NAMES,scores,strict=True)))
    save('real_summary.json',average(errors,scores))


if __name__=='__main__':main()
