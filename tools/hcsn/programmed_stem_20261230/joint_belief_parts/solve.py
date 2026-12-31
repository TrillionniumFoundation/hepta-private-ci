"""Write two direct fields and eight minimum-L1 fields on the registered training constraints."""
import json,sys
from pathlib import Path
import scipy
from scipy.optimize import linprog
sys.path.insert(0,str(Path(__file__).resolve().parent))
from parts import training,data,field,sha,np,check
def solve(p,name):
    x=p['H'][p['indices']]/p['rms']
    w=p['prior'].astype(float)
    base=(w[1]-w[0])*p['rms']
    z=np.zeros_like(x)
    n=x.shape[1]
    I=np.eye(n)
    A=np.block([[-p['y'][:,None]*x,z],[I,-I],[-I,-I]])
    b=np.r_[-1.1*p['mu'],base,-base]
    check(A.shape==(354+2*n,2*n))
    params=dict(presolve=True,maxiter=10000,time_limit=10.,
        primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,
        simplex_dual_edge_weight_strategy='steepest-devex')
    fit=linprog(np.r_[np.zeros(n),np.ones(n)],A_ub=A,b_ub=b,
        bounds=[(None,None)]*n+[(0,None)]*n,method='highs-ds',options=params)
    meta=dict(status=int(fit.status),iterations=int(fit.nit),margin_discrepancy=p['diff'])
    if not fit.success:return meta
    vector=fit.x[:n]/p['rms']
    field=np.array([-.5*vector,.5*vector],dtype='<f4')
    lam=np.maximum(-fit.ineqlin.marginals[:354],0.).astype('<f8')
    check(np.isfinite(field).all() and np.isfinite(lam).all())
    meta.update(buffered_min=float(fit.fun),maximum_violation=float(np.maximum(A@fit.x-b,0.).max()))
    return dict(meta,stored=data(field),dual=data(lam))

def manual(p):
    w=p['prior'].copy()
    check(np.all(w[:,1:]==0) and w.shape==(2,26))
    w[:,24]=-w[:,0]
    w[:,25]=[-.5,.5]
    return dict(status=0,stored=data(w),dual=None)

if __name__=='__main__':
    folder,path=map(Path,sys.argv[1:])
    check(not path.exists())
    rows,plans,tasks,err=training(folder)
    print('before',len(tasks),err,flush=True)
    report=dict(numpy=np.__version__,scipy=scipy.__version__,max_difference=err,
                bank=data(field()),cases={})
    for k,p in tasks.items():
        obj=manual(p) if k.endswith('_manual') else solve(p,k)
        obj.update(width=p['H'].shape[1],design=sha(p['H'].tobytes()),scales=sha(p['rms'].tobytes()))
        report['cases'][k]=obj
        print(k,obj['status'],obj.get('buffered_min'),flush=True)
    with path.open('x') as f:json.dump(report,f,indent=1,sort_keys=True)
