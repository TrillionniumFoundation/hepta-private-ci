"""Only replace the paid acoustic channel, keeping the sensors and supervisory loss fixed."""
from sampling import prepare,SPLITS,encoders,lock,np,hashlib,live,cheap,read,signature,choices,PAIRS,encode
from sensors import fit,TE,observation,Path,json
from policy import outcomes,apply,aggregate,ETA,scores,SCHEDULE
from time import perf_counter
from replay import ROOT
NAMES=("original","trim_linear","trim_log","trim_relative","trim_log_rbf","trim_relative_rbf")
SPLITS.update(test=(810,32),shift=(910,32))


def extract(packet):
    wave=packet[1].astype(float)/32768
    support=np.flatnonzero(wave)
    if len(support)<512:
        raise ValueError("a complete syllable is required")
    starts=np.linspace(support[0],support[-1]-511,60).round().astype(int)
    x=wave[starts[:,None]+np.arange(512)[None,:]]
    mag=np.abs(np.fft.rfft(x*np.hanning(512),axis=1))[:,:224]
    lin=mag.reshape(10,6,28,8).mean((1,3))
    log=np.log(.03+lin)
    relative=log-log.mean(1,keepdims=True)
    return [(lin/lin.mean()).ravel(),(log-log.mean()).ravel(),relative.ravel()]


def nonlinear(z,base):
    d=(z*z).sum(1)[:,None]+(base*base).sum(1)-2*z@base.T
    return np.exp(-np.maximum(d,0.)/z.shape[1])


def features(data):
    pack=[extract(r) for r in data]
    return list(np.stack(pack,axis=1))


def candidates(d,x,k,basis=None):
    if k==0:
        return d[1][1][1],None
    if k<=3:
        return x[k-1],None
    z=x[k-3]
    if basis is None:
        mu=z.mean(0)
        sd=z.std(0).clip(.0001)
        idx=np.random.default_rng(8541).choice(len(z),384,replace=False)
        basis=(mu,sd,(z[idx]-mu)/sd)
    mu,sd,base=basis
    return nonlinear((z-mu)/sd,base),basis


def select(train,train_wav,dev,dev_wav):
    x=features(train_wav)
    xd=features(dev_wav)
    rows=[]
    for k in range(len(NAMES)):
        z,basis=candidates(train,x,k)
        validation=candidates(dev,xd,k,basis)[0]
        reg=.16 if k<4 else .005
        m=fit(z,np.eye(4)[train[0][:,1]],reg)
        acc=float(np.mean(read(m,validation).argmax(1)==dev[0][:,1]))
        rows.append((acc,basis,m))
    j=int(np.argmax([r[0] for r in rows]))
    return j,rows[j][1],rows[j][2],{name:r[0] for name,r in zip(NAMES,rows,strict=True)}


def replace(data,waves,k,basis):
    if k==0:
        return data
    y,(x,z),s=data
    z=z.copy()
    z[1]=candidates(data,features(waves),k,basis)[0]
    return y,[x,z],s


def fit_both():
    train,sites,a=prepare("fit")
    dev,_,b=prepare("dev",sites)
    sampled,_,c=prepare("policy",sites)
    best,basis,model,save=select(train[-1],a,dev[-1],b)
    enc=encoders(train[-1])
    ctl=lock(enc,sampled[-1],dev[-1])
    adjusted=[enc[0],enc[1].copy()]
    adjusted[1][1]=model
    opt=lock(adjusted,replace(sampled[-1],c,best,basis),replace(dev[-1],b,best,basis))
    return (sites,best,basis,adjusted,opt),(enc,ctl),save


def execute(raw,sites,k,basis,enc,ctl):
    s=np.stack([read(enc[0][j],cheap(raw,j,3,sites)[None])[0] for j in range(4)])[None]
    def detail(j):
        if j!=1 or k==0:
            v=encode(raw,j,True)
        else:
            v=candidates(None,features([raw]),k,basis)[0][0]
        return read(enc[1][j],v[None])
    _,a,b=ctl["ndu"]["ctl"]
    i=int(read(a,signature(s)).argmin())
    v=detail(i)
    p=choices(i)[read(b[i],signature(s,i,v)).argmin()]
    j=next(q for q in PAIRS[p] if q!=i)
    s[0,i]=v[0]
    s[0,j]=detail(j)[0]
    return s[0].argmax(-1),p,(i,j)


def check(data,enc,ctl):
    y=data[0]
    t=scores(data,enc)
    costs,_=outcomes(t,y)
    actions={"oracle":costs.argmin(1)}
    for key,row in ctl.items():
        actions[key+"_fixed"]=np.full(len(y),row["fixed"])
        initial,adapt,first=apply(t,row["ctl"])
        actions[key+"_initial"]=initial
        actions[key+"_feedback"]=adapt
    return {k:costs[np.arange(len(y)),v] for k,v in actions.items()},t,actions


def replay(config):
    before=json.loads((ROOT/"cases.json").read_text())
    h=hashlib.sha256()
    rows=[]
    for i,y in enumerate(TE):
        raw=observation(y,40000000+i)
        for v in raw:
            h.update(v.encode() if isinstance(v,str) else v.tobytes())
        assert h.hexdigest()==before[i]["input_sha_chain"]
        prediction,_,seq=execute(raw,*config)
        rows.append(dict(case=i,requested=y.tolist(),inferred=prediction.tolist(),reads=list(map(int,seq)),
                         input_sha_chain=h.hexdigest()))
    return rows


def study():
    cfg,old,dev=fit_both()
    sites,k,basis,enc,ctl=cfg
    report=dict(selected=NAMES[k],validation=dev)
    for split in ("test","shift"):
        x,_,packets=prepare(split,sites)
        y=x[-1][0]
        newloss,t,act=check(replace(x[-1],packets,k,basis),enc,ctl)
        base,t0,_=check(x[-1],*old)
        h=hashlib.sha256()
        for idx,r in enumerate(packets):
            pred,a,seq=execute(r,*cfg)
            assert act["ndu_feedback"][idx]==a and len(set(seq))==2
            assert np.array_equal(t[idx,SCHEDULE[a],np.arange(4)].argmax(1),pred)
            h.update(bytes(seq)+bytes(pred.tolist()))
        c=64
        trials=np.random.default_rng(62143).integers(c,size=(9999,c))
        def moments(l):
            return np.exp(ETA*l.reshape(-1,c)).mean(0)[trials].mean(1)
        value=moments(newloss["ndu_feedback"])
        methods={}
        for name,l in {**newloss,"baseline":base["ndu_feedback"]}.items():
            ci=np.quantile(np.log(value/moments(l))/ETA,[.025,.975])
            methods[name]=dict(ce=aggregate(l),exact=float((l==0).mean()),mean=float(l.mean()),ci=ci.tolist())
        report[split]=dict(methods=methods,n=len(y),sha256=h.hexdigest(),
             audio=[float((s[:,1,1].argmax(1)==y[:,1]).mean()) for s in (t0,t)])
    report["replay"]=replay(cfg)
    return report


if __name__=="__main__":
    print(json.dumps(study(),indent=2,allow_nan=False))
