"""A new reviewer rates the delivery after a separate reviewer sees a pilot."""
import panel
from panel import np,sys,Path,KEYS
from scipy.special import softmax
from scipy.optimize import minimize_scalar
import human_law as hl
import json

ETA=1.5
FEE=.05
ALPHA=(0.,.1,.25,.5,.75,1.)
TRAIN_WORDS={"DFA","TIE","IOM"}
NEW=np.array([1,2])


def requests(root,preloaded=None):
    if preloaded is None:
        ids,_,parts,audit=panel.responses(root,dedup=True)
    else:
        ids,parts,audit=preloaded
    out=[]
    coverage=[]
    for split in (0,1,2):
        person=[]
        script=[]
        tables=[]
        potential=0
        new=0
        for name,i in ids.items():
            actor,w,k,l=name.split("_")
            actor=int(actor)-1001
            category=KEYS.index(k[0])
            if l!="XX" or w=="IEO" or (w in TRAIN_WORDS)!=(split<2):
                continue
            if split!=int(actor>=48)+int(actor>=64):
                continue
            potential+=1
            new+=int(category in NEW)
            z=parts[int(split==2),i]
            if z.sum(1).min()<2:
                continue
            person.append(actor)
            script.append(category)
            tables.append(z)
        a,k,z=map(np.array,(person,script,tables))
        row=pair_law(z)
        out.append((a,k,row))
        keep=np.isin(k,NEW)
        coverage.append(dict(requests=len(a),potential=potential,new_potential=new,
              new_requests=int(keep.sum()),actors=len(np.unique(a)),new_actors=len(np.unique(a[keep])),
              votes=z.sum((0,2)).tolist(),new_votes=z[keep].sum((0,2)).tolist()))
    return out,coverage,audit


def pair_law(count):
    """P(d,y | clip,f,g), excluding the first response when f=g."""
    if count.ndim!=3 or count.shape[1:]!=(3,6) or count.min()<0 or count.sum(2).min()<2:
        raise ValueError("expected at least two responses for each channel")
    prob=count/count.sum(2,keepdims=True)
    law=prob[:,:,:,None,None]*prob[:,None,None,:,:]
    for f in range(3):
        rest=(count[:,f,None,:]-np.eye(6)[None,:,:])/(count[:,f].sum(1)[:,None,None]-1.)
        law[:,f,:,f,:]=prob[:,f,:,None]*rest
    assert law.min()>=0
    assert np.max(abs(law.sum(-1)-prob[:,:,:,None]))<1.e-12
    return law


def aggregate(data):
    a,k,z=data
    ids,ix,n=np.unique(a,return_inverse=True,return_counts=True)
    agg=np.zeros((6,3,6,3,6))
    np.add.at(agg,k,z/n[ix,None,None,None,None]/len(ids))
    return agg


def independent(joint):
    single=joint.sum(-1)[:,:,:,0]
    return single[:,:,:,None,None]*single[:,None,None,:,:]


def posterior(joint):
    return joint/joint.sum(-1,keepdims=True)


def estimate(train,dev):
    total=aggregate(train)
    mass=total[:,0,:,0,:].sum((1,2))
    if mass.min()<=0:
        raise ValueError("script unsupported")
    raw=.99*total/mass[:,None,None,None,None]+.01/36.
    prior=independent(raw)
    selection=aggregate(dev)
    records=[]
    for t in ALPHA:
        j=(1.-t)*raw+t*prior
        score=-float(np.sum(selection*np.log(posterior(j))))/9
        records.append((score,t,j))
    score,t,j=min(records,key=lambda q:q[0])
    return j,prior,dict(dev_nll=score,shrink_to_independent=t,all_nll=[p[0] for p in records])


def temperature(post,joint,eta,grid_size=16385,weight=1.,base=0.):
    """Continuous inverse temperature on [0,4]. Bound suboptimality of a dense search."""
    if abs(joint.sum()-1.)>1.e-9:
        raise ValueError("weighted distribution needed")
    logp=np.log(post)
    def criterion(x):
        weights=softmax(np.asarray(x)[...,None,None,None]*logp,axis=-1)
        loss=weight*hl.brier(weights)+base
        c=np.expm1(eta*loss)/eta if eta else loss
        return np.sum(c*joint,axis=(-3,-2,-1))
    grid=np.linspace(0.,4.,grid_size)
    all_values=np.concatenate([criterion(g) for g in np.array_split(grid,32)])
    i=int(np.argmin(all_values))
    result=minimize_scalar(criterion,bounds=(grid[max(i-1,0)],grid[min(i+1,len(grid)-1)]),
                           method="bounded",options={"xatol":1.e-11})
    best,x=min((all_values[i],grid[i]),(result.fun,result.x))
    # Common second derivative bound for every label and every weighted average.
    spread=np.ptp(logp,axis=-1).max()
    error=np.exp(eta*(weight+np.max(base)))*(3.*weight+eta*weight**2)*spread**2*(grid[1]-grid[0])**2/8.
    return dict(beta=float(x),ce=float(hl.ce(best,eta)),bound=float(error))


