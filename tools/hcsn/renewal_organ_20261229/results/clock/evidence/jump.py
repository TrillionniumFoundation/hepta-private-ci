"""A second synthetic distribution, generated only after a separate local plan."""
import importlib.util
import itertools
import os
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('transport',ROOT/'transport.py')
tr=importlib.util.module_from_spec(spec)
spec.loader.exec_module(tr)
check=tr.check
Q,C=tr.Q,tr.C
PLAN='1bc732252b0df60dfece9302f21fa48799616cdbacaaf6e5c52b902f571246db'
GROUPS=['constant','resample_1_32','resample_1_8','up','down','out_grid']


def simulation(group,n=4096,t=96):
    rng=np.random.default_rng(921000+group)
    eta=(0.,1./32,.125,0.,0.,.08)[group]
    r=rng.integers(0,4,size=(n,t),dtype='<i2')
    clock=rng.random((n,t))
    if group in [3,4]:
        r[:,:t//2]=0 if group==3 else 3
        r[:,t//2:]=3 if group==3 else 0
    else:
        for j in range(1,t):
            r[:,j]=np.where(clock[:,j]<eta,r[:,j],r[:,j-1])
    if group==5:
        p=np.array([.7,.9,.7,.9])[r]
        q=np.array([.02,.22,.02,.22])[r]
        c=np.array([.2,.2,.9,.9])[r]
    else:
        p=np.full((n,t),.8)
        q=Q[r]
        c=C[r]
    z=np.where(rng.random((n,t))<q,-1,1).astype('i2')
    z[:,0]=tr.sign(rng.random(n)-.5)
    target=np.cumprod(z,axis=1,dtype='i2')
    x=np.where(rng.random((n,t))<p,target,-target).astype('i2')
    fresh=rng.random((n,t))>=c
    fresh[:,0]=True
    for j in range(1,t):
        x[:,j]=np.where(fresh[:,j],x[:,j],x[:,j-1])
    return x,target,fresh,p,q,c


def posterior(x,eta,fresh=None):
    n,t=x.shape
    coeff=np.ones((t,4))
    for rem in range(1,t):
        z=(1-2*Q)*coeff[rem-1]
        coeff[rem]=(1-eta)*z+eta*np.mean(z)
    pos=np.full((n,4),.125)
    neg=pos.copy()
    adj=x.astype(float)
    stop=np.zeros((n,2),dtype='i2')
    for j in range(t):
        if j:
            pos=(1-eta)*pos+eta*pos.mean(1,keepdims=True)
            neg=(1-eta)*neg+eta*neg.mean(1,keepdims=True)
        cp=C if j else np.zeros_like(C)
        prior=(pos+neg)@cp
        rep=(x[:,j]==x[:,j-1]) if j else np.zeros(n,bool)
        adj[rep,j]*=(1-prior[rep])/(1+prior[rep])
        vp=(1-Q)*pos+Q*neg
        vn=(1-Q)*neg+Q*pos
        obs=np.where(x[:,j,None]>0,.8,.2)
        if fresh is None:
            lp=rep[:,None]*cp+(1-cp)*obs
            ln=rep[:,None]*cp+(1-cp)*(1-obs)
        else:
            check(j==0 or np.all(fresh[:,j]|rep))
            lp=np.where(fresh[:,j,None],(1-cp)*obs,cp)
            ln=np.where(fresh[:,j,None],(1-cp)*(1-obs),cp)
        pos,neg=vp*lp,vn*ln
        norm=(pos+neg).sum(1,keepdims=True)
        check(np.all(norm>0))
        pos/=norm
        neg/=norm
        terminal=.5+.5*((pos-neg)@coeff[t-j-1])
        action=np.where(terminal>=.9,1,np.where(terminal<=.1,-1,0))
        accepted=(stop[:,0]==0)&(action!=0)
        stop[accepted,0]=j+1
        stop[accepted,1]=action[accepted]
    return tr.posterior_label(pos.sum(1)),stop,adj,(pos+neg)[:,::2].sum(1)>.5


def extrema(obs,fresh):
    # Each likelihood and endpoint prediction is exact up to a common positive integer.
    # l,m are positive/negative mass for the minimum. u,v represent the maximum.
    l=m=u=v=1
    for z,ok in zip(obs,fresh):
        if l>m:
            l,m=7*l+m,l+7*m
        if u<v:
            u,v=7*u+v,u+7*v
        if ok:
            if z==1:
                l*=4
                u*=4
            else:
                m*=4
                v*=4
    return l,m,u,v


def exact_decision(x,fresh):
    check(np.all(fresh[:,0]) and np.all(fresh[:,1:] | (x[:,1:]==x[:,:-1])))
    answer=np.zeros((len(x),2),dtype='i2')
    for i,(seq,source) in enumerate(zip(x.tolist(),fresh.tolist())):
        l,m,u,v=extrema(seq,source)
        check(l*v<=m*u)
        action=1 if l>=9*m else (-1 if v>=9*u else 0)
        if action:
            answer[i]=(len(seq),action)
    return answer


def verify_extrema():
    n=tracks=0
    for signs in itertools.product((-1,1),repeat=5):
        for flags in itertools.product((False,True),repeat=4):
            if any(not flags[j] and signs[j]!=signs[j+1]for j in range(4)):
                continue
            n+=1
            a,b,c,d=extrema(signs,(True,)+flags)
            attained_lo=attained_hi=False
            for switches in itertools.product((False,True),repeat=4):
                x=y=1
                for z,toggle,ok in zip(signs,(False,)+switches,(True,)+flags):
                    if toggle:
                        x,y=7*x+y,x+7*y
                    if ok:
                        if z>0:
                            x*=4
                        else:
                            y*=4
                check(a*y<=b*x and x*d<=y*c)
                attained_lo|=a*y==b*x
                attained_hi|=x*d==y*c
                tracks+=1
            check(attained_lo and attained_hi)
    return dict(feasible_streams=n,endpoint_schedules=tracks,violations=0,unattainable=0)


def known(x,p,q,c,mask=None):
    a=np.full(len(x),.5)
    for j in range(x.shape[1]):
        prob=q[:,j]
        prior=a*(1-2*prob)+prob
        fresh=np.where(x[:,j]>0,p[:,j],1-p[:,j])
        if mask is None:
            cp=c[:,j] if j else 0.
            rep=(x[:,j]==x[:,j-1])*cp if j else 0.
            pa=prior*(rep+(1-cp)*fresh)
            pb=(1-prior)*(rep+(1-cp)*(1-fresh))
        else:
            pa=prior*np.where(mask[:,j],fresh,1.)
            pb=(1-prior)*np.where(mask[:,j],1-fresh,1.)
        a=pa/(pa+pb)
    return tr.posterior_label(a)


def methods(cells,group):
    x,truth,f,p,q,c=simulation(group)
    y=truth[:,-1]
    pred=dict(oracle=known(x,p,q,c),oracle_flag=known(x,p,q,c,f))
    gates={}
    for key,eta in [('fixed',0.),('dynamic',1/32)]:
        pred[key],gates[key],adj,pick=posterior(x,eta)
        hs={}
        ew={}
        for k,cell in cells.items():
            hs[k]=tr.sign(tr.batch_cell(cell,adj))
            decay=tr.past.model.duration_report(cell,k)['boundary_decay'][0]
            ew[k]=tr.sign(tr.emwa(adj,decay))
        pred['hcsn_'+key]=np.where(pick,hs['slow'],hs['fast'])
        pred['ewma_'+key]=np.where(pick,ew['slow'],ew['fast'])
    pred['flag'],gates['flag'],_,_=posterior(x,1/32,f)
    gates['integer_flag']=exact_decision(x,f)
    return dict(group=GROUPS[group],n=len(y),correct={k:int(np.sum(y==v))for k,v in pred.items()},
                paired={a+'_vs_'+b:tr.compare(pred[a],pred[b],y)for a,b in [
                    ('dynamic','fixed'),('hcsn_dynamic','hcsn_fixed'),('ewma_dynamic','ewma_fixed'),
                    ('dynamic','hcsn_dynamic'),('hcsn_dynamic','ewma_dynamic'),
                    ('flag','dynamic'),('oracle_flag','oracle')]},
                decisions=tr.timing(gates,truth))


def main():
    os.umask(0o077)
    check(tr.past.digest((ROOT/'PLAN_B_ZH.md').read_bytes())==PLAN)
    cells,_,_,_=tr.past.open_release(sys.argv[1])
    out=dict(plan=PLAN,exact_check=verify_extrema(),groups=[methods(cells,j)for j in range(6)])
    tr.past.record('jump_result.json',out)


if __name__=='__main__':
    main()
