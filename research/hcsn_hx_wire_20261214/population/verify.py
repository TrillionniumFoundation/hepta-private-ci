"""Recompute the deterministic queue, held scores, stability and independent checks."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import sys,json,platform
import numpy as np
import scipy
from model import Queue,DT,REST
from evaluation import data,drive,target,score,binned,grid,predictions,evaluate,constant,report
from checks import gradients,sample,slopes,unmerged,perturb,resolution,branch


def controls(m,signal,times,p,q):
    # Disable reset while leaving the same ODE and step hazard. Distinguish
    # expected event count from occupied-bin probabilities in this control.
    def levels(x):
        return m.tab(max(0.,x))
    x = REST
    states,pr = [],[]
    for u in signal:
        x,r = branch(x,12.,u,p,levels)
        states.append(x)
        pr.append(r)
    assert max(abs(q[:,10]-states))<1.e-12
    y = target(times)
    bins = -np.expm1(binned(np.log1p(-np.array(pr))))
    no_reset = report(y,bins,constant(y))
    no_reset['occupied_bins'] = no_reset.pop('expected_count')
    no_reset['expected_events'] = np.sum(pr)
    return dict(no_reset=no_reset,mean_population_margin_range=[min(q[:,4]),max(q[:,4])],
                no_reset_margin_range=[min(states),max(states)],
                cumulative_count=q[-1,11],count_variance=q[-1,12],
                bin_end_state_fields=['mean_pre_margin','mean_pre_Call','mean_pre_Put',
                                       'no_reset_end_margin','mean_count_so_far'],
                bin_end_states=q[9::10][:,[4,8,9,10,11]].tolist())


def main(folder=None):
    raw,times = data(folder)
    assert raw.min()>=-.34 and raw.max()<=1.1
    m = Queue()
    signal = drive(raw)
    results = {}
    for tag in ('hx','leak'):
        primary = grid(tag)
        diagnostic = primary.copy()
        diagnostic[:,0] = np.repeat([8.,12.,16.],5)
        diagnostic[:,1] = np.tile([1.6,1.8,2.,2.2,2.4],3)
        for key,cfg in [(tag,primary),(tag+'_edge_diagnostic',diagnostic)]:
            e,idx = evaluate(times,predictions(m,raw,cfg),cfg)
            results[key] = e
    # A fixed parameter vector for path diagnostics, also the selected prefix fit.
    p = grid('hx')[0]
    assert results['hx']['chosen']==[0]*5 and results['hx']['chronological']['index']==0
    run = m.run(signal,p)
    diagnostics = dict(controls=controls(m,signal,times,p,run),spline=slopes(m),
                       gradient=gradients(m,signal,times,p),perturbation=perturb(m,signal,times,p),
                       unmerged=unmerged(m,signal[89:137],p),monte_carlo=sample(m,signal,p,run),
                       refinement=resolution(m,raw,times,p))
    R,J = int(9/DT),int(1/DT)
    bound = (1.-np.exp(-p[5]*DT))*np.sum(np.exp(-(p[4]+p[5])*DT*(R+np.arange(J))))
    return dict(versions=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),
                settings=dict(panel='A',dt_ms=DT,hold_ms=8.,ramp_ms=1.,bin_ms=5.,
                              hazard_power=128,params=p.tolist(),minorization=bound,
                              minorization_block_steps=R+J,raw_range_nA=[raw.min(),raw.max()]),
                scores=results,checks=diagnostics)


if __name__=='__main__':
    print(json.dumps(main(*sys.argv[1:]),indent=2,allow_nan=False,
                     default=lambda v:v.item()))
