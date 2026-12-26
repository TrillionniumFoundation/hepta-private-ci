"""Solve and assess mixtures of frozen, trained conditional response kernels."""
from direct_fit import (c,m,np,Path,sys,json,augment,PARAM,scale,local_mean,residual_bank,
                  weights,expit,compact,minimize,LIMIT,stressed,
                  baseline,stats,diff,summary,NUM,IDS,CONTRASTS,TEMP,learn,basis,emission)
from capped import ACTIONS,K,N,MODE
from scipy.optimize import linprog

NAMES=["center","third",*CONTRASTS]


def stack(tr,x,frames,audio,policy,params):
    base,features=basis(tr,x,frames,audio)
    center=[np.broadcast_to(np.eye(4),(len(x),4,4))]+[v[:,::NUM//4] for v in base]
    u=compact(policy)
    idx=np.where(u>1.e-13)[0]
    ids=MODE[idx]
    v=u[idx].copy()
    for label in range(4):
        v[ids==label]*=.25/v[ids==label].sum()
    donors=residual_bank(tr,PARAM)
    previous=[center[0][:,ids]]
    for j in (1,2,3):
        ht=center[j][:,ids]
        for k,a in enumerate(idx%N):
            if a:
                amp,donor=divmod(a-1,K)
                ht[:,k]+=ACTIONS[amp][j-1]*donors[j][donor,ids[k]]
        previous.append(np.rint(ht.clip(0,1)*255)/255)
    frozen=[center[0]]+[np.rint(t.clip(0.,1.)*255)/255 for t in center[1:]]
    values=[frozen,previous]+[emission(base,features,params[name]) for name in CONTRASTS]
    proj=np.zeros((len(NAMES),sum(v[0].shape[1] for v in values)))
    offset=0
    for i,row in enumerate(values):
        width=row[0].shape[1]
        proj[i,offset:offset+width]=v if i==1 else 1./width
        offset+=width
    out=[np.concatenate(entries,axis=1) for entries in zip(*values,strict=True)]
    np.testing.assert_allclose(proj@out[0][0],.25,atol=1.e-13)
    return out,proj


def build(train,bag,policy,params):
    a,x,y,(f,s)=bag
    raw,proj=stack(train,x,f,s,policy,params)
    n,t=raw[0].shape[:2]
    weights_=scale(train)
    ids=raw[0][0].argmax(1)
    cost=[]
    gram=[]
    for i in range(0,n,12):
        part=slice(i,i+12)
        pair=0.
        gains=[]
        for j,(v,r) in enumerate(zip(raw,y,strict=True)):
            array=np.concatenate([v[part],r[part]],axis=1)
            dist=c.distance(array,weights_[j],j)
            pair+=dist
            gains.append(np.exp(-dist[:,np.arange(t),t+ids]))
        g=np.exp(-.25*pair)
        cross=g[:,:t,t:].mean(2)
        h=g[:,:t,:t]-cross[:,:,None]-cross[:,None,:]+g[:,t:,t:].mean((1,2))[:,None,None]
        gram.append(proj@h@proj.T)
        cost.append(np.exp(m.ETA*(1.-.15*sum(gains)-.4*np.prod(gains,axis=0)))@proj.T)
    return a,np.vstack(gram),np.vstack(cost)


def optimize(data,cap,penalty):
    a,gram,risk=data
    p=weights(a)
    grouped=c.average(gram,a)
    rho=1.645/np.sqrt(len(grouped)-1)
    assert np.linalg.eigvalsh(gram).min()>-1.e-10
    r=p@risk
    dim=len(r)
    def objective(u):
        h,d,_=stressed(grouped,u,rho)
        z=gram@u
        margin=(z@u-LIMIT)/TEMP
        return (h+penalty*TEMP*(p@np.logaddexp(0.,margin)),
                d+2*penalty*(p*expit(margin))@z)
    start=np.eye(dim)[0]
    assert start@r<cap
    ans=minimize(objective,start,jac=True,method="SLSQP",bounds=[(0.,1.)]*dim,
                 constraints=[dict(type="eq",fun=lambda u:1.-u.sum(),jac=lambda u:-np.ones(dim)),
                              dict(type="ineq",fun=lambda u:cap-1.e-9-r@u,jac=lambda u:-r)],
                 options=dict(ftol=1.e-13,maxiter=400))
    u=np.maximum(0.,ans.x)
    u/=u.sum()
    assert r@u<=cap
    h,d=objective(u)
    dual=linprog([-1.,cap],A_ub=np.c_[np.ones(dim),-r],b_ub=d,bounds=[(None,None),(0.,None)])
    assert dual.success
    price=max(0.,float(dual.x[-1]))
    lower=h-d@u-price*cap+(d+price*r).min()
    assert -1.e-10<=h-lower<1.e-5
    return dict(success=bool(ans.success),weights=u.tolist(),penalty=penalty,value=float(h),
             stress=float(stressed(grouped,u,rho)[0]),lower=float(lower),gap=float(h-lower),
             price=price,moment=float(r@u))


def measure(data,u):
    a,h,mom=data
    z=np.column_stack([h@u@u,mom@u])
    grouped=c.average(z,a)
    details=stats(z,grouped)
    return dict(mean=details["mean"],above=details["out_of_range"],actors=details["actors_above"],
               high=details["h95"],excess=float(weights(a)@np.maximum(0,z[:,0]-LIMIT))),grouped,z


def report(bags,secret=None):
    tr,dev=bags[:2]
    lock=json.loads(Path("cap_lock.json").read_text())
    policy=lock["laws"]["local_protect_ce"]
    params,rec=learn(tr)
    if secret is None:
        data=build(tr,dev,policy,params)
        plans={name:optimize(data,lock["cap"],p) for name,p in [("stress",0.),("joint",1.)]}
        results={name:measure(data,u)[0] for name,u in zip(NAMES,np.eye(len(NAMES)),strict=True)}
        for name,item in plans.items():
            results[name]=measure(data,np.array(item["weights"]))[0]
        return dict(cap=lock["cap"],names=NAMES,models=rec,plans=plans,development=results)
    assert secret["names"]==NAMES
    assert all(rec[k]["digest"]==secret["models"][k]["digest"] for k in rec)
    out={}
    for key,bag in zip(("reference","two_phrases"),bags[2:],strict=True):
        data=build(tr,bag,policy,params)
        old,_=baseline(tr,bag)
        third=measure(data,np.eye(len(NAMES))[1])
        results={name:measure(data,u)[0] for name,u in zip(NAMES,np.eye(len(NAMES)),strict=True)}
        for name,item in secret["plans"].items():
            score,rows,raw=measure(data,np.array(item["weights"]))
            score.update(vs_v9=diff(rows,old),vs_third=diff(rows,third[1]),
                          h_interval=stats(raw,rows)["h_interval"],
                          changed_to_over=int(((raw[:,0]>LIMIT)&(third[2][:,0]<=LIMIT)).sum()),
                          changed_to_pass=int(((raw[:,0]<=LIMIT)&(third[2][:,0]>LIMIT)).sum()))
            results[name]=score
        out[key]=results
    return out


if __name__=="__main__":
    bags=augment(*map(Path,sys.argv[1:3]))
    saved=None if len(sys.argv)==3 else json.loads(Path(sys.argv[3]).read_text())
    print(json.dumps(report(bags,saved),allow_nan=False))
