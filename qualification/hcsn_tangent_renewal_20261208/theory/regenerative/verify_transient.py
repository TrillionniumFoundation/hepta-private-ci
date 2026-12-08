"""Reproduce transient susceptibility and certified frequency upper bounds.

mpmath.iv supplies directed interval enclosures; exact rational model constants
and frequency endpoints avoid replacing the mathematical witness by floats.
"""
import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

import mpmath as mp
import numpy as np
from scipy.optimize import brentq, root

from transient_response import (Population, analytic_characteristic, characteristic,
    cycle_moments, high_frequency_bound, independent_resolvent_bvp,
    numerical_winding, susceptibility, susceptibility_derivative)


def certified_small_gain(boundary,delta,radius,tau=Fraction(50),target=Fraction(19,20)):
    """Whole-frequency bound from moments, exact partition and interval arithmetic."""
    mp.iv.dps=60;iv=mp.iv
    rat=lambda x:iv.mpf(Fraction(x).numerator)/iv.mpf(Fraction(x).denominator)
    def up(x):return float(np.nextafter(float(x.b),np.inf))
    def down(x):return float(np.nextafter(float(x.a),-np.inf))
    def pair(x):return [str(x.a),str(x.b)]
    def fs(x):return str(Fraction(x))
    def ch(x):return (iv.exp(x)+iv.exp(-x))/2
    def sh(x):return (iv.exp(x)-iv.exp(-x))/2
    D=Fraction(1);L=Fraction(1);a=Fraction(9,10);d=Fraction(351,200)
    w=Fraction(45,8);b=Fraction(boundary);Z=L-b;A=L-a
    if not (D>0 and d>0 and tau>0 and Z>A>0 and 0<delta<radius):
        raise ValueError('Certificate domain is not admissible.')
    hit=(Z*Z-A*A)/(2*D);m=d+hit;J=1/m
    hit2=(5*Z**4-6*Z*Z*A*A+A**4)/(12*D*D)
    m2=d*d+2*d*hit+hit2;g=w*J*J*Z/D
    lowden=1-rat(delta*m2/(2*m))
    if not lowden.a>0:raise ValueError('Low-frequency moment denominator is not positive.')
    low=rat(g)/lowden
    x=iv.sqrt(rat(radius/(2*D)))
    H=ch(x*rat(A))/sh(x*rat(Z))
    if not H.b<1:raise ValueError('High-frequency renewal bound is not below one.')
    high=rat(w*J)/(rat(tau)*iv.sqrt(rat(D*radius)))*ch(x*rat(Z))/sh(x*rat(Z))/(1-H)
    if not low.b<1 or not high.b<1:
        raise ValueError('Low or high frequency sufficient bound failed.')
    def B_point(omega):
        om=rat(omega);u=iv.sqrt(om/(2*rat(D)));k=iv.mpc(u,u)
        K=iv.exp(-iv.j*om*rat(d))*ch(k*rat(A))/ch(k*rat(Z))
        return (1-K)/(iv.j*om)
    pending=[(Fraction(delta),Fraction(radius),0)];accepted=[]
    while pending:
        left,right,depth=pending.pop();mid=(left+right)/2;half=(right-left)/2
        bc=abs(B_point(mid));lower=bc.a-rat(half*m2/2)
        if lower.a>0:
            bound=rat(w*J*Z/D)/(lower*iv.sqrt(1+rat(tau*left)**2))
            passed=bound.b<rat(target).a
        else:passed=False
        if passed:
            accepted.append({'left':fs(left),'right':fs(right),'midpoint':fs(mid),
                'midpoint_abs_B_enclosure':pair(bc),
                'B_whole_interval_lower':down(lower),
                'loop_upper':up(bound),'loop_enclosure':pair(bound),'depth':depth})
        else:
            if depth>=22:raise RuntimeError('Certificate refinement cap reached.')
            pending.extend([(mid,right,depth+1),(left,mid,depth+1)])
    accepted.sort(key=lambda row:Fraction(row['left']))
    cursor=Fraction(delta)
    for row in accepted:
        if Fraction(row['left'])!=cursor:raise AssertionError('Frequency coverage has a gap.')
        cursor=Fraction(row['right'])
    if cursor!=radius:raise AssertionError('Frequency coverage ends early.')
    upper=max(up(low),up(high),max(row['loop_upper'] for row in accepted))
    if upper>=1:raise AssertionError('Whole-frequency sufficient certificate failed.')
    return {'boundary':fs(b),'parameters_exact':{'D':fs(D),'L':fs(L),'a':fs(a),
            'd':fs(d),'w':fs(w),'tau':fs(tau)},
        'rate_exact':fs(J),'cycle_mean_exact':fs(m),'cycle_second_moment_exact':fs(m2),
        'static_loop_gain_exact':fs(g),'interval_decimal_precision':60,
        'low_frequency_halfdisk_radius':fs(delta),'low_frequency_loop_bound':up(low),
        'low_frequency_enclosure':pair(low),'high_frequency_radius':fs(radius),
        'high_frequency_loop_bound':up(high),'high_frequency_enclosure':pair(high),
        'middle_frequency_interval_count':len(accepted),
        'middle_frequency_loop_bound':max(row['loop_upper'] for row in accepted),
        'whole_frequency_loop_upper':upper,'certified_gap_to_one':1-upper,
        'coverage_verified_exactly':True,'intervals':accepted,
        'scope':'Sufficient analytic/interval small-gain bound for linearized normalized-mass model; not a nonlinear stability theorem.'}


