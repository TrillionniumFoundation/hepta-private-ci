"""Finite analytic checks; no optimization, model call, or real problem solve."""
import importlib.util
import time
import numpy as np
import matched_core as core
from bounds import distance_bound,rounding_cells
from stop_rule import state_bound


def run(raw_reference_path):
    start=time.process_time(); wall=time.perf_counter()
    spec=importlib.util.spec_from_file_location('sealed_raw_gradient_reference',raw_reference_path)
    raw=importlib.util.module_from_spec(spec);spec.loader.exec_module(raw)
    H=np.array([[1.,.5,-.25],[0.,1.,.5],[.5,-.5,1.],[1.,0.,.25]])
    T=np.array([[1.,-.5],[.25,1.],[.5,.25],[-.25,.75]])
    stats=core.exact_statistics(H,T)
    fixtures=[((0,1),np.array([[.125,-.0625,.03125],[.0625,0.,-.125]])),
              ((1,),np.array([[.0625,0.,-.125]])),
              ((0,1),np.zeros((2,3))),((1,),np.zeros((1,3)))]
    rows_out=[]
    for rows,D in fixtures:
        a=state_bound(stats,D,rows,.5);b=raw.bound(H,T,D,rows,.5)
        keys=['bound','radius_slack_term','stationarity_term','lambda','exact_gradient_norm2','exact_D_norm2']
        assert all(a[k]==b[k] for k in keys)
        assert a['exact_objective']==core.objective_exact(stats,D,rows)
        rows_out.append({'rows':list(rows),'raw_H_T_and_reused_statistics_equal':True})
    simple=core.exact_statistics(np.array([[1.]]),np.array([[2.]]))
    scalar=[]
    for value,expected in [(.25,False),(.5,True)]:
        D=np.array([[value]]);W=np.array([[1.]],dtype=np.float32)
        a=state_bound(simple,D,(0,),.5);encoded={k:core.rr(v) for k,v in a.items()}
        distance=distance_bound(encoded,.5,1.,simple['g2'],simple['n2_rows'][0])
        assert distance['distance2_upper']>=core.fq(.5-value)**2
        edited=(W.astype(np.float64)+D).astype(np.float32)
        cells=rounding_cells(W,D,edited,(0,),.5,distance['distance2_upper'])
        assert cells['all_editable_cells_proved'] is expected
        scalar.append({'D':value,'known_analytic_optimum':.5,'expected_proof':expected,'observed_proof':cells['all_editable_cells_proved']})
    return {'passed':True,'raw_gradient_comparisons':rows_out,'scalar_composition':scalar,
            'synthetic_optimizer_updates':0,'synthetic_direct_solver_calls':0,'new_model_calls':0,
            'synthetic_exact_gradient_evaluations':10,'reused_statistics_builds':2,
            'independent_raw_H_T_statistics_builds':4,
            'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall}
