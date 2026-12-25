"""Fitted conditional law with actor-held-out joint perturbations. Preserve V9 metrics."""
from bounds import c,m,np,F,Path,json,sys,LEVEL,dataset

K=16
SEED=180715
LIMIT=float(LEVEL)
NAMES=("dev","reference","two_phrases")


def batches(x,n=12):
    return [slice(j,j+n) for j in range(0,len(x),n)]


def scale(train):
    return [1.]+[max(1.e-4,g.reshape(-1,g.shape[-1]).var(0).mean()) for g in train[2][1:]]


def all_offsets(x,style,speech):
    # V9 order after the two count features: last frame, last audio pool,
    # prefix means [audio,frame], and changes [audio,frame].
    assert x.shape[1]==422
    image={"last":x[:,2:102],"mean":x[:,182:282],
           "none":np.zeros_like(x[:,2:102])}[style]
    a=speech*np.tile(x[:,142:182],(1,24))
    return a,image,np.tile(image,(1,6))


def center(train,x,spec):
    reg,style,speech,counts=spec
    fit=train[1]
    raw=np.vstack([fit,x])
    n=len(fit)
    base=all_offsets(raw,style,speech)
    offsets=np.column_stack(base)
    y=np.concatenate(train[2][1:],axis=2)
    target=(y-offsets[:n,None,:]).reshape(n,-1)
    if reg is None:
        est=np.broadcast_to(target.mean(0),(len(x),target.shape[1]))
    else:
        ids=np.arange(n)
        est=m.ridge(raw if counts else raw[:,2:],target,ids,np.arange(n,len(raw)),reg)
    out=offsets[n:,None,:]+est.reshape(len(x),4,-1)
    return [np.broadcast_to(np.eye(4),(len(x),4,4)),*np.split(out,[960,1060],axis=2)]


def rounding(pred):
    return [pred[0]]+[np.rint(255*g.clip(0,1))/255 for g in pred[1:]]


def restrict(train,mask):
    a,x,y,_=train
    return a[mask],x[mask],[q[mask] for q in y],0


def residuals(train,spec):
    a,x,y,_=train
    errors=[np.empty_like(t) for t in y]
    for j in range(4):
        val=a%4==j
        assert not set(a[val])&set(a[~val])
        pred=center(restrict(train,~val),x[val],spec)
        for err,goal,guess in zip(errors,y,pred,strict=True):
            err[val]=goal[val]-guess
    return errors


def fit_bank(train,spec,k=K,seed=SEED):
    """A common residual realization across heads. A different mode is a different column."""
    a=train[0]
    rng=np.random.default_rng(seed)
    assert k<=len(np.unique(a))
    ids=[rng.choice(np.flatnonzero(a==s)) for s in rng.choice(np.unique(a),size=k,replace=False)]
    return [x[ids]-x[ids].mean(0) for x in residuals(train,spec)]


def sample(means,bank,amps):
    """Uniform law over common label and innovation index, represented as a finite array."""
    return rounding([(p[:,:,None,:]+u*z.transpose(1,0,2)[None]).reshape(len(p),-1,p.shape[-1])
                   for p,z,u in zip(means,bank,[0.,*amps],strict=True)])


