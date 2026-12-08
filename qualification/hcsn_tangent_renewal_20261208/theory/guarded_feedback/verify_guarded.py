"""Small independent checks for the guarded controller and inherited spectrum.

No training, no Monte Carlo and no rerun of the sealed spectral experiments.
"""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import sys

sys.dont_write_bytecode=True

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from guarded_controller import (Guard,coordinate,exact_count_jump,finite_horizon_bounds,
    implicit_step,least_cascade,state,strict_boundary)


def direct_boundary(q,p):
    # Independently expressed through tanh, only moderate q in these checks.
    return (p.lower+p.upper)/2+(p.upper-p.lower)*math.tanh(q/2)/2


def independent_input_flow(p,q0,horizon,rate):
    """Integrate in PHYSICAL b coordinates, not the implementation's q step."""
    b0=direct_boundary(q0,p)
    def ode(t,y):
        b=y[0]
        m=(b-p.lower)*(p.upper-b)/(p.upper-p.lower)
        return [m*(p.baseline+p.gain*rate(t)-b)/p.time_constant]
    sol=solve_ivp(ode,(0,horizon),[b0],rtol=2e-12,atol=2e-13,dense_output=True)
    if not sol.success:raise RuntimeError(sol.message)
    b=float(sol.y[0,-1])
    return {'boundary':b,'q':math.log((b-p.lower)/(p.upper-b)),
            'solver_steps':len(sol.t)}


def check_given_input():
    p=Guard();q0=coordinate(-1.,p)
    exact=exact_count_jump(q0,.8,p)
    pulses=[]
    for duration in [.1,.001,.000001]:
        rate=.8/duration
        numerical=independent_input_flow(p,q0,duration,lambda t:rate)
        pulses.append({'pulse_duration':duration,'peak_rate':rate,'integrated_count':.8,
            'rate_exceeds_one_over_delay':rate>1/p.delay,
            'q_from_independent_physical_ode':numerical['q'],
            'exact_logit_jump_limit':exact['q'],'q_distance_to_jump_limit':abs(numerical['q']-exact['q'])})
    assert pulses[-1]['q_distance_to_jump_limit']<1e-7
    # A fractional synchronized atom is admissible count input but has no J dt density.
    fast=replace(p,time_constant=.1)
    initial=.7;qfast=coordinate(initial,fast);mass=.1
    jumped=exact_count_jump(qfast,mass,fast)
    naive=initial+state(qfast,fast)['mobility']*fast.gain*mass/fast.time_constant
    assert naive>fast.upper and fast.lower<jumped['boundary_float']<fast.upper
    # Repeated external atoms have cycle-compatible spacing; no stochastic law is claimed.
    horizon=10.;events=[1.,3.,5.,7.,9.];atom=.4
    q=q0;t0=0.;trace=[(0.,q)];count=0.
    for t1 in events+[horizon]:
        sol=solve_ivp(lambda t,z:[(p.baseline-direct_boundary(float(z[0]),p))/p.time_constant],
            (t0,t1),[q],rtol=1e-12,atol=1e-13,t_eval=np.linspace(t0,t1,11))
        if not sol.success:raise RuntimeError(sol.message)
        trace.extend((float(t),float(v)) for t,v in zip(sol.t,sol.y[0]))
        q=float(sol.y[0,-1])
        if t1 in events:
            q=exact_count_jump(q,atom,p)['q'];count+=atom;trace.append((t1,q))
        t0=t1
    bounds=finite_horizon_bounds(q0,horizon,p,total_count=count)
    assert min(x[1] for x in trace)>=bounds['q_lower']-1e-12
    assert max(x[1] for x in trace)<=bounds['q_upper']+1e-12
    return {'scope':'Prescribed nonnegative count inputs; not a self-consistent population simulation.',
        'unbounded_height_fixed_mass_pulses':pulses,
        'atomic_jump_vs_boundary_euler':{'initial_boundary':initial,'atom_mass':mass,
            'tau':fast.time_constant,'exact_jump_boundary':jumped['boundary_float'],
            'naive_boundary_euler_value':naive,'guard_upper':fast.upper},
        'finite_horizon_atomic_input':{'horizon':horizon,'event_times':events,
            'atom_mass':atom,'cycle_spacing':2.,'delay':p.delay,'total_count':count,
            'bounds':bounds,'minimum_observed_q':min(x[1] for x in trace),
            'maximum_observed_q':max(x[1] for x in trace),'trace':trace}}


