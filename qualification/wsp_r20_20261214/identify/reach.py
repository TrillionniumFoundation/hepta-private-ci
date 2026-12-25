"""Unrestricted two-layer perturbation inside the historical effective matrix radii."""
from circuit import Path,sys,np,json,load,run,softmax,gelu

def logit_bound(a,i,weights,r1,r3,n=128):
    Z=a.Z[i];S=a.S[i];H=a.H[i]; w=a.w[:4]
    u=Z.mean(0)
    u/=np.linalg.norm(u)
    t=Z@u
    residual=np.linalg.norm(Z-np.outer(t,u),axis=1)
    d=np.linspace(-r1,r1,n+1)
    shifts=gelu(S[None,:,:]+d[:,None,None]*t[None,:,None])-gelu(S)
    proj=np.max(abs(np.einsum('gj,njk->ngk',weights,shifts)),axis=0)
    eta=proj+(abs(weights)@(1.13*r1*residual+.399*(r1/n)**2*t**2))[:,None]
    h=np.abs(weights@H)
    h[:,:4]+=eta
    return eta@abs(w)+r3*np.linalg.norm(h,axis=1)+1e-6*abs(weights).sum(1)

def possible(a,d,r1,r3,n=128):
    cf,tab,rights,act,_=run(d,a.zp[None],1,1)
    ret=np.zeros((360,3,3),bool)
    ret[:,:,0]=True
    fragile=[]
    margins=[]
    for i,slot in enumerate(d['Y_ix']):
        t=tab[0,i]
        p=softmax(a.zp[i])
        raw=(cf[i,np.arange(2),t][:,None,:]-cf[i])*p
        u=raw.reshape(6,7)
        directions=np.concatenate([np.eye(7)-1/7,u-u.mean(1,keepdims=True)])
        z=logit_bound(a,i,directions,r1,r3,n)
        eps=z[:7]
        gap=u.sum(1)-z[7:]-np.maximum(-u,0)@(np.expm1(eps)-eps)
        val=gap.reshape(2,3)/(p@np.exp(eps))
        ret[slot,1:]=val<=1e-10
        assert ret[slot,1,t[0]] and ret[slot,2,t[1]]
        if (ret[slot].sum(1)>1).any():fragile.append(slot)
        if np.any(val>1e-10):margins.append(val[val>1e-10].min())
    return ret,fragile,min(margins)

def ingredients(a,d):
    cf,tab,rights,act,_=run(d,a.zp[None],1,1)
    rows=[]
    for i,slot in enumerate(d['Y_ix']):
        S=a.S[i];H=a.H[i];Z=a.Z[i]
        # Reference candidate l. All pairwise logit changes are relative to l.
        z=np.linalg.norm(Z,axis=1)
        L=1.13*np.linalg.norm(Z[:,None]-Z,axis=-1)[:,:,None]
        L=L+.798*np.abs(S[:,None]-S)*np.minimum(z[:,None],z)[:,:,None]
        dh=H[:,None]-H
        t=tab[0,i]
        c=cf[i,np.arange(2),t][:,None,:]-cf[i]
        u=c.reshape(6,7)*softmax(a.zp[i])
        W=np.einsum('nj,jlk->nlk',abs(u),L)
        M=(u@H)[:,None]-u.sum(1)[:,None,None]*H[None,:,:]
        def parts(weights,feature):
            lin=np.hypot(np.linalg.norm(feature,axis=2),np.linalg.norm(weights*a.w[:4],axis=2))
            quad=weights.max(2)*.5
            return lin,quad
        rows.append((*parts(L,dh),*parts(W,M),u))
    return [np.stack(x) for x in zip(*rows)]

def expanded(d,coeff,radius):
    a,b,c,e,u=coeff
    rho=radius*(a+radius*b)+2e-6
    lin=radius*(c+radius*e)+2e-6*abs(u).sum(2)[:,:,None]
    rem=np.maximum(0,-u)@(np.expm1(rho)-rho)
    lower=u.sum(2)[:,:,None]-lin-rem
    ratio=(softmax_cached(d)@np.exp(rho)).reshape(len(u),1,7)
    best=(lower/ratio).max(2).reshape(len(u),2,3)
    t=np.zeros((360,3,3),bool)
    t[:,:,0]=True
    t[d['Y_ix'],1:]=best<=1e-10
    assert t.any(2).all()
    return t,best

