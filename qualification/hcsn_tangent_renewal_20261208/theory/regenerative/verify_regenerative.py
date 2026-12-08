"""Exact arithmetic, independent mean-time BVP, and controller checks.

No population transient or training-speed claim is made. The BVP does not
reuse the analytic mean-time formula; the rational witness uses Fraction.
"""
import argparse
from dataclasses import asdict,replace
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.integrate import solve_bvp,solve_ivp

from stationary_boundary_feedback import (Parameters,mean_first_passage,
    mean_boundary_derivatives,rate_and_derivatives,controller,
    zero_drift_peak,zero_drift_folds,unique_equilibrium)


def exact_rational_witness():
    D=Q(1);L=Q(1);a=Q(9,10);d=Q(351,200);b0=Q(-5,2);w=Q(45,8)
    A=L-a;q=2*D*d-A*A
    roots=[Q(-1),Q(0),Q(1,2)];rows=[]
    for b in roots:
        z=L-b;T=(z*z-A*A)/(2*D);rate=1/(d+T)
        phi_prime=4*D*z/(z*z+q)**2
        f=b0+w*rate-b;linear=w*phi_prime-1
        assert f==0
        active=rate*T;refractory=rate*d
        assert active+refractory==1
        rows.append({'boundary':str(b),'mean_active_time':str(T),
                     'stationary_rate':str(rate),'controller_residual':str(f),
                     'controller_eigenvalue_tau_one':str(linear),
                     'active_mass':str(active),'refractory_mass':str(refractory),
                     'stable':linear<0})
    # Exact polynomial coefficients after multiplying the positive denominator.
    # (z-.5)(z-1)(z-2) = z^3 - 7/2 z^2 + 7/2 z - 1.
    actual=[Q(1),b0-L,q,q*(b0-L)+2*D*w]
    expected=[Q(1),Q(-7,2),Q(7,2),Q(-1)]
    assert actual==expected
    f=lambda b:b0+2*D*w/((L-b)**2+q)-b
    inward={'lower':str(f(Q(-2))),'upper':str(f(Q(4,5)))}
    assert f(Q(-2))>0 and f(Q(4,5))<0
    return {'q':str(q),'polynomial_coefficients':[str(x) for x in actual],
            'roots':rows,'invariant_interval':['-2','4/5'],'inward_drift':inward,
            'all_reset_gaps_positive':all(b<a for b in roots)}


def independent_mean_bvp(p,b):
    nodes=np.linspace(b,p.upper,151)
    def equation(y,u):
        return np.vstack([u[1],(-np.ones_like(y)-p.drift*u[1])/p.diffusion])
    def endpoints(left,right):return np.array([left[0],right[1]])
    sol=solve_bvp(equation,endpoints,nodes,np.zeros((2,len(nodes))),tol=1e-10,max_nodes=10000)
    if not sol.success:raise ArithmeticError(sol.message)
    grid=np.linspace(b,p.upper,501)
    residual=p.diffusion*sol.sol(grid,1)[1]+p.drift*sol.sol(grid)[1]+1
    return {'bvp_mean':float(sol.sol(p.reset)[0]),
            'max_mean_pde_residual':float(np.max(abs(residual))),
            'absorbing_boundary_residual':float(sol.sol(b)[0]),
            'reflecting_boundary_residual':float(sol.sol(p.upper)[1])}


def run(output):
    p=Parameters();exact=exact_rational_witness()
    checks=[]
    for mu in [-.7,-1e-8,0.,1e-8,.4]:
        pp=replace(p,drift=mu)
        for b in [-1.,0.,.5]:
            row=independent_mean_bvp(pp,b)
            analytic=mean_first_passage(b,pp)
            row.update({'drift':mu,'boundary':b,'analytic_mean':analytic,
                        'mean_absolute_error':abs(analytic-row['bvp_mean'])})
            checks.append(row)
    # Weak-gain root and gradient checks solve the perturbed controller anew.
    weak=replace(p,gain=2.,baseline=-8/9)
    base=unique_equilibrium(weak,-2.)
    eps=1e-5
    fd_b0=(unique_equilibrium(replace(weak,baseline=weak.baseline+eps),-2.)['boundary']-unique_equilibrium(replace(weak,baseline=weak.baseline-eps),-2.)['boundary'])/(2*eps)
    fd_w=(unique_equilibrium(replace(weak,gain=weak.gain+eps),-2.)['boundary']-unique_equilibrium(replace(weak,gain=weak.gain-eps),-2.)['boundary'])/(2*eps)
    weak_checks={**base,'expected_exact_boundary':'0','expected_baseline_gradient':'81/49',
                 'expected_gain_gradient':'36/49','baseline_gradient_fd':fd_b0,
                 'gain_gradient_fd':fd_w,
                 'baseline_gradient_fd_error':abs(fd_b0-base['boundary_baseline_gradient']),
                 'gain_gradient_fd_error':abs(fd_w-base['boundary_gain_gradient'])}
    trajectories=[]
    for initial in [-1.8,-.25,.25,.75]:
        sol=solve_ivp(lambda t,y:[controller(float(y[0]),p)],(0,160),[initial],rtol=2e-10,atol=2e-12)
        if not sol.success:raise ArithmeticError(sol.message)
        target=-1. if initial<0 else .5
        trajectories.append({'initial':initial,'final':float(sol.y[0,-1]),
                             'predicted_stable_equilibrium':target,
                             'absolute_error':abs(float(sol.y[0,-1])-target),
                             'solver_steps':len(sol.t)})
    folds=zero_drift_folds(p)
    report={'scope':'Stationary-response scalar controller with identity feedback S(rate)=rate; exact affine feedback bistability and folds. This is not stability of the transient population/renewal system.',
            'parameters':asdict(p),'exact_rational_witness':exact,
            'zero_drift_critical_gain':zero_drift_peak(p),'folds':folds,
            'independent_mean_pde_checks':checks,
            'maximum_mean_formula_error':max(r['mean_absolute_error'] for r in checks),
            'weak_gain_checks':weak_checks,'scalar_controller_trajectories':trajectories,
            'source_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),Path(__file__).with_name('stationary_boundary_feedback.py')]}}
    assert report['maximum_mean_formula_error']<2e-9
    assert max(abs(x['matching_residual']) for x in folds)<1e-10
    assert max(abs(x['first_derivative_residual']) for x in folds)<1e-10
    assert min(abs(x['second_derivative']) for x in folds)>1e-3
    assert max(x['absolute_error'] for x in trajectories)<2e-8
    assert max(weak_checks['baseline_gradient_fd_error'],weak_checks['gain_gradient_fd_error'])<1e-7
    output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'parameters':report['parameters'],'exact':exact,
                      'folds':folds,'maximum_mean_formula_error':report['maximum_mean_formula_error'],
                      'weak_gain_checks':weak_checks,'trajectories':trajectories},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('RESULTS.json'))
    run(parser.parse_args().output)
