"""Same 49-parameter, box-constrained convex objective by LP or Adam.

The LP and frozen-feature gradient use exactly the same teacher logit L1 loss,
interval hinge violation penalty and edit L1 penalty. Neither is policy NDU.
"""
from fractions import Fraction as F
import math
import time
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, eye, hstack, vstack

BOX = 1 / 16
REGULARIZER = 1e-6
VIOLATION_WEIGHT = 100.
STEPS = 8192
LEARNING_RATE = .01
LP_OPTIONS = {'time_limit':60,'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9,'ipm_optimality_tolerance':1e-10}


def compile_constraints(rows, parent):
    matrix, rhs = [], []
    for row in rows:
        phi, interval = np.asarray(row['phi']), row['interval']
        lo, hi = interval.project(-1), interval.project(2)
        if lo is None or hi is None:
            raise ValueError('no representable rowwise probability')
        offset = float(phi @ parent)
        if hi < 1:
            matrix.append(phi); rhs.append(math.log(hi / (1 - hi)) - offset)
        if lo > 0:
            matrix.append(-phi); rhs.append(offset - math.log(lo / (1 - lo)))
    a, b = np.asarray(matrix), np.asarray(rhs)
    if a.ndim != 2 or a.shape[1] != 49 or len(b) == 0 or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError('finite complete shared-head system required')
    phi = np.asarray([r['phi'] for r in rows])
    probability = np.clip([r['requested_probability'] for r in rows], 1e-12, 1-1e-12)
    target = np.log(probability/(1-probability))-phi @ parent
    return a, b, phi, target


def objective(a, b, phi, target, delta):
    residual = a @ delta - b
    return float(np.abs(phi@delta-target).mean()+VIOLATION_WEIGHT*np.maximum(residual, 0).mean() + REGULARIZER * np.abs(delta).mean())


def solve(rows, parent):
    preparation_cpu, preparation_wall = time.process_time(), time.perf_counter()
    a, b, phi, target = compile_constraints(rows, parent)
    m, d = a.shape
    n = len(rows)
    a_sparse, identity = csr_matrix(a), eye(d, format='csr')
    matrix = vstack([
        hstack([a_sparse, csr_matrix((m,d)), -eye(m,format='csr'),csr_matrix((m,n))]),
        hstack([identity, -identity, csr_matrix((d,m+n))]),
        hstack([-identity, -identity, csr_matrix((d,m+n))]),
        hstack([csr_matrix(phi),csr_matrix((n,d+m)),-eye(n,format='csr')]),
        hstack([-csr_matrix(phi),csr_matrix((n,d+m)),-eye(n,format='csr')])], format='csr')
    cost = np.r_[np.zeros(d), np.full(d, REGULARIZER/d), np.full(m, VIOLATION_WEIGHT/m),np.full(n,1/n)]
    bounds = [(-BOX, BOX)]*d + [(0,None)]*(d+m+n)
    preparation = {'cpu_seconds':time.process_time()-preparation_cpu,'wall_seconds':time.perf_counter()-preparation_wall}
    cpu, wall = time.process_time(), time.perf_counter()
    feasibility = linprog(np.zeros(d),A_ub=a_sparse,b_ub=b,bounds=[(-BOX,BOX)]*d,
                         method='highs',options=LP_OPTIONS)
    result = linprog(cost, A_ub=matrix, b_ub=np.r_[b,np.zeros(2*d),target,-target],
                     bounds=bounds, method='highs', options=LP_OPTIONS)
    lp_time = {'cpu_seconds':time.process_time()-cpu, 'wall_seconds':time.perf_counter()-wall}
    if not result.success or not np.isfinite(result.x).all():
        raise RuntimeError('fixed LP failed: '+str(result.message))
    direct = result.x[:d].copy()
    delta, first, second = np.zeros(d), np.zeros(d), np.zeros(d)
    cpu, wall = time.process_time(), time.perf_counter()
    checkpoints = []
    for step in range(1, STEPS+1):
        residual = a @ delta-b
        gradient = phi.T@np.sign(phi@delta-target)/n + VIOLATION_WEIGHT*a[residual>0].sum(axis=0)/m + REGULARIZER*np.sign(delta)/d
        first = .9*first+.1*gradient
        second = .999*second+.001*gradient*gradient
        delta = np.clip(delta-LEARNING_RATE*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8), -BOX, BOX)
        if step in (1, 128, 1024, 8192):
            checkpoints.append({'step':step, 'objective':objective(a,b,phi,target,delta)})
    adam_time = {'cpu_seconds':time.process_time()-cpu, 'wall_seconds':time.perf_counter()-wall}
    arms = {}
    for name, change in [('lp49',direct),('adam49',delta)]:
        beta = inward_box(parent,change)
        actual = beta-parent
        arms[name] = {'beta':beta, 'objective':objective(a,b,phi,target,actual),
                      'float_constraint_violations':int(np.count_nonzero(a@actual>b)),
                      'maximum_positive_logit_residual':float(np.maximum(a@actual-b,0).max()),
                      'actual_norm2':str(sum((F(x)-F(y))**2 for x,y in zip(beta,parent))),
                      'actual_max_abs_change':float(np.abs(actual).max())}
    return arms, {'same_objective':'mean_abs(Phi_delta-teacher_logit_shift)+100*mean_relu(A_delta-b)+1e-6*mean_abs(delta)',
                  'box':BOX,'dimensions':d,'constraints':m,'states':len(rows),
                  'common_constraint_preparation':preparation,
                  'LP_options':LP_OPTIONS,
                  'float_feasibility_prescreen':{'status':int(feasibility.status),'message':feasibility.message,'formal_feasibility_proof':False},
                  'lp':{'status':int(result.status),'message':result.message,'reported_objective':float(result.fun),
                        'inequality_dual_marginals':result.ineqlin.marginals.tolist(),**lp_time},
                  'adam':{'steps':STEPS,'learning_rate':LEARNING_RATE,'checkpoints':checkpoints,**adam_time},
                  'training_only_frozen_features':True,'end_to_end_NDU_optimality':False}, a, b


def inward_box(parent,change):
    result = []
    for old,delta in zip(parent,change):
        exact_low,exact_high = F(float(old))-F(1,16),F(float(old))+F(1,16)
        low,high = float(exact_low),float(exact_high)
        if F(low)<exact_low:
            low = math.nextafter(low,math.inf)
        if F(high)>exact_high:
            high = math.nextafter(high,-math.inf)
        new = min(max(float(old+delta),low),high)
        assert abs(F(new)-F(float(old)))<=F(1,16)
        result.append(new)
    return np.asarray(result,dtype='<f8')
