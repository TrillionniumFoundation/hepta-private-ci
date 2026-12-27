"""Independent final constructors on the same frozen winning labels and l2 budget."""
from core import (np,F,g,WIDTH,TEST,TEST_SEED,FIT,FIT_SEED,targets,build,worlds,meta,
                  json,HERE,digest,sys,generation,flip)
from optimize import constraints,linprog,warnings,OptimizeWarning,MIN_GAP,margin
from subsets import load,expose_all,intervals,euclidean,accept,RHO
from benchmark import guarantee
from verify import parse_ids,read

MAX_PIVOTS=4096


def direct(A,b):
    # An LP over the absolute-coordinate radius. If the enclosing l2 ball is violated,
    # its supporting halfspace yields a valid cut. Only verified constructive answers count.
    pivot=0
    bound=np.r_[-b-MIN_GAP,np.zeros(98)]
    mat=np.vstack([np.c_[-A,np.zeros(len(A))],
                   np.c_[np.vstack([np.eye(49),-np.eye(49)]),-np.ones(98)]])
    trace=[]
    for _ in range(64):
        if pivot>=MAX_PIVOTS:
            break
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',OptimizeWarning)
            sol=linprog(np.r_[np.zeros(49),1.],mat,bound,method='highs-ds',
                        bounds=[(None,None)]*50,options={'threads':1,'maxiter':MAX_PIVOTS-pivot,
                        'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
        pivot+=int(sol.nit)
        if not sol.success:
            break
        x=sol.x[:49]
        v=float(np.linalg.norm(x))
        trace.append(dict(norm=v,amplitude=float(sol.x[49]),pivots=int(sol.nit)))
        if v<=RHO:
            return x,dict(trace=trace,pivots=pivot)
        mat=np.vstack([mat,np.r_[x/v,0.]])
        bound=np.r_[bound,RHO]
    return None,dict(trace=trace,pivots=pivot)


def run_one(lib,seed,n,level,mask,bank):
    panel=worlds(seed,n,level)
    rows,trees=build(lib,panel,bank,{})
    facts=expose_all(lib,panel,rows)
    labels=parse_ids(mask,targets(rows))
    expected=flip(trees,rows,labels)
    A,b=constraints(rows,labels)
    real=intervals(rows,facts,labels)
    x,history=direct(A,b)
    sol,_,iters=euclidean(A,b,np.r_[np.zeros(49),-b.max()])
    outcomes={}
    for name,candidate in [('simplex',x),('SLSQP',sol[:49])]:
        if candidate is None or margin(candidate,A,b)<MIN_GAP-1e-9:
            outcomes[name]=dict(proved=False)
            continue
        evidence=accept(real,candidate,panel,expected,'ball')
        outcomes[name]=dict(normalized_margin=margin(candidate,A,b),**evidence)
    print(n,level,mask,history['pivots'],iters,
          [v['proved'] for v in outcomes.values()],file=sys.stderr,flush=True)
    return dict(seed=seed,n=n,level=level,mask=mask,simplex_history=history,
                gradient_iterations=iters,outcomes=outcomes,certificate=guarantee(rows,labels,10,n))


def runner():
    sub=read('subsets')
    front=read('frontier')
    data=[]
    with load() as lib:
        bank=generation((WIDTH,))
        for level in (1.,.5):
            mask=int(sub['results'][str(level)]['best']['ball']['worst'])
            data.append(run_one(lib,FIT_SEED,FIT,level,mask,bank))
        masks=sorted({front['searches']['ball'][k] for k in ('best_point_pair','best_certificate')})
        for mask in masks:
            data.append(run_one(lib,TEST_SEED,TEST,1.,mask,bank))
    return dict(**meta('FRONTIER.md','construct.py','frontier.json','verify.py',
                       'benchmark.py','subsets.py','subsets.json','expose.cpp','optimize.py'),
                tasks=data)


if __name__=='__main__':
    print(json.dumps(runner(),indent=2,sort_keys=True,allow_nan=False))
