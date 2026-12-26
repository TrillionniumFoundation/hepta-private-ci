"""Fit external panel laws, then compare reports and modality allocation at a common loss."""
import panel
from panel import np,sys,Path,m
import json
from scipy.optimize import minimize
from scipy.special import log_softmax,softmax
import human_law as hl

ETA=1.5
TEMPS=(.5,.75,1.,1.25,1.5,1.75,2.,2.5,3.,4.)
REG=(.1,1.,10.)


def actor_weights(a):
    ids,inv,n=np.unique(a,return_inverse=True,return_counts=True)
    return 1./(len(ids)*n[inv])


def design(sp,v,k,kind):
    if k not in (1,3,5):
        raise ValueError("unrecognized observation")
    sound=sp[:,:4*k]
    frame=v[:,:k]
    if kind=="raw":
        # Omit the script code: test prompts are disjoint and share the unknown slot.
        return m.encode(([""]*len(v),np.pad(sound,((0,0),(0,20-4*k),(0,0))),
                         np.pad(frame,((0,0),(0,5-k),(0,0),(0,0)))),False)[k//2][:,4:]
    if kind!="compact":
        raise ValueError("unknown family")
    band=sound.reshape(len(sp),4*k,8,5).mean(3)
    energy=sound.mean(2)
    compact=frame.reshape(len(v),k,5,2,5,2).mean((3,5)).reshape(len(v),k,25)
    return np.column_stack([band.mean(1),band.std(1),band[:,-1]-band[:,0],
                            energy.mean(1),energy.std(1),np.mean(abs(np.diff(energy,axis=1)),axis=1),
                            compact.mean(1),compact[:,-1]-compact[:,0],compact.std(1)])


def prior(train,know):
    labels=train["y"]
    group=np.unique(labels) if know else [None]
    out=np.zeros((6,3,6))
    for j in group:
        ok=labels==j if know else np.ones(len(labels),bool)
        weights=actor_weights(train["a"][ok])
        p=np.einsum("n,njk->jk",weights,train["p"][ok])
        out[j if know else slice(None)]=.99*p+.01/6
    return out


def residual_law(z,offset,p,w,reg):
    n,d=z.shape
    def obj(v):
        v=v.reshape(d,3,6)
        logits=offset+(z@v.reshape(d,18)).reshape(n,3,6)
        lp=log_softmax(logits,axis=2)
        score=-np.einsum("n,njk,njk->",w,p,lp)+.5*reg*(v*v).sum()
        weighted=w[:,None,None]*(np.exp(lp)-p)
        grad=z.T@weighted.reshape(n,18)+reg*v.reshape(d,18)
        return score,grad.ravel()
    opt=minimize(obj,np.zeros(d*18),jac=True,method="L-BFGS-B",options=dict(
        maxiter=200,ftol=1.e-12,gtol=1.e-8,maxcor=8))
    if np.linalg.norm(opt.jac,np.inf)>2.e-5:
        raise ArithmeticError("inaccurate multinomial solve")
    return opt.x.reshape(d,18)


def fit_law(train,dev,k,know,endpoint):
    a=train["a"]
    w=actor_weights(a)
    wd=actor_weights(dev["a"])
    base=prior(train,know)
    def offset(data):
        if know:
            return np.log(base[data["y"]])
        return np.broadcast_to(np.log(base[0]),(len(data["a"]),3,6))
    best=None
    def choose(fn,kind,reg):
        nonlocal best
        p=fn(dev)
        idx=slice(2,3) if endpoint=="report" else slice(None)
        score=-np.einsum("n,njk,njk->",wd,dev["p"][:,idx],np.log(p[:,idx]))/p[:,idx].shape[1]
        if best is None or score<best[0]:
            best=(score,fn,kind,reg)
    choose(lambda d:np.exp(offset(d)),"prior",0.)
    if k:
        for kind in ("compact","raw"):
            x=design(train["sp"],train["v"],k,kind)
            center=x.mean(0)
            scale=np.maximum(.035,x.std(0))
            z=(x-center)/scale
            for reg in REG:
                b=residual_law(z,offset(train),train["p"],w,reg)
                def predict(data,b=b,kind=kind,center=center,scale=scale):
                    x=design(data["sp"],data["v"],k,kind)
                    return softmax(offset(data)+(((x-center)/scale)@b).reshape(len(x),3,6),axis=-1)
                choose(predict,kind,reg)
    return best[1],dict(log_loss=float(best[0]),kind=best[2],reg=best[3])


def temperature(p,t):
    return softmax(np.log(p)/t,axis=1)


def forecasts(groups):
    train,dev,*tests=groups
    fn,meta=fit_law(train,dev,5,False,"report")
    dev_pred=fn(dev)[:,2]
    wd=actor_weights(dev["a"])
    def loss(temp,eta):
        return wd@hl.criterion(dev["p"][:,2],hl.brier(temperature(dev_pred,temp)),eta)
    temps=[min(TEMPS,key=lambda t:loss(t,eta)) for eta in (0.,ETA,4.)]
    out=dict(model=meta,temperatures=temps)
    for key,data in zip(("original","extra"),tests):
        p=fn(data)[:,2]
        actual=data["p"][:,2]
        err={}
        # Same neutral development-calibrated posterior in the main comparison.
        raw=temperature(p,temps[0])
        reports=dict(neutral=raw,ndu=hl.simplex_report(raw,ETA),high=hl.simplex_report(raw,4.),
                     temp15=temperature(p,temps[1]),temp4=temperature(p,temps[2]),
                     prior=np.broadcast_to(prior(train,False)[0,2],raw.shape))
        for eta in (0.,ETA,4.):
            costs={name:hl.criterion(actual,hl.brier(q),eta) for name,q in reports.items()}
            err[str(eta)]=hl.paired(costs,data["a"],eta,
                            [("ndu","neutral"),("ndu","temp15"),("high","temp4"),("neutral","prior")])
        err["max_stationarity"]=float(abs(reports["ndu"]-softmax(np.log(raw)-ETA*reports["ndu"],axis=-1)).max())
        err["same_mode"]=int(np.sum(reports["ndu"].argmax(1)==raw.argmax(1)))
        out[key]=err
    return out


def routing(groups):
    train,dev,*tests=groups
    models={}
    info={}
    for name,k in (("script",0),("early",1),("late",5)):
        models[name],info[name]=fit_law(train,dev,k,True,"route")
    # A global preference over modalities, independent of intended label or request.
    prob=dev["p"][np.arange(len(dev["a"])),:,dev["y"]]
    fixed=actor_weights(dev["a"])@prob
    out=dict(model=info,fixed_accuracy=fixed.tolist())
    for key,data in zip(("original","extra"),tests):
        probs={k:fn(data) for k,fn in models.items()}
        actual=data["p"]
        target=data["y"]
        ids=np.arange(len(target))
        observed=actual[ids,:,target]
        choices={}
        for name,p in probs.items():
            _,_,risk=hl.joint_report(p,target,0.,0.)
            a,budget=hl.batches(risk)
            _,_,alt=hl.joint_report(p,target,ETA,0.)
            other,_=hl.batches(alt)
            assert np.array_equal(a,other)
            choices[name]=a
        choices["fixed"],_=hl.batches(-np.broadcast_to(fixed,observed.shape))
        choices["oracle"],_=hl.batches(-observed)
        choices["av"]=np.full(len(target),2)
        for name in ("fixed","script","early","late","oracle"):
            assert int(np.sum(choices[name]==2))<=budget
        vals={k:1.-observed[ids,v] for k,v in choices.items()}
        err=hl.paired(vals,data["a"],0.,[("late","script"),("late","early"),("late","fixed"),("late","av")])
        err.update(cap=budget,hist={k:np.bincount(v,minlength=3).tolist() for k,v in choices.items()})
        out[key]=err
    return out


def collect(root,cache,extra):
    audit,full,disjoint=panel.read_sets(cache,extra,root)
    out=dict(audit=audit)
    for name,g in (("all",full),("disjoint",disjoint)):
        out[name]=dict(coverage=[d["coverage"] for d in g],forecast=forecasts(g),route=routing(g))
    return out


if __name__=="__main__":
    print(json.dumps(collect(*map(Path,sys.argv[1:4])),allow_nan=False))
