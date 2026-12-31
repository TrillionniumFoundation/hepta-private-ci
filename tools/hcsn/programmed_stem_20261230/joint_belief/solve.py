"""One LP per readout. Serialize both centered fields and all nominal dual multipliers."""
import json,sys
from pathlib import Path
import scipy
from scipy.optimize import linprog
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inputs import read,problem,sha,np,check
def solve(p,out,name):
    x=p['H'][p['indices']]/p['rms']
    w=p['prior'].astype(float)
    base=(w[1]-w[0])*p['rms']
    z=np.zeros_like(x)
    I=np.eye(25)
    A=np.block([[-p['y'][:,None]*x,z],[I,-I],[-I,-I]])
    b=np.r_[-1.1*p['mu'],base,-base]
    check(A.shape==(404,50))
    params=dict(presolve=True,maxiter=10000,time_limit=10.,
        primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,
        simplex_dual_edge_weight_strategy='steepest-devex')
    fit=linprog(np.r_[np.zeros(25),np.ones(25)],A_ub=A,b_ub=b,
        bounds=[(None,None)]*25+[(0,None)]*25,method='highs-ds',options=params)
    meta=dict(status=int(fit.status),iterations=int(fit.nit),margin_discrepancy=p['diff'])
    if not fit.success:return meta
    vector=fit.x[:25]/p['rms']
    field=np.array([-.5*vector,.5*vector],dtype='<f4')
    lam=np.maximum(-fit.ineqlin.marginals[:354],0.).astype('<f8')
    check(np.isfinite(field).all() and np.isfinite(lam).all())
    for key,mat in [('field',field),('multipliers',lam)]:
        with (out/(name+'.'+key)).open('xb') as f:f.write(mat.tobytes())
        meta[key]=sha(mat.tobytes())
    meta.update(buffered_min=float(fit.fun),maximum_violation=float(np.maximum(A@fit.x-b,0.).max()))
    return meta

if __name__=='__main__':
    folder,out=map(Path,sys.argv[1:])
    rows,priors,plans=read(folder)
    tasks={k:problem(rows,v,plans[k],k) for k,v in priors.items()}
    out.mkdir()
    result={'numpy':np.__version__,'scipy':scipy.__version__}
    for name,p in tasks.items():
        result[name]=solve(p,out,name)
        print(name,result[name],flush=True)
    with (out/'SOLVER.json').open('x') as fd:json.dump(result,fd,sort_keys=True,indent=1)
