"""Label-free conditional weight field for the synthetic two-window kernel."""
import math,json,numpy as np
from window_edit import uv,fv,bounds,scaled_error,need,gap,sha,save
from window_open import mount
def local(par):
    # Standard Brownian first passage with the supplied binary64 parameters.
    x,a,m,s,h,t=map(float,par)
    z=0.
    for j in range(31):
        T=t-j*h
        if T<=0:break
        d=x+j*a
        u=s*math.sqrt(2*T)
        z+=.5*(math.erfc((d+m*T)/u)+math.exp(-2*m*d/(s*s))*math.erfc((d-m*T)/u))
    return z
def proposal(old,pct,wide):
    x,a,mu,s0,h,t=map(float,old)
    need(mu>0 and 0<t<=3 and h>0 and 0<pct<=200,'limits')
    def lifetime(s,a):
        k=2*mu/(s*s)
        return math.exp(-k*x)/(-math.expm1(-k*a))
    target=lifetime(s0,a)*pct/100
    desired=local(old)
    offsets=[0]+([j*k for j in range(1,52)for k in (1,-1)] if wide else [])
    count=0
    for offset in offsets:
        s=fv(uv(s0+offset/256))if offset else s0
        if not .6<=s<=1.:continue
        k=2*mu/(s*s)
        p=math.exp(-k*x)/target
        if not 0<p<1:continue
        aim=-math.log1p(-p)/k
        if not .5<=aim<=1.25:continue
        a1=fv(uv(aim))
        if abs(lifetime(s,a1)/target-1)*pct/100>1e-7:continue
        def cost(i):
            nonlocal count
            count+=1
            return local((x,a1,mu,s,fv(i),t))-desired
        lo,hi=uv(.1),uv(.5)
        if cost(lo)<0 or cost(hi)>0:continue
        while hi-lo>1:
            mid=(lo+hi)//2
            if cost(mid)>0:lo=mid
            else:hi=mid
        err,index=min((abs(cost(i)),i)for i in (lo,hi))
        if err>9.99e-9:continue
        return (a1,s,fv(index)),count,offset
    return None,count,None
def apply(M,u,t,pct):
    net=M.WindowNetwork()
    base=M.baseline()
    initial=net.forward(base,u,t)
    a=initial['contexts'][1]
    old=a['parameters']
    pair,c,_=proposal(old,pct,False)
    weights,n,offset=proposal(old,pct,True)
    rec=dict(u=u,T=t,request=pct,pair=pair is not None,tries=[c,n],offset=offset,counts=net.budget.counts)
    if weights is None:
        return dict(rec,status='no-proposal')
    need(pair is None or pair==weights,'priority')
    new=base.copy();new[1,7:]=weights
    r=net.forward(new,u,t)
    b=r['contexts'][1]
    params=b['parameters']
    need(np.array_equal(old[[0,2,5]],params[[0,2,5]])and
        np.array_equal(initial['outputs'][0],r['outputs'][0])and
        np.array_equal(base[:,:7],new[:,:7]),'fixed')
    m_err=gap(bounds(b['renewal']),bounds(a['renewal']))
    B_err=scaled_error(params,old,pct)
    ok=m_err<=1e-8 and B_err<=1e-7
    rec.update(status='accepted'if ok else 'rejected',raterr=B_err,merr=m_err,actual=weights,
        before=old.tolist(),child=sha(new.tobytes()),
        flow_abs=abs(float(r['prediction'][1]-initial['prediction'][1])))
    new[1,7:]=base[1,7:]
    need(new.tobytes()==base.tobytes(),'undo')
    return rec
def run(d):
    M=mount(d,d/'src')
    results={}
    cases=[(u,t,pct) for u in (-.8,-.6,-.1,.2,.35,.8)for t in (.5,1.2,2.25)for pct in (95,102,110)]
    rng=np.random.default_rng(1581491205)
    extra=[(float(rng.uniform(-1,1)),float(rng.uniform(.35,2.85)),int(rng.choice([92,96,98,103,107,115])))for _ in range(90)]
    for key,panel in [('prior',cases),('extra',extra)]:
        r=[]
        for u,t,pct in panel:
            r.append(apply(M,u,t,pct))
        print(key,sum(x['pair']for x in r),sum(x['status']=='accepted'for x in r),flush=True)
        results[key]=r
    save(d,'window_field.json',results)
