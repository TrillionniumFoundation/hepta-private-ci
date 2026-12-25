"""Equal total number of completed four-output alternatives across 16 requests."""
from menu import *
sys.path.insert(0,str(HERE.parents[1]/"v10/joint"))
from network import roll,start,SEEDS,MODES
ALPHA=np.arange(9)/8
BUDGET=64

def solve(c,budget=BUDGET):
    # Exact integer convolution. States are total chosen alternatives, including the first.
    batch,n,k=c.shape
    if not (n<=budget<=n*k) or not np.isfinite(c).all():
        raise ValueError("budget or cost")
    val=np.full((batch,budget+1),np.inf)
    val[:,0]=0.
    tb=[]
    for i in range(n):
        new=np.full((batch,budget+1,k),np.inf)
        for j in range(1,min(k,budget)+1):
            new[:,j:,j-1]=val[:,:budget+1-j]+c[:,i,j-1,None]
        tb.append(new.argmin(2))
        val=new.min(2)
    pos=np.full(batch,budget)
    out=np.zeros((batch,n),int)
    for i in reversed(range(n)):
        out[:,i]=tb[i][np.arange(batch),pos]+1
        pos-=out[:,i]
    assert np.all(pos==0)
    exact=select(c,out).sum(1)
    assert np.allclose(exact,val[:,budget],rtol=0.,atol=1e-10)
    return out

def select(c,plan):
    return np.take_along_axis(c,plan[:,:,None]-1,axis=-1)[:,:,0]

def data(s,y,w,expand):
    p=probabilities(s,w)
    if expand:
        p=np.repeat(p,16,axis=0)
        y=np.repeat(y,16,axis=0)
    mask=np.arange(len(y))%16
    visible=((mask[:,None]>>np.arange(4))&1).astype(float)
    p=np.where(visible[:,:,None],p,.25)
    top=topk(p)
    x=[visible,np.sort(p,axis=2).reshape(len(y),16),np.c_[top,top.cumsum(1)]]
    prob=1.-np.cumsum(top,axis=1)
    hit=ranked(p,y)
    return x,prob,(hit[:,None]>K).astype(float)

def features(train,test,mode,seed):
    loc=[z.mean(0) for z in train]
    sd=[z.std(0).clip(.02) for z in train]
    par=start(seed,48,[len(z) for z in loc])
    def encode(inputs):
        frames=[(z-a)/(b*np.sqrt(len(b))) for z,a,b in zip(inputs,loc,sd)]
        return np.column_stack([row[0] for row in roll(par,mode,frames)])
    return encode(train),encode(test)

def regress(x,y,z):
    loc=x.mean(0)
    mean=y.mean(0)
    g=x-loc
    return mean+(z-loc)@np.linalg.solve(g.T@g+.01*len(g)*np.eye(g.shape[1]),g.T@(y-mean))

def priced(q):
    # Restoring monotonicity prevents negative predicted marginal hit probabilities.
    error=np.minimum.accumulate(q.clip(0,1),axis=-1)
    return ((1.+np.expm1(ETA)*error)*np.exp(ETA*FEE*(K-1))).reshape(-1,16,8)

def train(train_set,test_set,mode):
    x,p,y=train_set
    u,r,_=test_set
    cross=np.zeros_like(y)
    predictions=[]
    groups=np.arange(len(p))//16%4
    for seed in SEEDS:
        # The frozen scale uses unlabelled training features. Only targets are cross-fitted.
        a,b=features(x,u,mode,seed)
        for j in range(4):
            m=groups==j
            cross[m]+=regress(a[~m],(y-p)[~m],a[m])/len(SEEDS)
        predictions.append(regress(a,y-p,b))
    # Match deployment by assigning different calibration requests to the slots of a batch.
    slot=np.arange(len(p)//16)
    rows=slot*16+(slot%16)
    gold=priced(y[rows])
    val=[float(select(gold,solve(priced((p+alpha*cross)[rows]))).mean()) for alpha in ALPHA]
    alpha=ALPHA[np.argmin(val)]
    return float(alpha),np.asarray(predictions),val

def trial(folder):
    w=np.array(json.loads((HERE/"weights.json").read_text())["calibration"])
    with np.load(folder/"1.npz") as f:
        train_set=data(f["s"],f["y"],w,True)
    sample=[]
    for i in range(2):
        with np.load(folder/("extra%d.npz"%i)) as f:
            sample.append((f["s"],f["y"]))
    test=data(np.vstack([t[0] for t in sample]),np.vstack([t[1] for t in sample]),w,False)
    n=len(test[1])//16
    ref=priced(train_set[2]).mean(0,keepdims=True)
    truth=priced(test[2])
    opt=solve(truth)
    zero=solve(priced(test[1]))
    acts={"four":np.full_like(zero,4),"condition":np.repeat(solve(ref),n,axis=0),
          "direct":zero,"perfect":opt}
    config={}
    for mode in MODES:
        alpha,r,v=train(train_set,test,mode)
        config[mode]={"alpha":alpha,"cross_moment":v}
        acts[mode]=solve(priced(test[1]+alpha*r.mean(0)))
        acts[mode+"_unshrunk"]=solve(priced(test[1]+r.mean(0)))
    assert all((a.sum(1)==64).all() for a in acts.values())
    out={"selection":config,"seeds":list(SEEDS)}
    for i,label in enumerate(("fresh","shift")):
        sl=slice(i*n//2,(i+1)*n//2)
        row={}
        ids=np.random.default_rng(262715+i).integers(0,n//2,(9999,n//2))
        pred={k:select(truth[sl],a[sl]).mean(1) for k,a in acts.items()}
        for name,a in acts.items():
            b=pred[name]
            diff={}
            for base in ("direct","condition","four"):
                gain=np.log(b[ids].mean(1)/pred[base][ids].mean(1))/ETA
                diff[base]=[float(np.log(b.mean()/pred[base].mean())/ETA),*np.quantile(gain,[.025,.975]).tolist()]
            miss=select(test[2].reshape(-1,16,8)[sl],a[sl])
            row[name]={"ce":float(np.log(b.mean())/ETA),"hit":float(1.-miss.mean()),
                       "changes":int((a[sl]!=zero[sl]).sum()),"delta":diff,
                       "k_by_mask":a[sl].mean(0).tolist()}
        out[label]=row
    return out

if __name__=="__main__":
    print(json.dumps(trial(Path(sys.argv[1])),indent=2))
