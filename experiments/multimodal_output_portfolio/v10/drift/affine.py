"""Choose a camera perturbation and a dispersion budget from the visible source."""
from pose import (np,Path,sys,json,m,c,augment,features,train_gate,gate,PARAM,local_mean,
                  residual_bank,restrict,scale,compact,weights,stressed,baseline,
                  LIMIT,linprog,stats,summary,diff,minimize,expit,K,N)
from geometry import optics,byte
from capped import ACTIONS,MODE
from single import model_digest

ROOTS=("center","low","anchor","higher","voice")
RIDGE=.0005
TEMP=.02
ORIGIN=np.array([1.,0.,0.,1.,0.])
STEP=np.array([.12,.7,.7,.15,.04])
AXES=np.vstack([np.eye(5),-np.eye(5)])


def fields(frame,spec):
    view=frame.mean(1).reshape(-1,10,10)
    row,col=np.meshgrid(np.linspace(-1.,1.,10),np.linspace(-1.,1.,10),indexing="ij")
    edge=np.diff(view,axis=1,append=view[:,-1:])**2+np.diff(view,axis=2,append=view[:,:,-1:])**2
    def moment(x,y):
        return (x*y).mean((1,2))
    raw=[features(frame,spec)]
    for image in (view,edge):
        for axis in (row,col,row**2,col**2,row*col):
            raw.append(moment(image,axis))
    return np.column_stack(raw)


def train_direction(tr):
    actor,x,y,(frames,sound)=tr
    loss=np.empty((len(x),len(AXES)))
    for fold in range(4):
        val=actor%4==fold
        train=restrict(tr,~val)
        mu=local_mean(train,x[val],PARAM)
        w=scale(train)
        for i,axis in enumerate(AXES):
            z=ORIGIN+axis*STEP
            loss[val,i]=sum(np.mean((byte(optics(mu[j],z))-y[j][val])**2,axis=(1,2))/w[j] for j in (2,3))
    x=c.average(fields(frames,sound),actor)
    center=x.mean(0)
    scale_=np.maximum(x.std(0),1.e-6)
    x=(x-center)/scale_
    target=c.average(loss,actor)@(-AXES)
    std=np.maximum(target.std(0),1.e-4)
    target=(target-target.mean(0))/std
    coef=np.linalg.solve(x.T@x+len(x)*np.eye(x.shape[1]),x.T@target)
    return center,scale_,coef


def steer(model,f,a):
    mid,scale_,coef=model
    estimate=((fields(f,a)-mid)/scale_)@coef
    return np.argmax(estimate@AXES.T,axis=1)


def palette(lock):
    anchor=compact(lock["laws"]["local_protect_ce"])
    low=compact(lock["laws"]["local_protect_h"])
    high=compact(lock["laws"]["local_allow01"])
    center=np.zeros(4*N)
    center[::N]=.25
    voice=np.zeros((4,N))
    voice[:,1:K+1]=1./(4*K)
    table=np.stack([center,low,anchor,high,voice.ravel()])
    active=np.flatnonzero(np.max(table,axis=0)>1.e-13)
    idx=np.flatnonzero(anchor>1.e-13)
    support=np.zeros((len(table)+4,len(active)+2*len(idx)))
    support[:len(table),:len(active)]=table[:,active]
    labels=np.r_[MODE[active],MODE[idx],MODE[idx]]
    for j in (0,1):
        part=slice(len(active)+j*len(idx),len(active)+(j+1)*len(idx))
        support[len(table)+2*j,part]=center[idx]
        support[len(table)+2*j+1,part]=anchor[idx]
    assert np.max(abs(support@np.eye(4)[labels]-.25))<1.e-10
    assert support.min()>=-1.e-11
    support=support.clip(min=0.)
    for j in range(4):
        cols=labels==j
        support[:,cols]*=.25/support[:,cols].sum(1,keepdims=True)
    return support,labels,active,idx


def draw(mu,bank,axis,indices):
    support,labels,active,idx=indices
    values=[np.eye(4)[labels]]
    for j in (1,2,3):
        base=mu[j][MODE[active]]
        for k,h in enumerate(active%N):
            if h:
                amp,r=divmod(h-1,K)
                base[k]+=ACTIONS[amp][j-1]*bank[j][r,MODE[active[k]]]
        views=[base]
        for sign in (1.,-1.):
            if j==1:
                t=mu[j][MODE[idx]]
                for k,h in enumerate(idx%N):
                    if h:t[k]+=bank[j][(h-1)%K,MODE[idx[k]]]
            else:
                t=optics(mu[j],ORIGIN+sign*STEP*AXES[axis])[MODE[idx]]
            views.append(t)
        values.append(byte(np.concatenate(views)))
    return values


def build(tr,bag,lock,models):
    actor,x,y,(f,s)=bag
    mu=local_mean(tr,x,PARAM)
    bank=residual_bank(tr,PARAM)
    level=gate(models[0],f,s)
    axes=steer(models[1],f,s)
    ids=palette(lock)
    p,labels=ids[:2]
    t=len(labels)
    w=scale(tr)
    kernels=[]
    cost=[]
    for center,truth,axis in zip(zip(*mu),zip(*y),axes,strict=True):
        out=draw(center,bank,axis,ids)
        k=1.
        g=[]
        for j,(v,q) in enumerate(zip(out,truth,strict=True)):
            d=c.distance(np.concatenate([v,q])[None],w[j],j)[0]
            k*=np.exp(-d/4)
            g.append(np.exp(-d[np.arange(t),t+labels]))
        cross=k[:t,t:].mean(1)
        h=k[:t,:t]-cross[:,None]-cross[None,:]+k[t:,t:].mean()
        kernels.append(p@h@p.T)
        cost.append(p@np.exp(m.ETA*(1.-.15*sum(g)-.4*np.prod(g,axis=0))))
    return actor,np.stack(kernels),np.stack(cost),level