def softmax_cached(d):
    return softmax(d['parent'],axis=1)[:,None,:]

def local(tab):
    def go(p,r):
        if len(p)==4:
            yield tuple(p)
            return
        for idx in np.flatnonzero(tab[len(p),r]):
            yield from go(p+[(0,1,-1)[idx]],r-int(idx!=0))
    return list(go([],2))

from piecewise import clip,FEES,G,R
from itertools import product
from math import prod
def transfers(active,marks,fee):
    rows=[]
    for seq in active:
        gaps=0
        t,g,l,h=0,1,-4,4
        for a,(y,c) in zip(seq,marks):
            if a and not np.isfinite(y):
                # Give this missing action its best possible continuation, U = +4.
                v=clip(t+4*g,l,h)
                t,g,l,h=v,0,v,v
                gaps+=1
            else:
                r=a*R(float(y))-R(float(c))-fee if a else 0
                t,g,l,h=t+g*r,g*G,clip(t-4*g,l,h),clip(t+4*g,l,h)
        rows.append((gaps,t,g,l,h))
    return rows

def best(rows,v):
    return max(clip(t+g*v,l,h) for _,t,g,l,h in rows)

def evaluate(d,tab):
    answer={}
    for key,offset in [('C',120),('F',240)]:
        hours=[local(tab[i:i+4]) for i in range(offset,offset+120,4)]
        vals=[]
        for lag,fee in product(range(3),FEES):
            gaps=daily=hourly=0
            for i in reversed(range(30)):
                start=offset+4*i
                rows=transfers(hours[i],d['Y_pay'][start:start+4,lag],fee)
                gaps+=min(x[0] for x in rows)
                hourly+=best(rows,0)
                if i%10==9:v=0
                v=best(rows,v)
                if i%10==0:daily+=v
            vals.append((gaps,hourly,daily))
        answer[key]=dict(paths=prod(map(len,hours)),hours_with_choices=sum(len(x)>1 for x in hours),
             min_gaps=[v[0] for v in vals[::4]],
             nominal=[float(k) for k in vals[5][1:]],
             best_case=[float(max(x[j] for x in vals)) for j in [1,2]],
             negative=[sum(x[j]<0 for x in vals) for j in [1,2]])
    return answer

def prove(path):
    a,d=load(path)
    d['parent']=a.zp
    coeff=ingredients(a,d)
    out={}
    A=a.r1+1e-6
    B=a.r3+1e-6
    for n in (64,128,256):
        t,f,s=possible(a,d,A,B,n)
        row=dict(ambiguous_inputs=len(f),min_exclusion=float(s),outcomes=evaluate(d,t))
        if n==64:ref=t
        assert np.array_equal(t,ref)
        out['original_'+str(n)]=row
    for r in [A,.06,.08,.1,.12,.14,.16]:
        tab,bound=expanded(d,coeff,r)
        out[str(r)]=dict(ambiguous_inputs=int((tab.sum(2)>1).any(1).sum()),outcomes=evaluate(d,tab))
    def force(r,limit):
        tab,v=expanded(d,coeff,r)
        # Two historical hours in F have mandatory attempts on a missing mark under nominal latency.
        # For the first hour require the observed three-slot prefix, for the second only first Put.
        check=[]
        for slot,b,act in [(284,2,2),(285,1,0),(286,1,2),(340,2,2)]:
            if (slot==340)!=(limit==340): continue
            assert np.isnan(d['Y_pay'][286,1,0]) and np.isnan(d['Y_pay'][340,1,0])
            row=v[np.searchsorted(d['Y_ix'],slot),b-1]
            assert tab[slot,b,act]
            check.append(float(np.delete(row,act).min()))
        return check
    for limit in (286,340):
        r=.001
        good=[i for i in range(1,301) if min(force(i*r,limit))>1e-10]
        k=max(good)
        out['prefix_'+str(limit)]=dict(radius=k*r,lower=force(k*r,limit),historical=force(A,limit))
    return out
if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(prove(Path(sys.argv[1])),indent=1,allow_nan=False))
