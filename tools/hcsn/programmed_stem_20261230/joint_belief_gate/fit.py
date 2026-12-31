"""Predeclared field construction and four anchored absolute-deviation LPs."""
from pathlib import Path
import sys,json,scipy
from scipy.optimize import linprog
sys.path.insert(0,str(Path(__file__).resolve().parent))
from gate import *

def solve(p,arm):
    target=p['H'][p['indices']]
    active=slice(0,62) if arm=='near' else slice(24,84)
    sign=p['y']
    middle=to_delta(p['middle'])
    x=target[:,active]/p['rms'][active]
    delta=1.1*p['mu']-sign*(target@middle)
    n=x.shape[1]
    I=np.eye(n)
    matrix=np.block([[-x*sign[:,None],np.zeros_like(x)],[I,-I],[-I,-I]])
    options=dict(presolve=True,maxiter=10000,time_limit=10.,
        primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,
        simplex_dual_edge_weight_strategy='steepest-devex')
    res=linprog(np.r_[np.zeros(n),np.ones(n)],A_ub=matrix,b_ub=np.r_[-delta,np.zeros(2*n)],
                bounds=[(None,None)]*n+[(0,None)]*n,method='highs-ds',options=options)
    result=dict(status=int(res.status),iterations=int(res.nit))
    if not res.success:return result
    solution=middle.copy()
    solution[active]+=res.x[:n]/p['rms'][active]
    stored=np.stack((-.5*solution,.5*solution)).astype('<f4')
    check(np.isfinite(stored).all())
    dual=np.maximum(-res.ineqlin.marginals[:354],0.).astype('<f8')
    return dict(result,nominal=float(res.fun),dual=data(dual),stored=data(stored))

def main(folder,path):
    check(not path.exists())
    legacy=consume(load())
    models=load_frozen()
    cases={}
    for name,arm,g,p,rows,plan in make(folder,legacy,models):
        key=name+'_'+arm
        if arm in ('near','local'):
            r=solve(p,arm)
        else:
            v=p['middle'].copy()
            if arm=='hybrid':
                v[:,24:84]=models[name+'_DMR'].astype(float)-p['prior'][:,:60].astype(float)
            r=dict(stored=data(v),status=0)
        cases[key]=dict(r,shape=p['H'].shape[1],gate=int(g.sum()),matrix=sha(p['H'].tobytes()),scales=sha(p['rms'].tobytes()))
        print(key,int(g.sum()),r['status'],r.get('nominal'),flush=True)
    tag=dict(numpy=np.__version__,scipy=scipy.__version__,cases=cases)
    with path.open('x') as f:json.dump(tag,f,sort_keys=True,indent=1)
    print(sha(path.read_bytes()),flush=True)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