def use(data,expanded,gated):
    a,h,mom,z=data
    if not expanded:
        h=h[:,:len(ROOTS),:len(ROOTS)]
        mom=mom[:,:len(ROOTS)]
    if not gated:return a,h,mom
    b=np.column_stack([1.-z,z])
    return (a,np.einsum('ni,nj,nkl->nikjl',b,b,h).reshape(len(z),2*h.shape[1],2*h.shape[1]),
                np.einsum('ni,nj->nij',b,mom).reshape(len(z),-1))


def calibrate(data,cap,gated):
    a,h,mom=data
    group=c.average(h,a)
    p=weights(a)
    r=p@mom
    rho=1.645/np.sqrt(len(group)-1)
    groups=2 if gated else 1
    size=h.shape[1]//groups
    eq=np.repeat(np.eye(groups),size,axis=1)
    old=np.zeros(len(r))
    old[2::size]=1.
    start=np.zeros(len(r))
    start[::size]=1.
    def objective(u):
        value,d,_=stressed(group,u,rho)
        y=h@u
        t=(y@u-LIMIT)/TEMP
        return (value+TEMP*(p@np.logaddexp(0.,t))+RIDGE*np.sum((u-old)**2),
                         d+2*(p*expit(t))@y+2*RIDGE*(u-old))
    ans=minimize(objective,start,jac=True,method="SLSQP",bounds=[(0.,1.)]*len(r),
                constraints=[dict(type='eq',fun=lambda x:eq@x-1,jac=lambda x:eq),
                             dict(type='ineq',fun=lambda x:cap-1.e-9-r@x,jac=lambda x:-r)],
                options=dict(ftol=1.e-13,maxiter=500))
    u=np.maximum(ans.x,0.).reshape(groups,-1)
    u=(u/u.sum(1,keepdims=True)).ravel()
    assert r@u<=cap
    y,d=objective(u)
    lp=linprog(np.r_[-np.ones(groups),cap],A_ub=np.c_[eq.T,-r],b_ub=d,
               bounds=[(None,None)]*groups+[(0,None)])
    assert lp.success
    price=max(0.,float(lp.x[-1]))
    lower=y-d@u-price*cap+(d+price*r).reshape(groups,-1).min(1).sum()
    assert -1.e-10<=y-lower<1.e-5
    return dict(weights=u.tolist(),value=float(y),stress=stressed(group,u,rho)[0],
                moment=float(r@u),price=price,lower=float(lower),gap=float(y-lower))


def measure(data,u):
    a,h,mom=data
    values=np.column_stack([h@u@u,mom@u])
    grouped=c.average(values,a)
    s=stats(values,grouped)
    rec=dict(mean=s["mean"],above=s["out_of_range"],actors_above=s["actors_above"],
             upper=s["h95"],worst=float(values[:,0].max()),
             excess=float(weights(a)@np.maximum(0,values[:,0]-LIMIT)))
    return rec,grouped,values


def report(data,lock,plans=None):
    tr=data[0]
    models=train_gate(tr),train_direction(tr)
    digest=model_digest({str(i):np.array(v) for i,v in enumerate(models[0]+models[1])})
    if plans is None:
        out=dict(cap=lock["cap"],digest=digest,plans={})
        raw=build(tr,data[1],lock,models)
        for expand in (False,True):
            for gated in (False,True):
                input_=use(raw,expand,gated)
                key=("camera" if expand else "base")+("_gated" if gated else "_static")
                rec=calibrate(input_,lock["cap"],gated)
                rec.update(expand=expand,gated=gated,validation=measure(input_,np.array(rec["weights"]))[0])
                out["plans"][key]=rec
        return out
    assert digest==plans["digest"]
    out={}
    for name,bag in zip(("reference","two_phrases"),data[2:],strict=True):
        raw=build(tr,bag,lock,models)
        old,_=baseline(tr,bag)
        ref=measure(raw[:3],np.eye(raw[1].shape[1])[2])
        rows={"third":ref[0]}
        for key,plan in plans["plans"].items():
            inp=use(raw,plan["expand"],plan["gated"])
            rec,groups,values=measure(inp,np.array(plan["weights"]))
            rec.update(vs_third=diff(groups,ref[1]),vs_v9=diff(groups,old),
                        changed_to_over=int(((values[:,0]>LIMIT)&(ref[2][:,0]<=LIMIT)).sum()),
                        changed_to_pass=int(((values[:,0]<=LIMIT)&(ref[2][:,0]>LIMIT)).sum()))
            rows[key]=rec
        out[name]=rows
    return out


if __name__=="__main__":
    tr=augment(*map(Path,sys.argv[1:3]))
    cap=json.loads(Path('cap_lock.json').read_text())
    saved=None if len(sys.argv)==3 else json.loads(Path(sys.argv[3]).read_text())
    print(json.dumps(report(tr,cap,saved),allow_nan=False))
