"""Single sparse proposal using pre-law floors for the risk and gain tests."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r10_probe as p
from r10_probe import np,f,source,c,need
from scipy.optimize import linprog,milp,Bounds,LinearConstraint
PARAMS={
64:dict(old=-32,primary=2.0,prior=3,extra=.3,scaled=.061,cap=540),
96:dict(primary=65,prior=4,extra=.2,scaled=.07,cap=625),
128:dict(primary=42,prior=3,extra=.1,scaled=.076,cap=625)}
def measures(n,data,config):
    A,names,sign,info=data
    G,L,H,R=A.transpose(1,0,2)
    targets=[];rows=[];labels=[]
    for i,k in enumerate(names):
        z=info[k]
        primary=any(k==q[0]for q in c.r.LAWS)
        in16=any(k==q[0]for q in f.TRIALS)
        target=config['primary']if primary else config['prior']if in16 else config['extra']
        if k=='forced':target=6
        if k=='static':target=6
        if k in ('middle','mid_reverse','late_pulse','penultimate'):target=.04
        margin=config['scaled']
        if k in ('markov','rapid'):margin=.045
        if k=='long_hazard':margin=.09
        if k=='long55':margin=.073
        def add(kind,x,y):
            labels.append((k,kind))
            rows.append(x)
            targets.append(y)
        add('gain',G[i]-margin*L[i],target)
        add('risk',-L[i],-config['cap'])
        if primary:
            bound=config.get('old')if k in ('markov','rapid')else 240
            add('original',-H[i],-bound)
        if in16:
            p6=z['vs_r6']
            budget=.00093*(p6['old'][0]/1000)-p6['damage'][1]/1000
            if k=='long_hazard':budget=-config.get('hazard',1000)
            if k=='long55':budget=-config.get('static55',160)
            add('r6',-R[i],-budget)
    M=np.array(rows)
    ix=np.flatnonzero(np.max(M,axis=0)>0.00005)
    y=np.array(targets)
    scale=np.maximum(10,abs(y))
    return M[:,ix]/scale[:,None],y/scale,ix,labels,scale
def propose(n,data,config,sizes=(45,110,280,520)):
    M,y,ix,labels,scale=measures(n,data,config)
    fit=linprog(np.ones(len(ix)),A_ub=-M,b_ub=-y,bounds=(0,1),method='highs-ds')
    print(n,config,len(ix),fit.success,fit.fun,flush=True)
    if not fit.success:
        z=linprog(np.r_[np.zeros(len(ix)),-1.],A_ub=np.c_[-M,np.ones(len(y))],
             b_ub=-y,bounds=[(0,1)]*len(ix)+[(None,None)],method='highs-ds')
        print('conflict',z.fun,[(labels[i],round(float(w),4))for i,w in enumerate(-z.ineqlin.marginals)if w>.0001],flush=True)
        return None
    score=-fit.ineqlin.marginals@M
    rank=np.argsort(-score,kind='stable')
    for cap in sizes:
        use=rank[:cap]
        shape=len(use)
        r=milp(np.ones(shape),integrality=np.ones(shape),
               bounds=Bounds(0.,1.),constraints=LinearConstraint(M[:,use],lb=y,ub=np.inf),
               options={'node_limit':1000,'mip_rel_gap':0.})
        if r.x is None:continue
        sel=use[r.x>.5]
        print('proposal',cap,len(sel),'slack',((M[:,sel].sum(1)-y)*scale).round(2),flush=True)
        picked=sorted(map(int,ix[sel]))
        print('ids',n,json.dumps(picked),flush=True)
        return picked
def suite():
    picks=[]
    for n in (64,96,128):
        data=p.profile(n)
        value=propose(n,data,PARAMS[n])
        picks.append(value)
    return picks
if __name__=='__main__':suite()