def score_batch(out,target,w,components=False):
    """Integrate all terms including repeats, without collecting per-clip records."""
    n,q=out[0].shape[:2]
    assert q%4==0
    codes=np.repeat(np.arange(4),q//4)
    pair=np.zeros((n,q+4,q+4))
    features=[]
    for j,(p,t,z) in enumerate(zip(out,target,w,strict=True)):
        v=np.concatenate([p,t],axis=1)
        dist=c.distance(v,z,j)
        features.append(np.exp(-dist[:,np.arange(q),q+codes]))
        pair+=dist*.25
    full=np.exp(-pair)
    gen=full[:,:q,:q].mean((1,2))
    mix=full[:,:q,q:].mean((1,2))
    goal=full[:,q:,q:].mean((1,2))
    gain=np.stack(features,2)
    ce=np.exp(m.ETA*(1.-.15*gain.sum(2)-.4*gain.prod(2))).mean(1)
    values=np.column_stack([gen-2*mix+goal,ce,gen,mix,goal])
    return values if components else values[:,:2]


def raw_scores(context,bank,amps,target,w):
    scores=[]
    for s in batches(context[0]):
        obs=[x[s] for x in context]
        out=sample(obs,bank,amps)
        scores.append(score_batch(out,[y[s] for y in target],w,True))
    return np.vstack(scores)


def weights(a):
    _,ids,counts=np.unique(a,return_inverse=True,return_counts=True)
    return 1./(len(counts)*counts[ids])


def summary(rows):
    vals=rows.mean(0)
    return [float(vals[0]),float(np.log(vals[1])/m.ETA)]


def specs():
    yield (2.,'last',0.,True) # archive parity
    for reg in (.125,2.,8.,32.,None):
        for style in ('last','mean'):
            for speech in (0.,.35,.70):
                yield (reg,style,speech,False)
    yield (None,'none',0.,False)


def select_center(train,dev):
    table=[]
    a,x,y,_=dev
    for sp in specs():
        out=rounding(center(train,x,sp))
        rows=c.average(score_batch(out,y,scale(train)),a)
        table.append([list(sp),*summary(rows)])
    ix=min(range(len(table)),key=lambda k:table[k][2])
    return tuple(table[ix][0]),table,ix


def amps_grid():
    for a in (0.,.125,.25,.375,.5,.625,.75,1.):
        for b in (0.,.125,.25,.375,.5,.625,.75,1.):
            yield a,b,b


def quantile(scores,draw):
    return float(np.quantile(scores[draw,0].mean(1),.95))


def select_bank(train,dev,spec,bank):
    a,x,y,_=dev
    mu=center(train,x,spec)
    draw=np.random.default_rng(919731).integers(len(np.unique(a)),size=(9999,len(np.unique(a))))
    table=[]
    for amps in amps_grid():
        rows=c.average(raw_scores(mu,bank,amps,y,scale(train)),a)
        table.append([list(amps),*summary(rows),quantile(rows,draw)])
    rules=dict(upper=[i for i,v in enumerate(table) if v[3]<=LIMIT],
               average=[i for i,v in enumerate(table) if v[1]<=LIMIT],
               min_dist=list(range(len(table))),common=[i for i,v in enumerate(table) if
                         v[3]<=LIMIT and v[0][0]==v[0][1]])
    def choose(k,idx):
        if not idx:return None
        return min(idx,key=lambda i: ((table[i][1],table[i][2]) if k=="min_dist" else
                                      (table[i][2],table[i][1])))
    winners={k:choose(k,idx) for k,idx in rules.items()}
    primary=next(winners[k] for k in ('upper','average','min_dist') if winners[k] is not None)
    winners["primary"]=primary
    return table,winners


def development(bags):
    tr,dev=bags[:2]
    spec,centers,best=select_center(tr,dev)
    bank=fit_bank(tr,spec)
    amps,winners=select_bank(tr,dev,spec,bank)
    return dict(centers=centers,selected=best,amplitudes=amps,winners=winners)


def assess(train,test,spec,bank,amp):
    a,x,y,_=test
    mu=center(train,x,spec)
    values=raw_scores(mu,bank,amp,y,scale(train))
    return values,c.average(values,a)


def stats(values,rows,d=9999):
    b=len(rows)
    boot=np.random.default_rng(774411).integers(b,size=(d,b))
    means=rows[boot].mean(1)
    return dict(mean=summary(rows),h_terms=rows.mean(0)[2:].tolist(),
        h_interval=np.quantile(means[:,0],[.025,.975]).tolist(),h95=float(np.quantile(means[:,0],.95)),
        ce_interval=(np.quantile(np.log(means[:,1]),[.025,.975])/m.ETA).tolist(),
        requests=len(values),out_of_range=int((values[:,0]>LIMIT).sum()),
        actors_above=int((rows[:,0]>LIMIT).sum()),actors=b)


def diff(rows,base):
    n=len(rows)
    draw=np.random.default_rng(774411).integers(n,size=(9999,n))
    h=rows[:,0]-base[:,0]
    risk=np.log(rows[draw,1].mean(1)/base[draw,1].mean(1))/m.ETA
    return dict(gap=(np.array(summary(rows))-summary(base)).tolist(),
                h_interval=np.quantile(h[draw].mean(1),[.025,.975]).tolist(),
                ce_interval=np.quantile(risk,[.025,.975]).tolist(),
                wins=(rows[:,:2]<base[:,:2]).sum(0).tolist())


def baseline(train,bag):
    a,x,y,_=bag
    p,w=c.generate(train,[x])
    h,r=c.evaluate(p,y,w)
    base=json.loads((Path(__file__).resolve().parents[2]/'v9/coupling_results.json').read_text())
    v=np.zeros(256)
    for digits,u in base['optimizer']['support'].items():
        v[int(digits,4)]=u
    assert abs(c.EQ@v-c.RHS).max()<1.e-9
    learned=c.score(a,h,r,v)
    shared=c.score(a,h,r,c.SHARED)
    direct=c.average(score_batch(p,y,w),a)
    assert np.max(abs(direct-shared))<1.e-11
    return learned,shared


def score(bags,lock):
    tr=bags[0]
    spec=tuple(lock['centers'][lock['selected']][0])
    bank=fit_bank(tr,spec)
    table=lock['amplitudes']
    result={"spec":spec,"bank_sha":[m.sha(t.astype("<f8").tobytes()) for t in bank[1:]]}
    for key,bag in zip(NAMES,bags[1:],strict=True):
        learned,shared=baseline(tr,bag)
        d=dict(v9=summary(learned),shared=summary(shared))
        zero,z=assess(tr,bag,spec,bank,(0.,0.,0.))
        d["center"]=stats(zero,z)
        for k,i in lock['winners'].items():
            if i is None:continue
            amp=table[i][0]
            v,u=assess(tr,bag,spec,bank,amp)
            d[k]=dict(amps=amp,**stats(v,u))
            if k=='primary':
                d[k].update(vs_learned=diff(u,learned),vs_shared=diff(u,shared),vs_center=diff(u,z))
        result[key]=d
    return result


if __name__=="__main__":
    bags=dataset(*map(Path,sys.argv[1:3]))
    if len(sys.argv)==3:
        out=development(bags)
    else:
        lock=json.loads(Path(sys.argv[3]).read_text())
        out=score(bags,lock)
    print(json.dumps(out,allow_nan=False))

