"""Cross-fit joint output innovations by differentiating conditional kernel score and risk."""
from pose import (c,m,np,Path,sys,json,augment,PARAM,scale,local_mean,residual_bank,
                  weights,expit,restrict,atoms,N,WIDTH,compact,minimize,LIMIT,stressed,
                  baseline,stats,diff,summary)
from single import model_digest
from local_center import shifts

SPREAD=8
IDS=np.repeat(np.arange(4),SPREAD)
NUM=len(IDS)
TEMP=.02
PENALTY=.002
CONTRASTS={"light":(.04,.5),"middle":(.16,.5),"strong":(.5,.5),"mean":(.16,0.)}


def basis(train,x,frames,audio):
    """Output center and directional fields depend only on a visible source."""
    center=local_mean(train,x,PARAM)
    bank=residual_bank(train,PARAM)
    base=[]
    fields=[]
    signs=np.array([[(-1.)**((i>>j)&1) for j in range(3)] for i in range(SPREAD)])
    for head in (1,2,3):
        u=center[head]
        base.append(u[:,IDS])
        residual=bank[head][:SPREAD]
        residual=residual-residual.mean(0)
        donor=residual.transpose(1,0,2).reshape(1,NUM,-1)
        avg=audio.mean(1) if head==1 else frames.mean(1)
        ref=train[1][:,142:182] if head==1 else train[1][:,182:282]
        time=u.shape[-1]//avg.shape[-1]
        def repeated(z):
            return np.tile(z[:,None],(1,1,time))
        def signed(z,k):
            return repeated(z)*np.tile(signs[:,k],4)[None,:,None]
        first,last=(audio[:,:4].mean(1),audio[:,-4:].mean(1)) if head==1 else (frames[:,0],frames[:,-1])
        contrast=avg-ref.mean(0)
        intercept=np.broadcast_to(contrast.mean(1,keepdims=True),avg.shape)
        items={"level":repeated(contrast),"brightness":repeated(intercept),
               "recent":repeated(last-avg),"early":repeated(first-avg),
               "donor":donor,"path":signed(last-first,2)}
        if head==1:
            centered=np.maximum(.03,audio.std(1))
            items["time"]=signed(centered,0)
            items["frequency"]=repeated(avg-.5*sum(shifts(avg,(40,))[:2]))
        else:
            up,left,right,down=shifts(avg,(10,10))[:4]
            for k,axis,g in [(0,'x',(right-left)/2),(1,'y',(down-up)/2)]:
                bias=((g*contrast).mean(1)/(np.mean(g*g,1)+.001)).clip(-1.,1.)
                items[axis+"recenter"]=repeated(g*bias[:,None])
                items[axis+"spread"]=signed(g,k)
                items[axis+"motion"]=signed(g*np.minimum(2.,np.sqrt(
                    ((last-first)**2).mean(1,keepdims=True))/.05),k)
            items["edge"]=repeated(avg-(left+right+up+down)/4)
        tag="sound" if head==1 else "visible"
        fields.append({tag+"_"+key:z for key,z in items.items()})
    return base,fields


def keys(fields):
    return sorted({name for layer in fields for name in layer})


def push(b,fields,theta):
    z=b.copy()
    for key,v in fields.items():
        z+=theta[key]*v
    return z


def emission(base,fields,theta):
    ans=[np.broadcast_to(np.eye(4)[IDS],(len(base[0]),NUM,4))]
    for z,v in zip(base,fields,strict=True):
        ans.append(np.rint(255*push(z,v,theta).clip(0,1))/255)
    return ans


def gradient(table,theta,price,tail):
    base,fields,targets,scales,weights_=table
    nr=len(targets[0])
    pred=[]
    gains=[np.ones((nr,NUM))]
    ids=np.r_[IDS,np.arange(4)]
    pair=(ids[None,:,None]!=ids[None,None,:]).astype(float)+np.zeros((nr,1,1))
    for j,(z,v) in enumerate(zip(base,fields,strict=True),1):
        raw=push(z,v,theta)
        arr=raw.clip(0.,1.)
        full=np.concatenate([arr,targets[j]],axis=1)
        dist=c.distance(full,scales[j],j)
        pair+=dist
        gains.append(np.exp(-dist[:,np.arange(NUM),NUM+IDS]))
        pred.append((arr,(raw>0)&(raw<1)))
    k=np.exp(-pair/4.)
    xx=k[:,:NUM,:NUM]
    xy=k[:,:NUM,NUM:]
    h=xx.mean((1,2))-2.*xy.mean((1,2))+k[:,NUM:,NUM:].mean((1,2))
    prod=np.prod(gains,axis=0)
    cost=np.exp(m.ETA*(1.-.15*sum(gains)-.4*prod))
    risk=cost.mean(1)
    gap=(h-LIMIT)/TEMP
    per=(1.-tail)*h+tail*TEMP*np.logaddexp(gap,0.)+price*risk
    loss=float(per@weights_)
    d=(1.-tail+tail*expit(gap))*weights_
    grad={key:0. for key in theta}
    for j,((x,mask),fields_j) in enumerate(zip(pred,fields,strict=True),1):
        y=targets[j]
        dx=((xx@x)/NUM-xx.mean(2)[:,:,None]*x+
            xy.mean(2)[:,:,None]*x-(xy@y)/4)*d[:,None,None]
        coeff=2*m.ETA*cost*(.15*gains[j]+.4*prod)*price*weights_[:,None]
        dx+=coeff[:,:,None]*(x-y[:,IDS])
        dx*=mask
        dx/=NUM*scales[j]*x.shape[2]
        for key,v in fields_j.items():
            grad[key]+=float(np.einsum('ijk,ijk->',dx,v))
    return loss,grad,float(weights_@h),float(weights_@risk)


def training(train):
    a,x,y,(fr,au)=train
    weight=weights(a)
    for i in range(4):
        val=(a//4)%4==i
        fold=restrict(train,~val)
        assert set(a[val]).isdisjoint(fold[0])
        yield (*basis(fold,x[val],fr[val],au[val]),[q[val] for q in y],scale(fold),weight[val])


def learn(train):
    tables=list(training(train))
    names=keys(tables[0][1])
    init={"sound_donor":.5,"visible_donor":.15,"visible_xspread":.15,"visible_yspread":.15}
    x0=np.array([init.get(key,0.) for key in names])
    fit={}
    records={}
    for label,(price,tail) in CONTRASTS.items():
        def objective(x,log=False):
            theta=dict(zip(names,x,strict=True))
            val=PENALTY*(x@x)
            grad=2*PENALTY*x
            h,r=0.,0.
            for table in tables:
                y,d,s,t=gradient(table,theta,price,tail)
                val+=y
                grad+=np.array([d[k] for k in names])
                h+=s
                r+=t
            if log:
                return [float(val),float(h),float(np.log(r)/m.ETA)]
            return val,grad
        result=minimize(objective,x0,jac=True,method="L-BFGS-B",
                       bounds=[(-1.5,1.5)]*len(x0),
                       options=dict(maxiter=80,ftol=1.e-10,gtol=1.e-7,maxcor=15))
        th=dict(zip(names,result.x,strict=True))
        records[label]=dict(digest=model_digest({k:np.array(v) for k,v in th.items()}),
            iterations=int(result.nit),parameters=len(th),success=bool(result.success),
            gradient=float(np.max(abs(result.jac))),initial=objective(x0,True),final=objective(result.x,True))
        fit[label]=th
    return fit,records
