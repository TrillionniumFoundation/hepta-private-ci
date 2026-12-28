"""Compare precommitted equal-sized delivery plans on actual synthetic controller losses."""
from request import ROOT,restore,np,observation,hashlib,infer,TE,json
from policy import PAIRS,SCHEDULE,signature,apply,outcomes,ETA
from sensors import TR,read,encode
from acoustic import extract,cheap
from spelling import sketch
from itertools import combinations_with_replacement
from scipy.optimize import minimize

PLAN=np.array(list(combinations_with_replacement(range(8),4)))
WEIGHT=np.eye(8)[PLAN].mean(1)


def raw_scores(raw,enc,sites):
    ans=np.empty((2,4,4))
    for j in range(4):
        low=sketch(raw[0]) if j==0 else cheap(raw,j,3,sites)
        high=extract(raw)[0] if j==1 else encode(raw,j,True)
        ans[0,j]=read(enc[0][j],low[None])[0]
        ans[1,j]=read(enc[1][j],high[None])[0]
    return ans


def inputs(split,model):
    sites,enc,direct,a,b,indices=model
    assert indices is not None
    n,offset,labels={"fit":(16,121,TR),"test":(64,131,TE),"shift":(64,141,TE)}[split]
    y=np.tile(labels,(n,1))
    raw=[observation(yy,offset*1000000+i,split=="shift") for i,yy in enumerate(y)]
    pred=np.stack([raw_scores(r,enc,sites) for r in raw])
    base,_=outcomes(pred,y)
    initial,adaptive,_=apply(pred,(direct,a,b))
    h=hashlib.sha256()
    for i,r in enumerate(raw):
        for fixed,acts in ((True,initial),(False,adaptive)):
            res=infer(r,model,commit=fixed)
            assert PAIRS[acts[i]]==tuple(sorted(res["reads"]))
            assert res["inferred"]==pred[i,SCHEDULE[acts[i]],np.arange(4)].argmax(-1).tolist()
            h.update(bytes(res["reads"])+bytes(res["inferred"]))
    k=np.arange(len(y))
    loss=np.column_stack((base,base[k,initial],base[k,adaptive]))
    return loss.reshape(n,len(labels),8),h.hexdigest()


def continuous(loss):
    def score(a):
        m=np.exp(ETA*(loss@a))
        return np.log(m.mean())/ETA,(m/m.sum())@loss
    sol=minimize(score,np.ones(8)/8,method="SLSQP",jac=True,bounds=[(0.,1.)]*8,
          constraints={"type":"eq","fun":lambda x:x.sum()-1,"jac":lambda x:np.ones(8)},
          options={"ftol":1.e-14,"maxiter":500})
    a=sol.x.clip(min=0.)
    a/=a.sum()
    z,g=score(a)
    gap=float(g@a-g.min())
    assert gap<1.e-7
    return a,float(z),gap


def round4(a):
    mass=4*a
    n=np.floor(mass).astype(int)
    n[np.argsort(n-mass,kind="stable")[:4-n.sum()]]+=1
    return n/4


def rows(data):
    # Output axes are distinct semantic specifications and plans.
    avg=data@WEIGHT.T
    shared=np.exp(ETA*avg).mean(0)
    cond=np.exp(ETA*data/4).mean(0)
    private=cond[:,PLAN].prod(2)
    # Integrate over four conditionally independent perturbations for each requested scene.
    mu=data.mean(0)@WEIGHT.T
    var=data.var(0)@WEIGHT.T/4
    return {"shared":(shared,avg.mean((0,1))+ETA*avg.var((0,1))/2),
            "independent":(private,mu.mean(0)+ETA*(mu.var(0)+var.mean(0))/2)}


def lock(data):
    x,z,err=continuous(data.reshape(-1,8))
    chosen={}
    for kind,(scores,mv) in rows(data).items():
        full=scores.mean(0)
        ids=np.flatnonzero(WEIGHT.max(1)==1.)
        chosen[kind]={"exact":int(full.argmin()),"repeat":int(ids[full[ids].argmin()]),
                      "variance":int(mv.argmin()),"rounded":int(np.flatnonzero(np.all(WEIGHT==round4(x),1))[0])}
    return dict(indices=chosen,plans={k:{name:PLAN[j].tolist() for name,j in u.items()} for k,u in chosen.items()},
                weights=x.tolist(),shared_ce=z,gap=err)


def score(data,config):
    a=np.array(config["weights"])
    trials=np.random.default_rng(11357).integers(len(TE),size=(9999,len(TE)))
    out={}
    def ce(m):
        return float(np.log(m.mean())/ETA)
    for key,(m,_) in rows(data).items():
        ids=config["indices"][key]
        records={name:m[:,i] for name,i in ids.items()}
        guide=np.exp(ETA*data/4)
        for label,dist in (("uniform",np.ones(8)/8),("lottery",a)):
            if key=="shared":
                records[label]=((guide@dist)**4).mean(0)
            else:
                records[label]=(guide.mean(0)@dist)**4
        if key=="shared":
            records["continuous"]=np.exp(ETA*(data@a)).mean(0)
            assert ce(records["continuous"])<=ce(records["lottery"])+1.e-12
        ref=records["exact"][trials].mean(1)
        out[key]=dict(selected={k:ce(r) for k,r in records.items()},
             interval={k:np.quantile(np.log(ref/r[trials].mean(1))/ETA,[.025,.975]).tolist() for k,r in records.items()},
             oracle=float(np.log(m.mean(0).min())/ETA))
    a,z,gap=continuous(data.reshape(-1,8))
    out["shared"].update(oracle_continuous=z,gap=gap,oracle_weights=a.tolist())
    return out


def run():
    file=ROOT/"stratified.npz"
    model=restore(file)
    training,h=inputs("fit",model)
    config=lock(training)
    records=dict(sha256=hashlib.sha256(file.read_bytes()).hexdigest(),training=h,config=config)
    for label in ("test","shift"):
        x,digest=inputs(label,model)
        result=score(x,config)
        records[label]=dict(**result,n=int(x.shape[0]*x.shape[1]),digest=digest)
    return records


if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
