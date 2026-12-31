from pathlib import Path
import sys,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r9_pilot as p
import numpy as np
from scipy.optimize import linprog, milp, LinearConstraint,Bounds
f=p.f
TARGET={
64:([20,6,20,25,20,20,5,10,100,440],[300,-40,200,-40],[350,500,500,400,700,500,500,520,1100,1100]),
96:([800,1400],[200],[350,600]),
128:([300,300,3800,20],[80],[180,500,1400,350])}
LOOSE={
64:([4,2,4,6,10,12,1,2,25,400],[300,-12,300,-15],[510,540,570,500,1100,950,950,1200,1700,1900]),
96:([400,700],[200],[350,1400]),
128:([100,100,3400,5],[200],[230,800,2900,1400])}
def propose(n,A,plan,limits=(75,250,700)):
    G=A[:,0];H=A[:,1];L=A[:,2]
    b,h,l=plan[n]
    M=np.vstack((G,-H[:len(h)],-L))
    y=np.r_[b,-np.array(h),-np.array(l),]
    mask=np.flatnonzero(np.max(G,axis=0)>0.0001)
    fit=linprog(np.ones(len(mask)),A_ub=-M[:,mask],b_ub=-y,bounds=(0,1),method='highs-ds')
    print(n,len(mask),fit.message,fit.fun,flush=True)
    if fit.success:
        w=-fit.ineqlin.marginals
        print('lp',w.round(4),flush=True)
        idx=mask[np.argsort(-w@M[:,mask],kind='stable')]
        for N in limits:
            ix=idx[:N]
            r=milp(np.ones(len(ix)),integrality=np.ones(len(ix)),
                bounds=Bounds(0,1),constraints=LinearConstraint(M[:,ix],lb=y,ub=np.inf),
                options={'node_limit':1000,'mip_rel_gap':0.})
            if r.x is None: continue
            pick=ix[r.x>.5]
            print(n,N,len(pick),M[:,pick].sum(1).round(2),flush=True)
            print(pick.tolist(),flush=True)
            return sorted(map(int,pick))
    else:
        scaling=np.maximum(10,abs(y))
        M=M/scaling[:,None]
        res=linprog(np.r_[np.zeros(len(mask)),-1.],A_ub=np.c_[-M[:,mask],np.ones(len(y))],b_ub=-y/scaling,bounds=[(0,1)]*len(mask)+[(None,None)],method='highs-ds')
        print('relax',res.fun,(-res.ineqlin.marginals).round(5),flush=True)
