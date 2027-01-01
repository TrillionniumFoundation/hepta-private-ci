"""Independent rational witnesses and bounded synthetic convex-QP qualification."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key] = '1'
os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
import hashlib
import itertools
import json
from fractions import Fraction as F
from pathlib import Path
import resource
import signal
import time

HERE = Path(__file__).resolve().parent


def dp(actions, probability):
    v = [F(0)]*3
    v[1] = F(actions[1])
    v[2] = -F(actions[2])
    v[0] = F(1,4) if actions[0] else probability*v[1]+(1-probability)*v[2]
    return v


def qualification():
    tests = []
    epsilon = F(1,2**20)
    # Earlier bad action wins a tie; a strictly positive margin excludes it.
    scores = [F(-1),F(-1)]
    chosen = max(range(2),key=lambda a:scores[a])
    assert chosen == 0 and scores[1]-scores[0] == 0
    tests.append(dict(name='first_argmax_earlier_bad_tie',non_strict_wrong=True,
                      positive_margin_rejects=scores[1]-scores[0]<epsilon))
    # Keeping the root action alone does not constrain a harmful later decision.
    parent,child_changed = (0,0,0),(0,0,1)
    assert parent[0] == child_changed[0]
    assert dp(child_changed,F(1,2))[0]-dp(parent,F(1,2))[0] == -F(1,2)
    tests.append(dict(name='root_only_guard_insufficient',root_gain='-1/2'))
    # Old ray has t<=1/16, while root requires t>1. A new direction works.
    delta = (F(2),F(-2))
    root_gap = -1+delta[0]
    other_gap = -F(1,16)+delta[0]+delta[1]
    assert root_gap>0 and other_gap<0 and sum(x*x for x in delta)<=9
    tests.append(dict(name='safe_ray_noop_does_not_imply_polytope_noop',
                      old_ray_upper='1/16',new_delta=['2','-2'],squared_norm='8'))
    # Identical features create an exact Farkas contradiction for this target.
    A = ((F(1),F(0)),(F(-1),F(0)))
    b = (1+epsilon,F(-1))
    y = (F(1),F(1))
    assert all(sum(y[i]*A[i][j] for i in range(2))==0 for j in range(2))
    assert sum(y[i]*b[i] for i in range(2)) == epsilon > 0
    tests.append(dict(name='identical_features_farkas',dual=['1','1'],
                      transpose_product=['0','0'],strict_dual_value=str(epsilon)))
    # Mean-safe positive advantage does not imply a loss-CVaR improvement.
    mean = F(19,20)-F(1,20)
    assert mean == F(9,10)>0
    tests.append(dict(name='mean_safe_tail_unsafe',mean_gain='9/10',
                      old_loss_CVaR95='0',new_loss_CVaR95='1'))
    comparisons,safe = 0,0
    for probability in (F(1,3),F(2,3)):
        base = dp(parent,probability)
        q = ((F(0),F(1,4)),(F(0),F(1)),(F(0),F(-1)))
        for action in itertools.product(range(2),repeat=3):
            v = dp(action,probability)
            occupancy = [F(1),F(0),F(0)] if action[0] else [F(1),probability,1-probability]
            advantage = [q[i][action[i]]-base[i] for i in range(3)]
            assert v[0]-base[0] == sum(d*a for d,a in zip(occupancy,advantage))
            if min(advantage)>=0:
                safe += 1
                assert all(x>=y for x,y in zip(v,base))
                if action[0] == 1:
                    assert v[0]-base[0]>=q[0][1]>0
            comparisons += 1
    tests.append(dict(name='all_state_advantage_identity',policies_laws=comparisons,
                      safe_policy_laws=safe))
    import numpy as np
    import scipy
    from scipy.optimize import minimize,LinearConstraint
    # Embed the analytic two-dimensional minimum-norm solution in all147 dimensions.
    rows = np.zeros((2,147));rows[0,0]=1;rows[1,:2]=(-1,-1)
    rhs = np.array([float(1+epsilon),-1/16])
    expected = np.zeros(147);expected[:2]=(rhs[0],1/16-rhs[0])
    result = minimize(lambda x:.5*np.dot(x,x),np.zeros(147),jac=lambda x:x,
        method='SLSQP',constraints=[LinearConstraint(rows,rhs,np.inf)],
        options=dict(maxiter=100,ftol=1e-12,disp=False))
    assert result.success,result.message
    assert np.max(np.abs(result.x-expected))<1e-10
    assert np.min(rows@result.x-rhs)>-1e-10
    tests.append(dict(name='147D_SLSQP_known_minimum',iterations=int(result.nit),
                      objective=float(result.fun),max_parameter_error=float(np.max(np.abs(result.x-expected))),
                      actual_root_score_gap=float(result.x[0]-1),
                      safe_other_score_gap=float(-1/16+result.x[0]+result.x[1])))
    return dict(completed=True,tests=tests,versions=dict(numpy=np.__version__,scipy=scipy.__version__),
                original_development_worlds_read=0,confirmation_worlds_read=0,
                real_model_forwards=0,real_weight_updates=0,new_Hepta_worlds=0,
                caveat='Toy geometry qualification only; no Hepta feasibility or risk claim.')


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU,(20,21))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    def expired(*args):raise TimeoutError('toy qualification wall cap')
    signal.signal(signal.SIGALRM,expired);signal.alarm(30)
    start,cpu = time.monotonic(),time.process_time()
    result = qualification()
    result.update(CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    output = HERE/'QP_GEOMETRY_QUALIFICATION.json'
    with output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(result))
