"""Stable rare-event derivative integrals for the individual Gaussian boundary mixture."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import numpy as np,sys,json,math
from scipy.special import roots_genlaguerre,erfcx,log_ndtr
from threadpoolctl import threadpool_info
from ..crossing.cell import Cell,star
from ..check import read,sha
here=Path(__file__).resolve().parent
base=here.parent.parent
depth=.02
beta=6.
seed=20261210

def payoff(c,u,j):
    result=c.solve(star+u,beta)
    return -result['xgrad' if j==1 else 'beta_grad']

def transformed(c,k,n):
    epsilon=depth/k
    delta=epsilon/k
    result={}
    for j in (1,2):
        nodes,weights=roots_genlaguerre(n,j)
        a=nodes*delta
        g=payoff(c,a,j)
        w=weights*np.exp(-.5*(nodes/k)**2)
        # The global normal factor phi(k) is excluded until the final conversion.
        result[str(j)]=float((w@(g/nodes**j))/k)
        if j==1:
            mills=np.sqrt(np.pi/2)*erfcx((k+nodes/k)/np.sqrt(2.))
            result['G']=float(delta*(w@(mills*g/nodes)))
    return result

def rng_results(c,k,j,truth,rng):
    delta=depth/(k*k)
    blocks=128
    size=64
    def report(z):
        rel=z.reshape(blocks,size).mean(1)/truth
        return dict(mean_ratio=float(rel.mean()),zero_blocks=int((rel==0).sum()),
                    relative_rmse=float(np.sqrt(np.mean((rel-1)**2))),
                    max_abs_relative=float(max(abs(rel-1))),
                    empirical_per_draw_relative_variance=float(np.var(z/truth,ddof=1)))
    raw=rng.normal(size=blocks*size)
    conventional=np.zeros_like(raw)
    take=raw>k
    if take.any():
        u=depth/k*(raw[take]-k)
        conventional[take]=payoff(c,u,j)*np.exp(k*k/2)*np.sqrt(2*np.pi)
    results=dict(ordinary=report(conventional))
    for a in (0,j):
        g=rng.gamma(1+a,size=blocks*size)
        values=math.factorial(a)*np.exp(-.5*(g/k)**2)*payoff(c,delta*g,j)/(k*g**a)
        results['exponential' if a==0 else 'matched']=report(values)
    return results

def evaluate():
    pin=here/'SOURCE_MANIFEST.json'
    for name,h in read(pin)['files'].items():assert sha(base/name)==h
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    c=Cell()
    rng=np.random.default_rng(seed)
    M=c.expansion(beta)['money_curvature']
    Mb=c.expansion(beta)['money_shape_coefficient']
    output=dict(source=sha(pin),cases=[],offset=depth,beta=beta,seed=seed,
                limiting_shape_gradient=Mb/M,blocks=128,draws_per_block=64)
    for k in [4,8,12,20,30,40,80,160]:
        true=transformed(c,k,96)
        kappa=depth/k
        log_phi=-k*k/2-.5*np.log(2*np.pi)
        log={j:float(np.log(v)+log_phi) for j,v in true.items()}
        log10={j:float(z/np.log(10.)) for j,z in log.items()}
        info=dict(k=k,epsilon=kappa,log10=log10,ln=log,scaled_reference=true,
            ln_displacement_x=true['1']/true['G'],ln_displacement_beta=true['2']/true['G'],
            normalized_log_x=true['1']/true['G']*kappa/k,
            normalized_log_beta=true['2']/true['G']*M/Mb,
            no_active_block_probability=float(np.exp(64*log_ndtr(k))),
            quadrature={},sampling={})
        for n in (4,8,16,32):
            q=transformed(c,k,n)
            info['quadrature'][str(n)]={j:abs(q[j]/v-1) for j,v in true.items()}
        for j in (1,2):info['sampling'][str(j)]=rng_results(c,k,j,true[str(j)],rng)
        output['cases'].append(info)
        print(k,log10,info['normalized_log_x'],info['normalized_log_beta'],flush=True)
    return output
if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else here/'RESULT.json'
    r=evaluate()
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)

