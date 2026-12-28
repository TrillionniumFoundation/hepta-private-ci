"""Measure the value of extra, target-informed latent codes. This is an oracle."""
from pose import (np,Path,sys,json,c,m,augment,PARAM,local_mean,scale,restrict)
from tail import F,M,LEVEL,bounds,scales
from residual import score_batch
from geometry import byte

RANKS=(0,1,2,3,4,6,8,12,16,24,32,48,64,96,128,192,256,320,379)


def factors(tr):
    """SVD of normalized out-of-actor innovations. Targets from training actors only."""
    a,x,y,_=tr
    errors=[np.empty_like(q) for q in y[1:]]
    for k in range(4):
        val=a%4==k
        fold=restrict(tr,~val)
        pred=local_mean(fold,x[val],PARAM)
        for e,u,v in zip(errors,y[1:],pred[1:],strict=True):
            e[val]=u[val]-v
    w=scale(tr)
    sigma=np.concatenate([np.full(q.shape[-1],np.sqrt(q.shape[-1]*s))
                          for q,s in zip(errors,w[1:],strict=True)])
    raw=np.concatenate(errors,axis=-1)/sigma
    raw=raw.reshape(-1,raw.shape[-1])
    raw-=raw.mean(0)
    _,s,vec=np.linalg.svd(raw,full_matrices=False)
    std=s[:-1]/np.sqrt(len(raw)-1)
    keep=std>1.e-10
    return vec[:-1][keep],std[keep],sigma


def project_targets(basis,mu,y):
    vec,s,sigma=basis
    err=np.concatenate([q-z for q,z in zip(y[1:],mu[1:],strict=True)],axis=2)
    return ((err/sigma)@vec.T)/s


def encode(z):
    return np.rint(z).clip(-3.,3.).astype(np.int8)


def deliver(basis,mu,digits):
    vec,s,sigma=basis
    rank=digits.shape[-1]
    if rank>len(s) or digits.dtype!=np.int8 or np.any((digits< -3)|(digits>3)):
        raise ValueError("invalid three-bit code")
    shift=((digits*s[:rank])@vec[:rank])*sigma
    drift=np.split(shift,[960,1060],axis=2)
    return [mu[0]]+[byte(z+d) for z,d in zip(mu[1:],drift,strict=True)]


def average_codes(z,a,same_actor,same_label):
    terms=z.copy()
    if same_actor:
        for i in np.unique(a):
            terms[a==i]=terms[a==i].mean(0)
    if same_label:
        terms=terms.mean(1,keepdims=True)
    return encode(terms)


def checked(pred,y,scale):
    vals=[]
    for item,goal in zip(zip(*pred),zip(*y),strict=True):
        lo,hi=bounds(item,goal,scale)
        vals.append((F(int(lo.sum()),16*M),F(int(hi.sum()),16*M)))
    return vals


def curve(train,mu,targets,actors,basis,digits,shared):
    sc=scales(train[2])
    wt=scale(train)
    enough=np.zeros(len(actors),bool)
    first=np.full(len(actors),-1)
    results=[]
    for rank in RANKS:
        if rank>len(basis[1]):continue
        pred=deliver(basis,mu,digits[:,:,:rank])
        intervals=checked(pred,targets,sc)
        values=score_batch(pred,targets,wt)
        assert all(float(lo)<=z<=float(hi) for z,(lo,hi) in zip(values[:,0],intervals,strict=True))
        valid=np.array([hi<=LEVEL for lo,hi in intervals])
        if shared:
            for i in np.unique(actors):
                valid[actors==i]=np.all(valid[actors==i])
        first[valid&~enough]=rank
        enough|=valid
        average=c.average(values,actors).mean(0)
        record=[rank,int(valid.sum()),int(enough.sum()),float(average[0]),
                float(np.log(average[1])/m.ETA),float(max(hi for lo,hi in intervals)),
                sum(lo<=LEVEL<hi for lo,hi in intervals)]
        results.append(record)
        if valid.all():break
    codes=first if not shared else np.array([first[np.where(actors==i)[0][0]] for i in np.unique(actors)])
    ok=codes[codes>=0]
    return dict(units=len(codes),covered=len(ok),bits_per_component=3*digits.shape[1],
            prefix_quantiles=np.quantile(ok,[0.,.5,.9,1.],method="higher").astype(int).tolist() if len(ok) else [],
            fixed_rank_success=bool(valid.all()),table=results)


def experiment(data):
    tr=data[0]
    basis=factors(tr)
    a=np.concatenate([b[0] for b in data[2:]])
    x=np.concatenate([b[1] for b in data[2:]])
    y=[np.concatenate(col) for col in zip(*(b[2] for b in data[2:]),strict=True)]
    mu=local_mean(tr,x,PARAM)
    z=project_targets(basis,mu,y)
    out=dict(rank=len(basis[1]))
    for actor in (False,True):
        for label in (True,False):
            key=("actor" if actor else "request")+("_shared" if label else "_per_label")
            digits=average_codes(z,a,actor,label)
            out[key]=curve(tr,mu,y,a,basis,digits,actor)
    return out


if __name__=="__main__":
    print(json.dumps(experiment(augment(*map(Path,sys.argv[1:]))),allow_nan=False))