def check_implicit_step():
    p=replace(Guard(),time_constant=2.);q0=coordinate(-1.,p)
    h=.35;dc=.16;out=implicit_step(q0,h,dc,p);eps=1e-6
    checks=[]
    variants=[('q0','q_initial_derivative'),('count','count_increment_derivative'),
              ('baseline','baseline_derivative'),('gain','gain_derivative'),
              ('time_constant','time_constant_derivative')]
    for key,field in variants:
        def evaluate(sign):
            if key=='q0':return implicit_step(q0+sign*eps,h,dc,p)['q']
            if key=='count':return implicit_step(q0,h,dc+sign*eps,p)['q']
            return implicit_step(q0,h,dc,replace(p,**{key:getattr(p,key)+sign*eps}))['q']
        fd=(evaluate(1)-evaluate(-1))/(2*eps)
        checks.append({'input':key,'analytic':out[field],'finite_difference':fd,
                       'absolute_error':abs(fd-out[field])})
    assert max(x['absolute_error'] for x in checks)<2e-8
    T=3.;rate=lambda t:.3+.1*math.sin(t)
    reference=independent_input_flow(p,q0,T,rate);levels=[]
    for steps in [16,32,64,128]:
        q=q0;dt=T/steps
        for k in range(steps):
            start=k*dt;increment=.3*dt+.1*(math.cos(start)-math.cos(start+dt))
            q=implicit_step(q,dt,increment,p)['q']
        levels.append({'steps':steps,'step_size':dt,'q':q,
            'q_error_against_independent_physical_ode':abs(q-reference['q'])})
    ratios=[levels[i]['q_error_against_independent_physical_ode']/
            levels[i+1]['q_error_against_independent_physical_ode'] for i in range(len(levels)-1)]
    assert all(1.7<r<2.3 for r in ratios)
    return {'one_step_derivatives':checks,'one_step_residual':out['residual'],
        'given_count_derivative_scope':out['derivative_scope'],
        'first_order_convergence':{'reference':reference,'levels':levels,'error_ratios':ratios}}


def brute_fixed_sets(q,guards,y,pop,W,active):
    """Enumerate all subsets, using direct tanh boundary and scalar sums."""
    sizes=[sum(int(j==i) for j in pop) for i in range(len(guards))]
    fixed=[]
    for bits in itertools.product([False,True],repeat=len(y)):
        if any(bit and not allowed for bit,allowed in zip(bits,active)):continue
        count=[sum(int(bits[k] and pop[k]==j) for k in range(len(y)))/sizes[j]
               for j in range(len(guards))]
        qnew=[q[i]+sum(float(W[i][j])*count[j] for j in range(len(guards)))/guards[i].time_constant
              for i in range(len(guards))]
        bnew=[direct_boundary(qnew[i],guards[i]) for i in range(len(guards))]
        predicted=[bool(active[k] and y[k]<=bnew[pop[k]]) for k in range(len(y))]
        if predicted==list(bits):fixed.append([k for k,bit in enumerate(bits) if bit])
    return fixed


