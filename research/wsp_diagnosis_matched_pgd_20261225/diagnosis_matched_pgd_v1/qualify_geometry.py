"""Literal synthetic geometry qualification; never loads checkpoint data."""
import json
import time
from pathlib import Path
from fractions import Fraction
import numpy as np
import matched_core as core
import pgd_baseline as pgd

FIXTURES = [
    ([[1,0],[0,1]], [[2.1,.5],[4.8,1.25]]),
    ([[1,0,0],[0,1,0],[1,1,0],[-1,.5,0]], [[1,2],[3,1],[1,3],[2,4]]),
    ([[1,0,0],[0,2**-10,0],[.5,2**-12,0],[-1,0,0]], [[1,2],[2,3],[3,1],[1,4]]),
    ([[1,2,0],[0,1,3],[2,-1,1]], [[1,2],[3,4],[2,1]]),
]

def run(use_torch=False, progress=None):
    start=time.process_time();wall=time.perf_counter();receipt={'qualified':False,'failure':None,'fixtures':[],
        'real_model_calls':0,'real_updates':0,'synthetic_NumPy_updates':0,'synthetic_Torch_updates':0}
    try:
        if use_torch:
            import torch
            assert torch.get_num_threads()==1
        for number,(h,t) in enumerate(FIXTURES):
            H=np.asarray(h,dtype=np.float64);T=np.asarray(t,dtype=np.float64)
            stats=core.exact_statistics(H,T);W=np.full((T.shape[1],H.shape[1]),.125,dtype=np.float32)
            radius=core.shared_radius(W,stats,1);R=radius['radius'];assert R>0
            inside=np.full((1,H.shape[1]),R/(4*H.shape[1]));preserved,a=pgd.project_ball(inside,R)
            assert not a['outside'] and inside.tobytes()==preserved.tobytes()
            exterior=np.full((1,H.shape[1]),2*R);projected,a=pgd.project_ball(exterior,R)
            assert a['outside'] and pgd.norm2(projected)<=core.fq(R)**2
            for rows in [tuple(range(T.shape[1])),(1,)]:
                reference,info=pgd.numpy_reference(stats,rows,R,steps=16);receipt['synthetic_NumPy_updates']+=16
                prior=pgd.loss_numpy(core.project_sphere(stats['N'][list(rows)],R),stats['G'],stats['N'][list(rows)],float(stats['C_exact']))
                tolerance=2**-40*max(1.,float(stats['C_exact']))
                for loss in info['losses']:
                    assert loss-prior<=tolerance;prior=loss
                assert (core.fq(R)*(1-core.NORM_TOL))**2<=pgd.norm2(reference)<=core.fq(R)**2
                direct,di=core.direct_solve(stats,rows,R)
                lower=core.exact_dual_lower_bound(stats,direct,rows,di['mu'],R)
                actual=core.objective_exact(stats,reference,rows)
                assert lower<=actual
                bound=2*core.fq(pgd.setup(stats,rows,R)['L_upper'])*core.fq(R)**2/16+core.fq(tolerance)
                assert actual-lower<=bound
                result={'fixture':number,'rows':list(rows),'R':R,'NumPy_updates':16,
                        'stable_descent':True,'continuous_gap':float(actual-lower),'theoretical_iteration_bound':float(bound)}
                if use_torch:
                    D=torch.tensor(core.project_sphere(stats['N'][list(rows)],R),requires_grad=True)
                    G=torch.tensor(stats['G']);N=torch.tensor(stats['N'][list(rows)])
                    loss=.5*(D*(D@G)).sum()-(D*N).sum()+float(stats['C_exact']);loss.backward()
                    error=float(np.max(np.abs(D.grad.numpy()-(D.detach().numpy()@stats['G']-stats['N'][list(rows)]))))
                    assert error<=2**-38*max(1.,float(np.max(np.abs(N.numpy()))))
                    def event(e):
                        receipt['synthetic_Torch_updates']=number*32+(0 if len(rows)>1 else 16)+e['actual_updates_completed']
                        if progress is not None:progress(receipt)
                    candidate,audit=pgd.projected_gd(stats,rows,R,steps=16,progress=event)
                    distance=float(np.linalg.norm(candidate-reference));assert distance<=2**-30*R
                    assert audit['projection_inside_count']==0
                    result.update(Torch_updates=16,gradient_max_error=error,reference_distance=distance,execution=audit)
                receipt['fixtures'].append(result)
        zero=core.exact_statistics(np.zeros((2,2)),np.ones((2,2)))
        W=np.ones((2,2),dtype=np.float32);assert core.shared_radius(W,zero,1)['radius']==0
        receipt['qualified']=True
    except BaseException as exc:
        receipt['failure']={'type':type(exc).__name__,'message':str(exc)}
        raise
    finally:
        receipt.update(CPU_seconds=time.process_time()-start,wall_seconds=time.perf_counter()-wall)
        if progress is not None:progress(receipt)
    return receipt

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--torch',action='store_true');parser.add_argument('--out',required=True);a=parser.parse_args()
    from execution_io import dump
    result=run(a.torch,lambda value:dump(Path(a.out),value));print(json.dumps({'qualified':result['qualified'],'synthetic_NumPy_updates':result['synthetic_NumPy_updates'],'synthetic_Torch_updates':result['synthetic_Torch_updates'],'CPU_seconds':result['CPU_seconds']}))