def complex_root(seed,p):
    def residual(x):
        v=analytic_characteristic(complex(*x),p)
        return [v.real,v.imag]
    sol=root(residual,[seed.real,seed.imag],tol=1e-11)
    s=complex(*sol.x);err=abs(analytic_characteristic(s,p))
    if not sol.success and err>1e-9:raise RuntimeError('Complex root failed.')
    if err>1e-8:raise RuntimeError('Complex root residual exceeds gate.')
    return {'real':s.real,'imag':s.imag,'G_residual':err,
            'C_residual':abs(characteristic(s,p))}


def crossing_candidates(p,omega_max=32.,grid_size=8192):
    """Finite search and local crossing verification; not global root isolation."""
    grid=np.linspace(1e-5,omega_max,grid_size+1)
    f=lambda om:(p.gain*susceptibility(1j*om,p)).real-1
    values=np.array([f(om) for om in grid]);out=[]
    for i in range(grid_size):
        if values[i]*values[i+1]>=0:continue
        om=brentq(f,grid[i],grid[i+1],xtol=1e-13)
        response=p.gain*susceptibility(1j*om,p)
        tau=response.imag/om
        if tau<=0:continue
        cp=p.gain*susceptibility_derivative(1j*om,p)
        slope=-1j*om/(tau-cp)
        derivative_fd=p.gain*(susceptibility(1j*om+1e-5,p)-
            susceptibility(1j*om-1e-5,p))/(2e-5)
        with mp.workdps(60):
            Dm=mp.mpf(str(p.diffusion));Zm=mp.mpf(str(p.upper))-mp.mpf(str(p.boundary))
            Am=mp.mpf(str(p.upper))-mp.mpf(str(p.reset));dm=mp.mpf(str(p.delay))
            Jm=1/(dm+(Zm*Zm-Am*Am)/(2*Dm));wm=mp.mpf(str(p.gain))
            def exact_response(z):
                k=mp.sqrt(z/Dm)
                return wm*Jm*k*mp.tanh(k*Zm)/(1-mp.exp(-dm*z)*mp.cosh(k*Am)/mp.cosh(k*Zm))
            derivative_mp=complex(mp.diff(exact_response,mp.mpc(0,str(om))))
        minus=complex_root(1j*om,replace(p,controller_time=tau*(1-1e-4)))
        plus=complex_root(1j*om,replace(p,controller_time=tau*(1+1e-4)))
        out.append({'omega':om,'controller_time':tau,'real_condition_residual':abs(f(om)),
            'ds_dtau_real':slope.real,'ds_dtau_imag':slope.imag,
            'susceptibility_derivative_fd_error':abs(cp-derivative_fd),
            'susceptibility_derivative_fd_relative_error':abs(cp-derivative_fd)/abs(cp),
            'susceptibility_derivative_independent_mp_error':abs(cp-derivative_mp),
            'susceptibility_derivative_independent_mp_relative_error':abs(cp-derivative_mp)/abs(cp),
            'root_at_tau_minus_relative_1e4':minus,'root_at_tau_plus_relative_1e4':plus})
    out.sort(key=lambda row:row['controller_time'],reverse=True)
    return {'omega_search_interval':[float(grid[0]),omega_max],
            'uniform_intervals':grid_size,'candidates':out,
            'scope':'Candidates from finite frequency scan and simple-root continuation. No proof of complete crossing enumeration or nonlinear Hopf/limit cycle.'}