def check_cascades():
    p=Guard(lower=-1.,upper=1.,reset=1.5,reflection=2.,delay=.4,
            time_constant=1.,baseline=0.,gain=1.5)
    cases=[([0.],[p],[0.,.4,.4],[0,0,0],[[1.5]],[True]*3),
           ([0.],[p],[0.,.4,.4],[0,0,0],[[6.]],[True]*3),
           ([0.,-.2],[p,p],[0.,.4,.4,-.2,.15,.8],[0,0,0,1,1,1],
            [[1.5,.2],[.1,1.4]],[True,True,False,True,True,True])]
    rows=[]
    for q,guards,y,pop,W,active in cases:
        got=least_cascade(q,guards,y,pop,W,active)
        all_fixed=brute_fixed_sets(q,guards,y,pop,W,active)
        chosen=set(got['selected'])
        assert all_fixed and list(sorted(chosen)) in all_fixed
        assert all(chosen.issubset(set(s)) for s in all_fixed)
        assert got['iterations']<=len(y)+1
        assert all(active[k] for k in chosen)
        rows.append({'q_before':q,'positions':y,'population':pop,'weights':W,
            'active':active,'all_fixed_sets_independent_enumeration':all_fixed,
            'least_cascade':got})
    assert rows[0]['all_fixed_sets_independent_enumeration']==[[0],[0,1,2]]
    # Exact rational schedule for the count bound, not a stochastic experiment.
    delay=F(351,200);spacing=delay+F(1,4);first=F(1,5);T=F(10)
    times=[];t=first
    while t<=T:times.append(t);t+=spacing
    assert all(times[k+1]-times[k]>=delay for k in range(len(times)-1))
    assert F(len(times))<=1+T/delay
    return {'scope':'Instantaneous finite-particle cascade primitive and independent exhaustive subset check; no mean-field limit claim.',
        'cases':rows,'multiple_fixed_sets_require_the_declared_least_rule':True,
        'cycle_count_arithmetic':{'delay':str(delay),'event_times':[str(t) for t in times],
            'count':len(times),'horizon':str(T),'bound_exact':str(1+T/delay)}}


def inherited_network_certificate(base):
    old=base.parent/'regenerative';manifest_path=old/'TRANSIENT_MANIFEST.json'
    manifest=json.loads(manifest_path.read_text())
    for name,metadata in manifest['files'].items():
        assert hashlib.sha256((old/name).read_bytes()).hexdigest()==metadata['sha256'],name
    inherited=manifest['verification']['tau50_whole_frequency_bounds_exact_conservative']
    bounds=[F(inherited['boundary_minus_one']),F(inherited['boundary_one_half'])]
    selfgain=F(45,8);cross=F(1,10);W=[[selfgain,cross],[cross,selfgain]]
    target=[F(-1),F(1,2)];rates=[F(4,15),F(8,15)];ell=F(-2);upper=F(4,5);tau=F(50)
    baseline=[target[i]-sum(W[i][j]*rates[j] for j in range(2)) for i in range(2)]
    assert baseline==[F(-383,150),F(-379,150)]
    mobility=[(b-ell)*(upper-b)/(upper-ell) for b in target]
    effective=[tau/m for m in mobility]
    assert all(t>=50 for t in effective)
    rowbounds=[bounds[i]*sum(abs(w) for w in W[i])/selfgain for i in range(2)]
    assert max(rowbounds)==F(11923801,12500000) and max(rowbounds)<1
    # Read-only reuse of the sealed response; do not rerun old spectral experiments.
    sys.path.insert(0,str(old))
    from transient_response import Population,susceptibility
    s=.2+1.1j
    chis=np.array([susceptibility(s,Population(boundary=float(b))) for b in target])
    den=np.array([1+float(t)*s for t in effective]);matrix=np.array(W,dtype=float)
    Lj=np.diag(chis/den)@matrix
    Lb=np.diag(1/den)@matrix@np.diag(chis)
    determinant_error=abs(np.linalg.det(np.eye(2)-Lj)-np.linalg.det(np.eye(2)-Lb))
    beta=np.array([.3+.2j,-.1+.4j]);flux=chis*beta
    direct_controller=den*beta-matrix@flux
    flux_residual=flux-Lj@flux
    row_index_error=float(np.max(np.abs(flux_residual-(chis/den)*direct_controller)))
    assert determinant_error<1e-12 and row_index_error<1e-12
    # Separate direct-boundary feedforward example, with self rate coupling only.
    B=[[F(0),F(0)],[cross,F(0)]]
    baseline_dag=[target[i]-sum(B[i][j]*target[j] for j in range(2))-selfgain*rates[i] for i in range(2)]
    assert baseline_dag==[F(-5,2),F(-12,5)]
    C=np.diag(den-float(selfgain)*chis)-np.array(B,dtype=float)
    triangular_error=abs(np.linalg.det(C)-np.prod(den-float(selfgain)*chis))
    assert triangular_error<1e-10
    return {'scope':'Selected normalized steady operating points only; no arbitrary-network or nonlinear stability claim.',
        'sealed_manifest_sha256':hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        'all_sealed_file_hashes_verified_without_modification':True,
        'target_boundary_exact':[str(x) for x in target],'rate_exact':[str(x) for x in rates],
        'mobility_exact':[str(x) for x in mobility],'effective_time_exact':[str(x) for x in effective],
        'guard_mobility_global_upper_exact':str((upper-ell)/4),
        'global_sufficient_controller_time_for_effective_50':str(50*(upper-ell)/4),
        'specific_outer_branch_sufficient_time':str(50*max(mobility)),
        'cross_rate_network':{'W_exact':[[str(v) for v in row] for row in W],
            'baseline_exact':[str(x) for x in baseline],
            'inherited_individual_loop_bounds_exact':[str(x) for x in bounds],
            'network_row_bounds_exact':[str(x) for x in rowbounds],
            'network_loop_bound':float(max(rowbounds)),
            'AB_BA_determinant_error':float(determinant_error),'flux_row_index_residual_error':row_index_error},
        'direct_boundary_dag':{'B_exact':[[str(x) for x in row] for row in B],
            'self_rate_gain_exact':str(selfgain),'baseline_exact':[str(x) for x in baseline_dag],
            'triangular_determinant_error':float(triangular_error),
            'DC_inverse_exact':[['5','0'],['5/2','5']],
            'scope':'Strictly lower triangular B and diagonal W; finite feedforward gains do not move local characteristic roots but can amplify response.'},
        'single_branch_DC_baseline_derivative_exact':'5',
        'controller_slowing_changes_DC_derivative':False}


