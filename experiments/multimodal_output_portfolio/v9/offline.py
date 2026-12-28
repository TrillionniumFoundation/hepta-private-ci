"""Condition on all input at time zero. Only the stochastic four-head draft arrives later."""
import media as m
from media import np,sys,json,Path

WIDTH = np.array([4,960,100,600])
K = 8


def rms(z):
    return np.sqrt(np.mean(z*z,axis=1))


def observe(x,draft=None):
    im,au=x[:,4:104],x[:,104:144]
    summary=[im.mean(1),im.std(1),au.mean(1),au.std(1),
             rms(x[:,284:324]),rms(x[:,324:424])]
    if draft is not None:
        p,a,v,f=draft
        avg=a.reshape(len(p),24,40).mean(1)
        seq=f.reshape(len(p),6,100)
        summary.extend([p.max(1),np.sum(p*p,1),a.mean(1),a.std(1),
                        rms(au-avg),rms(v-im),rms(seq[:,0]-im),
                        rms(seq[:,-1]-im),rms(seq[:,0]-v),rms(seq[:,0]-seq[:,-1])])
    z=np.column_stack(summary)
    return np.c_[z,z*z]


def sample_bank(actors,x,y):
    # Every row has exactly K coupled drafts from independent actor subsamples.
    last=x[:,4:104]
    offsets=[np.zeros_like(y[0]),np.zeros_like(y[1]),last,np.tile(last,(1,6))]
    resid=np.column_stack([t-o for t,o in zip(y,offsets,strict=True)])
    folds=[(actors<48)&(actors%4==i) for i in range(4)]+[actors>=48]
    rng=np.random.default_rng(320722)
    for _ in range(K):
        q=np.empty_like(resid)
        for mask in folds:
            ok=(actors<48)&~mask
            ids=np.unique(actors[ok])
            chosen=rng.choice(ids,round(2*len(ids)/3),replace=False)
            tr=np.flatnonzero(np.isin(actors,chosen))
            assert ok[tr].all()
            q[mask]=m.ridge(x,resid,tr,np.flatnonzero(mask),.65)
        draft=[z+o for z,o in zip(np.split(q,[4,964,1064],axis=1),offsets,strict=True)]
        p=np.exp(3*(draft[0]-draft[0].max(1,keepdims=True)))
        draft[0]=p/p.sum(1,keepdims=True)
        for j in range(1,4):
            draft[j]=np.rint(255*draft[j].clip(0,1))/255
        yield draft


def solve(data,event):
    actor,states,pred,y,w=m.banks(data,event)
    x=states[-1]
    n=len(actor)
    fit=actor<48
    ids=np.unique(actor[(actor>=48)&(actor<64)])
    def dev(z):
        return np.mean([z[actor==j].mean(0) for j in ids],0)
    # Obtain all counterfactual losses offline. The controller can see no such loss at test time.
    losses,obs=[],[]
    for d in sample_bank(actor,x,y):
        values,_,_=m.costs([d,pred[-1],pred[-1]],y,w)
        losses.append(values[:,[0,1,6,11,16]])
        obs.append(observe(x,d))
    full=m.costs([pred[-1]]*3,y,w)[0][:,0]
    table=np.stack(losses,1)
    l=table[:,:,1:]
    baseline=dev(l)
    fixed=baseline.mean(0).argmin()
    best,joint=np.unravel_index(baseline.argmin(),baseline.shape)
    v=l-l[:,:,fixed,None]
    def reg(z,t,mask):
        return m.ridge(z,t,np.flatnonzero(mask),np.arange(len(z)),.12)
    before=reg(observe(x),v.mean(1),fit)
    after=reg(np.stack(obs,1).reshape(n*K,-1),v.reshape(n*K,4),np.repeat(fit,K))
    choices=dict(fixed=np.full((n,K),fixed,int),
                 before=np.broadcast_to(before.argmin(1)[:,None],(n,K)),
                 after=after.reshape(n,K,4).argmin(2),oracle=l.argmin(2))
    outcomes={k:np.take_along_axis(l,a[:,:,None],2).mean((1,2)) for k,a in choices.items()}
    # Same frequency of every update for every input, break the draw-action dependence.
    actions=choices["after"]
    independent=np.take_along_axis(l.mean(1),actions,1).mean(1)
    outcomes.update(independent=independent,no_update=table[:,:,0].mean(1),full=full,
                    dev_pair=l[:,best,joint])
    work={k:WIDTH[a].mean(1) for k,a in choices.items()}
    work.update(independent=work["after"],dev_pair=np.full(n,WIDTH[joint]),full=np.zeros(n),
                no_update=np.zeros(n))
    return actor,choices,outcomes,work,dict(fixed=int(fixed),pair=[int(best),int(joint)])


def report(actor,choices,outcomes,work,ix):
    people=np.unique(actor[ix])
    blocks=[ix[actor[ix]==j] for j in people]
    mean={k:np.array([z[b].mean() for b in blocks]) for k,z in outcomes.items()}
    ce={k:float(np.log(v.mean())/m.ETA) for k,v in mean.items()}
    rows={k:float(z[ix].mean()) for k,z in work.items()}
    boot=np.random.default_rng(75389).integers(len(people),size=(9999,len(people)))
    comparisons={}
    for key in ("before","fixed","independent","full","dev_pair"):
        a,b=mean["after"],mean[key]
        draws=np.log(a[boot].mean(1)/b[boot].mean(1))/m.ETA
        comparisons[key]=dict(delta=ce["after"]-ce[key],
            interval=np.quantile(draws,[.025,.975]).tolist(),wins=int((a<b).sum()))
    a=choices["after"][ix]
    return dict(n=len(ix),ce=ce,extra_rows=rows,after_minus=comparisons,
                actions={k:np.bincount(z[ix].ravel(),minlength=4).tolist() for k,z in choices.items()},
                reacts=int(np.sum(a.min(1)!=a.max(1))),transcript=m.sha(a.astype("u1").tobytes()))


def run(data):
    result={}
    for event in (False,True):
        a,c,o,w,s=solve(data,event)
        groups=np.split(np.flatnonzero(a>=64),[len(data[2][0])])
        result["event" if event else "plain"]=dict(selection=s,
            reference=report(a,c,o,w,groups[0]),two_phrases=report(a,c,o,w,groups[1]))
    return result


if __name__=="__main__":
    base,extra=map(Path,sys.argv[1:3])
    data,_=m.load_cache(base)
    hold,_=m.load_cache(base,extra)
    print(json.dumps(run(data+[hold[2]]),allow_nan=False))
