"""Reverse the quota source and compare matched conditional-moment readouts."""
from batch_eval import (np,g,sys,json,load,validate,read_checkpoint,name,save,execute,Path,os,batch,
                   A,B,ETA,SEEDS,CLOCKS,MAC,PRICE,BASE,AGE,inputs,evaluate,BALANCED,plan_groups)
from control import IND,ACT,obs,balanced,emit_all

RIDGE=(1.e-5,1.e-4,1.e-3,1.e-2,1.e-1,1.)
SCOPES=("dev","reverse","pooled","balanced")


def regress(x,y,w,penalty):
    mean_x=w@x
    mean_y=w@y
    xc=x-mean_x
    rhs=(xc.T*w)@(y-mean_y)
    beta=np.linalg.solve((xc.T*w)@xc+np.eye(x.shape[1])*penalty,rhs)
    bias=mean_y-mean_x@beta
    return beta,bias


def target(p,prep,row):
    a,x,y=g.packet(row)
    z=inputs(prep,x)
    hs=g.roll(p,"event",z)
    loss=emit_all(p,prep,z,hs,y,True)[-1]
    moments=np.exp(ETA*loss)
    effects=np.zeros((len(a),4,5))
    effects[:,A[1:]-1,B[1:]]=moments[:,IND[A[1:],0]]-moments[:,1:]
    return {clock:obs(z,hs[k][0],k) for clock,k in (("committed",1),("feedback",2))},effects,balanced(a)


def refit(p,prep,train,dev):
    if max(train[0])>=48 or min(dev[0])<48 or max(dev[0])>=64:
        raise ValueError("fit or dev actor boundary violated")
    xs,y,w=target(p,prep,train)
    us,t,wt=target(p,prep,dev)
    models={}
    trials={}
    for clock in CLOCKS:
        x,u=xs[clock],us[clock]
        best=np.inf
        attempts=[]
        for lam in RIDGE:
            params,bias=regress(x,y.reshape(len(y),20),w,lam)
            got=(u@params+bias).reshape(t.shape)
            valid=(ACT & (np.arange(5)[None,:]!=0))
            err=float(wt@((got[:,valid]-t[:,valid])**2).mean(1))
            attempts.append(err)
            if err<best:
                best=err
                selected=lam
                models[clock]=dict(p,conditional=params.reshape(56,4,5).transpose(1,0,2),
                                   intercept=bias.reshape(4,5))
        trials[clock]=dict(dev_mse=attempts,penalty=selected,digest=g.hash_model(models[clock]))
    return models,trials


def build(folder,train,dev):
    original={}
    reserves={}
    trials={}
    for owner in CLOCKS:
        counts=np.zeros(len(A),int)
        for seed in SEEDS:
            key=name(owner,"event",seed,ETA)
            p,prep,kind,_=read_checkpoint(folder/owner/("model-"+key+".npz"))
            assert kind=="event"
            positions=execute(p,prep,kind,owner,dev[1],dev[3][:,:20],dev[4][:,:5])[1]
            counts+=np.bincount(positions,minlength=len(A))
            models,stats=refit(p,prep,train,dev)
            trials[key]=stats
            original[owner,seed]=p,prep,models
        assert counts.sum()==len(dev[0])*len(SEEDS)
        reserves[owner]=counts
    quotas={"dev":reserves["feedback"],"reverse":reserves["committed"],
            "pooled":reserves["feedback"]+reserves["committed"],"balanced":BALANCED}
    for label,weights in json.loads((folder/"quotas.json").read_text()).items():
        np.testing.assert_array_equal(quotas[label],weights)
    return original,quotas,trials


def compare(x,y,draws):
    delta=np.log(x[draws].mean(1)/y[draws].mean(1))/ETA
    return dict(left=float(np.log(x.mean())/ETA),right=float(np.log(y.mean())/ETA),
                delta=float(np.log(x.mean()/y.mean())/ETA),ci=np.quantile(delta,[.025,.975]).tolist(),
                wins=int((x<y).sum()))


