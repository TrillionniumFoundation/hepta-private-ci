"""Proposal-only LP, preserving R9 actions and an anchoring budget relative to R6."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r9_shift import TEST,source,f,c,need
from r9_rule import shift
import r9_pilot as pilot
import numpy as np
from scipy.optimize import linprog,milp,Bounds,LinearConstraint
def profile(n):
    a,b=f.shape(n)
    old=c.bits(f.origin()[-1]);root=c.bits(c.initial())
    B=np.array([f.lift(n,old,i) for i in range(a*b)])
    P=np.array([f.lift(n,root,i) for i in range(a*b)])
    hot=source()['picks'][f.NAMES.index(n)]
    sign=np.ones(a*b)
    B[hot]^=True;sign[hot]=-1
    info=source()['results']|{x['law'][0]:x for x in shift()}
    vals=[];names=[]
    for law in f.TRIALS+TEST:
        if law[1]!=n:continue
        name=law[0]
        T=(pilot.prefix(law)@pilot.tail(law)).reshape(-1,4).T*1e6
        a0,b,g,t=T
        correct=np.where(B,a0+g,b+t)
        wrong=np.where(B,b+t,a0+g)
        delta=np.where(B,a0-t,t-a0)
        v6=np.where(B==P,correct,-wrong)
        vals.append((wrong-correct,correct,delta,v6))
        names.append(name)
    return np.asarray(vals),names,sign,info
def model(n,A,names,sign,info,extra=True,v6=True,cap=365):
    G,L,H,R=A.transpose(1,0,2)
    active=np.flatnonzero((G.max(0)>0.0001)|(R.min(0)<-.0001)|(sign<0))
    tg=[];lhs=[];labels=[]
    vals=dict(static=8,markov=4,rapid=7,forced=12,long=120,double=80)
    for i,k in enumerate(names):
        if not extra and k not in source()['results']:continue
        z=info[k]
        if k in ('markov','rapid'):h=-42
        elif k=='static':h=200
        elif k in vals:h=340
        else:h=None
        p6=z['vs_r6']
        limit=.00093*(p6['old'][0]/1000)-p6['damage'][1]/1000
        oldnet=p6['net'][0]/1000
        target=vals.get(k,3 if n==64 else 1)
        if v6 and k in source()['results']:target=max(target,5-oldnet)
        if extra and k not in source()['results']:target=.2
        def add(kind,row,val):
            labels.append((k,kind))
            lhs.append(row[active])
            tg.append(val)
        add('gain',G[i],target)
        add('harm',-L[i],-605)
        if h is not None:add('orig',-H[i],-h)
        if v6 and k in source()['results']:add('r6',-R[i],-limit)
    return np.array(lhs),np.array(tg),active,labels
def probe(n,A,names,sign,info,extra,v6):
    M,d,ix,labels=model(n,A,names,sign,info,extra,v6)
    z=np.maximum(abs(d),10)
    B=M/z[:,None]
    y=d/z
    sol=linprog(np.ones(len(ix)),A_ub=-B,b_ub=-y,bounds=(0,1),method='highs-ds')
    print(n,extra,v6,len(ix),sol.success,sol.fun,flush=True)
    if not sol.success:
        x=linprog(np.r_[np.zeros(len(ix)),-1.],A_ub=np.c_[-B,np.ones(len(y))],
             b_ub=-y,bounds=[(0,1)]*len(ix)+[(None,None)],method='highs-ds')
        print(x.fun,[(labels[i],round(float(w),4)) for i,w in enumerate(-x.ineqlin.marginals) if w>1e-4],flush=True)
    else:
        score=-sol.ineqlin.marginals@B
        print('active',[(labels[i],round(float(w),4)) for i,w in enumerate(-sol.ineqlin.marginals)if w>1e-4],flush=True)
        print('score',sum(score>=1),sum(score>.99),flush=True)
    return sol
if __name__=='__main__':
    for n in (128,96,64):
        data=profile(n)
        for x,y in [(True,True),(False,True),(True,False),(False,False)]:probe(n,*data,x,y)