def run(output):
    base=Path(__file__).resolve().parent;p=Guard()
    roundtrips=[]
    for b in [-1.9,-1.,0.,.5,.79]:
        q=coordinate(b,p);back=strict_boundary(q,p)
        roundtrips.append({'boundary':b,'q':q,'inverse_error':abs(back-b)})
    assert max(x['inverse_error'] for x in roundtrips)<1e-14
    saturation=state(1000.,p)
    assert saturation['boundary_rounded_to_endpoint'] and np.isfinite(saturation['log_upper_gap'])
    try:strict_boundary(1000.,p)
    except ArithmeticError as exc:saturation['strict_coordinate_rejected']=str(exc)
    else:raise AssertionError('Extreme q must not be advertised as a strict binary64 boundary.')
    report={'scope':'Guarded given-count controller, finite-particle cascade primitive and inherited local network spectrum. No coupled infinite-population global existence theorem.',
        'coordinate_roundtrips':roundtrips,'floating_point_saturation_is_explicit':saturation,
        'given_inputs':check_given_input(),'implicit_steps':check_implicit_step(),
        'finite_particle_cascades':check_cascades(),'network':inherited_network_certificate(base),
        'environment':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},
        'source_hashes':{name:hashlib.sha256((base/name).read_bytes()).hexdigest()
            for name in ['README.md','guarded_controller.py','verify_guarded.py']}}
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'output':str(output),'maximum_step_gradient_error':max(x['absolute_error'] for x in report['implicit_steps']['one_step_derivatives']),
        'convergence_error_ratios':report['implicit_steps']['first_order_convergence']['error_ratios'],
        'network_loop_bound':report['network']['cross_rate_network']['network_loop_bound'],
        'cascade_case_count':len(report['finite_particle_cascades']['cases']),
        'old_sealed_files_unchanged':True},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('RESULTS.json'))
    run(parser.parse_args().output)