def check_delivery(outs,paths,mac,y,prep,stage,loss):
    err=g.errors(outs,y,prep["variance"],True)[0]
    gap=float(abs(err-stage[np.arange(len(paths))[:,None],AGE[paths],np.arange(4)]).max())
    assert gap<1.e-10
    quality=np.exp(-err)
    total=1.-.15*quality.sum(1)-.4*quality.prod(1)+PRICE*(mac-BASE)
    np.testing.assert_allclose(total,loss[np.arange(len(paths)),paths],atol=1.e-10,rtol=0.)
    return gap,np.exp(ETA*total)


def study(folder,original,row,weights,dataset,scope):
    actors,words,_,a,v=row
    _,x,y=g.packet(row)
    prefix=(np.array(words),a[:,:20],v[:,:5])
    groups,quotas,usage=plan_groups(actors,weights)
    draws=np.random.default_rng(412513).integers(len(groups),size=(9999,len(groups)))
    archive={}
    if scope in ("dev","balanced"):
        archive=json.loads((folder/("quota_"+dataset+"_"+scope+".json")).read_text())
    source={}
    crossed={}
    tests={}
    report={}
    def means(values):
        return np.array([values[ix].mean() for ix in groups])
    for owner in CLOCKS:
        base_moments=[]
        refit_moments=[]
        for seed in SEEDS:
            key=name(owner,"event",seed,ETA)
            p,prep,models=original[owner,seed]
            loss,_,_,stage=evaluate(p,prep,"event",owner,inputs(prep,x),y)
            results=[]
            moments=[]
            bound=0.
            gap=0.
            for model,clock in [(p,owner)]+[(models[c],c) for c in CLOCKS]:
                outs,paths,mac,dual,_=batch(model,prep,"event",clock,prefix,groups,quotas)
                check,values=check_delivery(outs,paths,mac,y,prep,stage,loss)
                results.append(paths)
                moments.append(means(values))
                bound=max(bound,dual)
                gap=max(gap,check)
            default,late,early=results
            assert np.array_equal(A[late],A[early]) and np.array_equal(A[default],A[early])
            ce=np.log(np.array(moments).mean(1))/ETA
            if archive:
                assert abs(ce[0]-archive["runs"][key]["ce"])<1.e-12
            report[key]=dict(ce=ce.tolist(),dual=bound,max_error=gap,
                             changes=int(np.sum(B[late]!=B[early])),mac=int(mac.sum()))
            base_moments.append(moments[0])
            refit_moments.append(moments[1:])
        source[owner]=np.mean(base_moments,axis=0)
        crossed[owner]=np.mean(refit_moments,axis=0)
        tests[owner]=compare(*crossed[owner],draws)
    crossed_avg=np.mean(list(crossed.values()),axis=0)
    tests["both"]=compare(*crossed_avg,draws)
    tests["joint"]=compare(source["feedback"],source["committed"],draws)
    assert len({r["mac"] for r in report.values()})==1
    return dict(n=len(actors),usage=usage,comparisons=tests,runs=report)


def main(cache,extra,folder):
    validate(folder)
    data=load(cache,extra)
    original,quotas,trials=build(folder,*data[:2])
    report=dict(quotas={k:v.tolist() for k,v in quotas.items()},fit=trials)
    for dataset,row in zip(("reference","additional"),data[2:],strict=True):
        report[dataset]={}
        for scope in SCOPES:
            table=study(folder,original,row,quotas[scope],dataset,scope)
            report[dataset][scope]=table
            print(dataset,scope,table["comparisons"]["joint"],table["comparisons"]["both"],flush=True)
    save(folder/"symmetry.json",report)


if __name__=="__main__":
    os.umask(0o077)
    main(*[Path(a).resolve() for a in sys.argv[1:4]])
