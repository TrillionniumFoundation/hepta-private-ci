"""Pure constructed QP and certificate qualification, with no Hepta data."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key] = '1'
import sys
import time
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c
import qp_core as q


def run(np,minimize):
    matrix = np.zeros((3,159))
    matrix[0,0],matrix[1,1],matrix[2,0] = 1,1,-1
    rhs = np.asarray([1.,2.,-2.])
    checkpoints = []
    lam,delta,detail = q.optimize(np,minimize,matrix,rhs,
        lambda multiplier,state:checkpoints.append(state['accepted_iterations']))
    assert np.max(np.abs(delta.ravel()[:2]-[1.,2.])) < 1e-7
    assert np.max(np.abs(delta.ravel()[2:])) == 0
    assert detail['function_calls_completed'] == detail['function_calls_started']
    assert detail['matvecs_completed'] == 2*detail['function_calls_completed']
    phi = np.zeros((2,53));phi[:,0] = 1
    base = np.zeros((2,6));base[0,1] = -1;base[1,1] = .5
    data = dict(phi=phi,base=base,row=np.asarray([0,1]),winner=np.asarray([1,0]),
        other=np.asarray([0,1]),strict=np.asarray([True,False]))
    cert = q.rational_certificate(data,np.asarray([1.,1.]),None,F(2),F(0))
    assert cert['impossible_all_radii'] and F(cert['beta']) == F(3,2)
    assert cert['excludes_original_closed_domain'] and cert['necessary_radius_squared'] is None
    phi[1,0],phi[1,1] = 0,1
    candidate = np.zeros((3,53));candidate[0,:2] = [1,-.5]
    cert = q.rational_certificate(data,np.asarray([1.,.5]),candidate,F(2),F(0))
    assert F(cert['necessary_radius_squared']) == F(5,4)
    assert not cert['excludes_this_margin_problem']
    assert cert['candidate']['strict_zero_gaps'] == 1
    candidate[0,0] += 2**-32
    cert = q.rational_certificate(data,np.asarray([1.,.5]),candidate,F(2),F(1,2**32))
    assert cert['candidate']['inside_original_ball'] and cert['candidate']['exact_original_greedy_constraints_met']
    assert cert['candidate']['arm_violations'] == 0
    bound = q.rational_certificate(data,np.asarray([1.,.5]),None,F(1),F(0))
    assert bound['excludes_original_closed_domain']
    strengthened = q.rational_certificate(data,np.asarray([1.,.5]),None,F(1),F(1,2**32))
    assert strengthened['excludes_this_margin_problem'] and not strengthened['excludes_original_closed_domain']
    a,b,exact_b = q.compile_problem(np,data,F(1,2**32))
    assert np.array_equal(a[0,:53],phi[0]) and np.array_equal(a[1,:53],-phi[1])
    assert all(x == 0 for row in a for x in row[53:])
    assert exact_b == [F(1)+F(1,2**32),F(1,2)]
    return dict(synthetic_convex_queries=1,synthetic_objective_gradient_calls=detail['function_calls_completed'],
        synthetic_optimizer_iterations=detail['accepted_iterations'],exact_certificate_cases=5,
        original_domain_vs_margin_domain_distinguished=True,new_Hepta_data=0,new_Hepta_parameters=0,
        new_Actor_calls=0,new_Hepta_gradients=0)


if __name__ == '__main__':
    start = time.process_time()
    import numpy as np
    import scipy
    from scipy.optimize import minimize
    result = run(np,minimize)
    result.update(CPU_seconds=time.process_time()-start,numpy=np.__version__,scipy=scipy.__version__,
        source=c.pin(c.read(HERE/'qualify.py')),core=c.pin(c.read(HERE/'qp_core.py')))
    c.save(HERE,'QUALIFICATION.json',result)
    print(c.encoded(result).decode())