def fixed_av(fitted,prior,dev,test):
    p=posterior(fitted)[:,2,:,2,:]
    neutral0=posterior(prior)[:,2,:,2,:]
    target=aggregate(dev)[:,2,:,2,:]
    temp=temperature(p,target,ETA)
    a,k,row=test
    truth=row[:,2,:,2,:]
    hindsight=temperature(p,aggregate(test)[:,2,:,2,:],ETA)
    forecasts=dict(neutral=p,ndu=hl.simplex_report(p,ETA),high=hl.simplex_report(p,4.),
                   temp=softmax(temp["beta"]*np.log(p),axis=-1),
                   hindsight_temp=softmax(hindsight["beta"]*np.log(p),axis=-1),
                   hidden=hl.simplex_report(neutral0,ETA))
    out=dict(dev_temperature=temp,holdout_best_temperature=hindsight)
    for eta in (0.,ETA,4.):
        table={}
        for name,q in forecasts.items():
            loss=hl.brier(q)
            cost=np.expm1(eta*loss)/eta if eta else loss
            table[name]=(truth*cost[k]).sum((1,2))
        out[str(eta)]=hl.paired(table,a,eta,[("ndu",j) for j in
                                      ("neutral","hidden","temp","hindsight_temp")],seed=553310)
    return out


def policy(joint,eta,weight=.5,fee=FEE):
    p=posterior(joint)
    target=np.repeat(np.arange(6),18)
    _,loss,cost=hl.joint_report(p.reshape(-1,3,6),target,eta,weight)
    loss=loss.reshape(p.shape)+np.array([0.,0.,fee])[None,None,None,:,None]
    cost=hl.criterion(p,loss,eta)
    dst=cost.argmin(-1)
    immediate=cost.min(-1)
    first=joint.sum(-1)[:,:,:,0]
    src=(immediate*first).sum(-1).argmin(1)
    return src,dst,loss


def payoff(plan,test,eta,keep=None):
    src,dst,loss=plan
    if keep is not None:
        src,dst=keep[:2]
    cost=np.expm1(eta*loss)/eta if eta else loss
    a,k,row=test
    f=src[k]
    i=np.arange(len(k))
    channel=dst[k,f]
    d=np.arange(6)[None,:]
    cost=cost[k[:,None],f[:,None],d,channel]
    law=row[i[:,None],f[:,None],d,channel]
    assert abs(law.sum((1,2))-1.).max()<1.e-10
    final=np.sum(law.sum(2)*(channel==2),axis=1)
    return (cost*law).sum((1,2)),float(final.mean())


def report_tree(plan):
    src,dst,_=plan
    return dict(pilot=src.tolist(),final=dst[np.arange(6),src].tolist())


def conditional_temperature(joint,template,dev,grid_size=16385):
    """Fit one temperature to the observed policy on dev. The policy itself stays fixed."""
    src,dst,_=template
    label=np.arange(6)
    f=src[label]
    channels=dst[label,f]
    response=np.arange(6)[None,:]
    law=aggregate(dev)[label[:,None],f[:,None],response,channels]
    p=posterior(joint)[label[:,None],f[:,None],response,channels]
    off=.5*(np.arange(6)[None,None,:]!=label[:,None,None])+FEE*(channels==2)[:,:,None]
    temp=temperature(p,law,ETA,grid_size=grid_size,weight=.5,base=off)
    q=softmax(np.log(posterior(joint))*temp["beta"],axis=-1)
    error=(np.arange(6)[None,None,None,None,:]!=label[:,None,None,None,None])
    loss=.5*error+.5*hl.brier(q)+np.array([0.,0.,FEE])[None,None,None,:,None]
    return (src,dst,loss),temp


def dynamic(joint,prior,test,dev,grid_size=16385):
    a,k,row=test
    neutral=policy(joint,0.)
    ndu=policy(joint,ETA)
    no=policy(prior,ETA)
    # The hidden-pilot model can implement a fixed final action for every source label.
    no_dst=no[1][:,:,0:1]
    no=(np.zeros(6,int),np.broadcast_to(no_dst,no[1].shape),no[2])
    temp,fit=conditional_temperature(joint,neutral,dev,grid_size)
    temp_tree,fit2=conditional_temperature(joint,ndu,dev,grid_size)
    plans=dict(neutral=(neutral,None),ndu=(ndu,None),report_only=(ndu,neutral),hidden=(no,None),
               temp=(temp,None),temp_tree=(temp_tree,None))
    out=dict(dev_temp_neutral=fit,dev_temp_tree=fit2)
    for eta in (0.,ETA):
        vals={tag:payoff(plan,test,eta,keep) for tag,(plan,keep) in plans.items()}
        out[str(eta)]=hl.paired({k:v[0] for k,v in vals.items()},a,eta,
                [("ndu","neutral"),("ndu","report_only"),("report_only","neutral"),("ndu","hidden"),
                 ("report_only","temp"),("ndu","temp"),("ndu","temp_tree")],
                seed=225606)
        if eta:
            out["av_share"]={k:v[1] for k,v in vals.items()}
    return out


def collect(root):
    (train,dev,test),coverage,audit=requests(root)
    j,p,selection=estimate(train,dev)
    out=dict(coverage=coverage,audit=audit,selection=selection,trees=dict(
             neutral=report_tree(policy(j,0.)),ndu=report_tree(policy(j,ETA))))
    for name,mask in (("novel",np.isin(test[1],NEW)),("all",np.ones(len(test[1]),bool))):
        data=tuple(z[mask] for z in test)
        out[name]=dict(report=fixed_av(j,p,dev,data),dynamic=dynamic(j,p,data,dev))
    return out


if __name__=="__main__":
    print(json.dumps(collect(Path(sys.argv[1])),allow_nan=False))
