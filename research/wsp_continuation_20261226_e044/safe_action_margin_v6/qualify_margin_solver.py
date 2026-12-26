"""Deterministic synthetic convex fixtures; no empirical models or worlds."""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[variable]='1'
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time
import numpy as np
import margin_solver as solver


def main():
    start=time.process_time();reports=[]
    cases=[
        ('opposing_active',[[1],[-1]],[1,F(1,4)],F(1),F(2),[F(1,4)]),
        ('ball_active',[[1],[-1]],[1,F(1,4)],F(1),F(1,8),[F(1,8)]),
        ('enter_at_zero',[[1],[-1]],[1,0],F(1),F(2),[F(1,3)]),
        ('cross_active_boundary',[[1],[-1]],[1,F(-1,4)],F(1),F(2),[F(5,12)]),
        ('zero_row_constant',[[0]],[1],F(1),F(1),[F(0)]),
        ('zero_objective',[[1],[-1]],[-1,-1],F(1),F(1),[F(0)]),
        ('two_independent',[[1,0],[0,1]],[1,F(1,2)],F(1),F(2),[F(1,2),F(1,4)])]
    calls=0
    for name,rows,offsets,ridge,radius,exact in cases:
        A=np.asarray(rows,dtype=float);b=np.asarray(list(map(float,offsets)))
        optimum=solver.exact_certificate(A,b,exact,ridge,radius)['objective']
        methods={}
        for method,function in [('direct',solver.direct),('head_adam',solver.adam),('apg',solver.accelerated)]:
            x,run=function(A,b,ridge=ridge,radius=radius)
            calls+=1
            certificate=solver.exact_certificate(A,b,x,ridge,radius)
            assert certificate['feasible']
            assert certificate['lower_bound']<=optimum<=certificate['objective']
            if method=='direct':
                assert float(certificate['objective']-optimum)<1e-11
            methods[method]={'delta':x.tolist(),'run':run,'certificate':certificate,
                             'exact_objective_excess':certificate['objective']-optimum}
        reports.append({'name':name,'exact_minimizer':exact,'exact_objective':optimum,'methods':methods})
    preserved=solver.exact_certificate([[1]],[0],[F(1,3)],F(1),F(1))
    assert preserved['objective']==F(1,18)
    assert solver.exact_certificate([[1]],[0],[float(F(1,3))],F(1),F(1))['objective']!=F(1,18)
    raw=Path(solver.__file__).read_bytes()
    output={'schema':'hepta-margin-optimizer-synthetic-qualification-v1','status':'PASS',
        'cases':reports,'fraction_realized_difference_preserved':True,
        'solver_source':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
        'test_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'optimizer_fixture_calls':calls,'new_empirical_worlds':0,'checkpoint_reads':0,
        'Actor_calls':0,'scientific_fits':0,'holdout_reads':0,'CPU_seconds':time.process_time()-start}
    path=Path(__file__).resolve().parent/'MARGIN_SOLVER_FUNCTIONAL_QUALIFICATION_v2.json'
    with path.open('x') as stream:
        json.dump(output,stream,indent=2,default=str);stream.write('\n')
    print(json.dumps({k:v for k,v in output.items() if k!='cases'},default=str))


if __name__=='__main__':
    main()
