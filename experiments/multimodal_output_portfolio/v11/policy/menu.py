"""Conditional joint lists with one optional acquisition. Unit of loss is a missed scene."""
from observations import *
from scipy.optimize import minimize
from scipy.special import softmax,log_softmax

ETA=3.
FEE=.02
OBS=.03
CAP=8
K=np.arange(1,CAP+1)

def calibrate(scores,y):
    out=[]
    for j in range(4):
        z=np.column_stack([scores[:,j],np.ones(len(y))])
        t=np.eye(4)[y[:,j]]
        def loss(theta):
            a=z@theta.reshape(5,4)
            return (-(log_softmax(a,axis=1)*t).sum()+.05*(theta@theta),
                    (z.T@(softmax(a,axis=1)-t)).ravel()+.1*theta)
        fit=minimize(loss,np.zeros(20),jac=True,method="L-BFGS-B",options={"ftol":1e-12})
        if not fit.success:
            raise ArithmeticError(fit.message)
        out.append(fit.x.reshape(5,4))
    return np.array(out)

def probabilities(s,w):
    return softmax(np.einsum("njk,jkl->njl",s,w[:,:4])+w[:,4],axis=2)

def joint(a):
    return np.prod(a[:,np.arange(4),SCENES],axis=2)

def costs(top):
    missing=np.clip(1.-top.cumsum(-1),0.,1.)
    return (1.+np.expm1(ETA)*missing)*np.exp((K-1)*FEE*ETA)

def topk(a):
    # Multiplication by another probability vector preserves the order
    # within a fixed column. Keeping K partial products suffices exactly.
    x=np.ones((*a.shape[:-2],1))
    for j in range(a.shape[-2]):
        x=(x[...,None]*a[...,j,None,:]).reshape(*x.shape[:-1],-1)
        if x.shape[-1]>CAP:
            x=np.partition(x,-CAP,axis=-1)[...,-CAP:]
    return np.sort(x,axis=-1)[...,::-1]

def propose(p,mask,codebook):
    missing=[j for j in range(4) if not (mask>>j)&1]
    assert np.all(p[:,missing]==.25)
    stop=costs(topk(p))
    value=stop.min(1)
    buy=np.full(len(p),-1)
    if missing:
        # Every missing field starts at the same prior. Retain three slots and
        # append one possible new distribution from its training-only quadrature.
        tail=np.delete(p,missing[0],axis=1)
        other=topk(tail)
        for j in missing:
            x=other[:,None,:,None]*codebook[None,j,:,None,:]
            x=x.reshape(len(p),len(codebook[j]),-1)
            best=np.partition(x,-CAP,axis=-1)[...,-CAP:]
            expected=costs(np.sort(best,axis=-1)[...,::-1]).min(2).mean(1)*np.exp(ETA*OBS)
            take=expected<value
            buy[take]=j
            value[take]=expected[take]
    return buy,1+stop.argmin(1)

def quadrature(p):
    # Conditional distribution approximation. Each possible paid observation
    # has equal pre-measurement mass. Trained on raw scores, never on test labels.
    return np.stack([np.sort(q,axis=1)[np.argsort(q.max(1),kind="stable")].reshape(32,-1,4).mean(1)
                     for q in p.transpose(1,0,2)])

def ranked(p,y):
    z=joint(p)
    idx=y@[64,16,4,1]
    truth=z[np.arange(len(y)),idx]
    return 1+(z>truth[:,None]).sum(1)+((z==truth[:,None])&(np.arange(256)<idx[:,None])).sum(1)

def loss(rank,k,buy=0):
    return np.exp(ETA*((rank>k)+FEE*(k-1)+OBS*buy))

def metrics(rank,k,buy=0):
    return [float((rank<=k).mean()),float(np.mean(k)),float(np.log(loss(rank,k,buy).mean())/ETA),
            float(np.mean(buy))]

def masked(visible,mask):
    p=np.full_like(visible,.25)
    for j in range(4):
        if (mask>>j)&1:
            p[:,j]=visible[:,j]
    return p

def infer(packet,mask,model,enc,permit=False):
    # This is the live path. No missing field is passed through a reader before purchase.
    p=np.full((1,4,4),.25)
    w=np.asarray(model["calibration"])
    def read_one(j):
        p[0,j]=softmax(np.r_[sensory(packet,enc,j),1.]@w[j])
    if type(mask)!=int or not 0<=mask<16 or type(permit)!=bool:
        raise ValueError("visibility")
    for j in range(4):
        if (mask>>j)&1:
            read_one(j)
    buy=-1
    if permit:
        buy=int(propose(p,mask,np.array(model["codebook"]))[0][0])
        if buy>=0:
            assert not ((mask>>buy)&1)
            read_one(buy)
    z=joint(p)[0]
    ids=np.argsort(-z,kind="stable")
    k=int(costs(z[ids[:CAP]]).argmin())+1
    return buy,SCENES[ids[:k]].tolist(),p[0]

def load_data(folder):
    for i in range(4):
        with np.load(folder/(str(i)+".npz"),allow_pickle=False) as data:
            yield data["s"],data["y"]

def experiment(folder):
    train,cal,test,shift=load_data(folder)
    w=calibrate(*train)
    book=quadrature(probabilities(train[0],w))
    configs=dict(calibration=w.tolist(),codebook=book.tolist(),base=hashlib.sha256(WEIGHTS.read_bytes()).hexdigest())
    (HERE/"weights.json").write_text(json.dumps(configs,separators=(",",":"))+"\n")
    validation=probabilities(cal[0],w)
    pilots=[]
    for mask in range(16):
        r=ranked(masked(validation,mask),cal[1])
        k=int(loss(r[:,None],K).mean(0).argmin()+1)
        target=int(np.ceil(.90*(len(r)+1)))
        limit=int(np.sort(r)[target-1])
        pilots.append([k,limit])
    rows=dict(pilot=pilots,counts=COUNTS)
    for name,(s,y) in zip(("fresh","shift"),(test,shift)):
        truth=probabilities(s,w)
        data=[]
        for mask,(fixed,q) in enumerate(pilots):
            p=masked(truth,mask)
            buy,k=propose(p,mask,book)
            rank=ranked(p,y)
            row={str(r):metrics(rank,r) for r in (1,4,8)}
            row.update(dynamic=metrics(rank,k),fixed=metrics(rank,fixed),
                     calibrated=float((rank<=q).mean()),calls=[int((buy==j).sum()) for j in range(4)])
            for j in range(4):
                p[buy==j,j]=truth[buy==j,j]
            n=costs(topk(p)).argmin(1)+1
            row["optional"]=metrics(ranked(p,y),n,buy>=0)
            data.append(row)
        rows[name]=data
    return rows

if __name__=="__main__":
    print(json.dumps(experiment(Path(sys.argv[1])),indent=2,allow_nan=False))