def run(output):
    baseline=Population();results={'model':'zero-drift reflected diffusion with moving absorbing boundary, fixed absolute reset and deterministic delay',
        'scope':'Local normalized-mass linearization, assuming positive reset gap; no global transient flux cap or nonlinear stability claim.',
        'independent_bvp':[],'zero_frequency':[],'fast_real_instability':[],
        'tau_one_complex_roots':[],'slow_feedback':[],'crossing_candidates':[]}
    for b in [-1.,0.,.5]:
        p=replace(baseline,boundary=b)
        exact=p.rate*p.rate*p.Z/p.diffusion
        results['zero_frequency'].append({'boundary':b,'chi_zero':susceptibility(0,p).real,
            'stationary_rate_derivative':exact,'static_loop_gain':p.gain*exact,
            'G_zero':analytic_characteristic(0,p).real,'moments':cycle_moments(p)})
    for b in [-1.,.5]:
        p=replace(baseline,boundary=b)
        for s in [.1,1.,3.]:
            results['independent_bvp'].append({'boundary':b,**independent_resolvent_bvp(s,p)})
        fast=replace(p,controller_time=.01)
        sr=brentq(lambda x:characteristic(x,fast).real,0.,1.,xtol=1e-14)
        direct=independent_resolvent_bvp(sr,fast)
        results['fast_real_instability'].append({'boundary':b,'tau':.01,'positive_eigenvalue':sr,
            'C_zero':characteristic(0,fast).real,'C_one':characteristic(1,fast).real,
            'C_residual':abs(characteristic(sr,fast)),
            'independent_bvp':direct,
            'bvp_characteristic_residual':abs(1+.01*sr-p.gain*direct['bvp_susceptibility'])})
        seeds=[.081+1.709j] if b==-1 else [2.73+2.56j,.5+5.55j,.19+9.35j,.002+12.99j]
        radius=4 if b==-1 else 32
        roots=[complex_root(seed,p) for seed in seeds]
        results['tau_one_complex_roots'].append({'boundary':b,'tau':1.,'positive_imaginary_roots':roots,
            'conjugate_roots_implicit':True,'tail_bound':high_frequency_bound(radius,p),
            'contour_diagnostics':[numerical_winding(p,radius,n) for n in [2048,4096]],
            'scope':'Root locations and sampled winding are numerical; independent review may provide separate rigorous root enclosures.'})
        results['crossing_candidates'].append({'boundary':b,**crossing_candidates(p)})
    for b,delta,radius in [(Fraction(-1),Fraction(1,25),Fraction(1)),
                           (Fraction(1,2),Fraction(1,10),Fraction(8))]:
        cert=certified_small_gain(b,delta,radius)
        p=replace(baseline,boundary=float(b),controller_time=50.)
        om=np.concatenate([[0.],np.geomspace(1e-6,1e3,4000)])
        vals=np.array([abs(p.gain*susceptibility(1j*x,p)/(1+1j*50*x)) for x in om])
        cert['sampled_loop_maximum']=float(np.max(vals))
        cert['sampled_maximum_frequency']=float(om[np.argmax(vals)])
        cert['contour_diagnostic']=numerical_winding(p,float(radius),4096)
        results['slow_feedback'].append(cert)
    middle=replace(baseline,boundary=0.,controller_time=50.)
    mr=brentq(lambda s:characteristic(s,middle).real,0,1,xtol=1e-15)
    results['middle_branch_tau50']={'positive_real_root':mr,
        'characteristic_residual':abs(characteristic(mr,middle)),
        'reason':'w*chi(0)=10/9>1; every positive tau has a positive real characteristic root.',
        'contour_diagnostic':numerical_winding(middle,4.,4096)}
    base=Path(__file__).resolve().parent
    results['source_hashes']={name:hashlib.sha256((base/name).read_bytes()).hexdigest()
        for name in ['transient_response.py','verify_transient.py','TRANSIENT_THEORY.md']}
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    text=json.dumps(results,indent=2,allow_nan=False)+'\n'
    output.write_text(text)
    print(json.dumps({'output':str(output),'independent_bvp_max_error':max(row['absolute_error'] for row in results['independent_bvp']),
        'slow_certificate_bounds':[{'boundary':r['boundary'],'upper':r['whole_frequency_loop_upper'],
            'intervals':r['middle_frequency_interval_count']} for r in results['slow_feedback']],
        'crossing_candidates':[{'boundary':r['boundary'],'candidates':r['candidates']}
            for r in results['crossing_candidates']]},indent=2,allow_nan=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('TRANSIENT_RESULTS.json'))
    args=parser.parse_args()
    run(args.output)
