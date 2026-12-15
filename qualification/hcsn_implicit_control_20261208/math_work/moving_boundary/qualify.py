"""Independent analytic checks of moving-boundary probability evolution."""
from dataclasses import asdict,replace
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

from law import Contract,Law,age_cells_for_cfl
import analytic_oracle as oracle


HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


QVI=load('_moving_qvi',HERE.parent/'new_free_boundary'/'model.py')
RISK=load('_moving_risk',ROOT/'weight_work'/'smooth_risk'/'model.py')


def make(contract,b,bdot,h,max_speed,initial):
    law=Law(contract,b,bdot,length=12.,spacing=h,
            age_cells=age_cells_for_cfl(contract,h,max_speed))
    law.initialize_active_atom(initial)
    return law


def moment_check(law):
    """Test the same-generator weak balances for the declared frozen fields."""
    t=law.time
    b,bdot=float(law.wall(t)),float(law.wall_velocity(t))
    p=law.contract
    base=QVI.Solution(QVI.Contract(drift=p.drift,volatility=p.volatility,
                                  discount=.3,reward_slope=1.,reset_cost=.2,
                                  reset_level=p.reset_level,delay=p.delay))
    cost=base.cost_for_boundary(b)
    qvi=QVI.Solution(replace(base.contract,reset_cost=cost))
    risk=RISK.SmoothRisk(RISK.Contract(drift=p.drift,volatility=p.volatility,
                                     discount=.3,boundary=b,reset_level=p.reset_level,delay=p.delay))
    r,q=.3,1.
    x=b+law.y
    remaining=p.delay-law.age
    wait=np.exp(-r*remaining)
    u,ua=qvi.evaluate(x),qvi.evaluate(p.reset_level)
    rr,rra=risk.evaluate(x),risk.evaluate(p.reset_level)
    ca=u['continuation_advantage']
    cr=wait*ua['value']-qvi.intervention_value
    ra=rr['risk_plus_events']
    re=wait*rra['risk_plus_events']
    c_b_active=-u['value_state_derivative']
    c_b_age=q/r*(wait*risk.reset_hit-1.)
    r_b_active=rr['derivatives']['boundary']
    r_b_age=wait*rra['derivatives']['boundary']
    c_t_active=bdot*(c_b_active+u['value_state_derivative'])
    c_t_age=bdot*c_b_age
    r_t_active=bdot*(r_b_active+rr['state_derivative'])
    r_t_age=bdot*r_b_age
    deriv=law.derivative(t)
    m,age=law.active,law.refractory
    mc=float(ca@m+cr@age)
    mr=float(ra@m+re@age)
    c_lhs=float(ca@deriv['active']+cr@deriv['refractory']+c_t_active@m+c_t_age@age)
    r_lhs=float(ra@deriv['active']+re@deriv['refractory']+r_t_active@m+r_t_age@age)
    c_rhs=float(r*mc-q*(x@m)+r*qvi.intervention_value*(m.sum()+age.sum())
                +cost*deriv['events']+bdot*(c_b_active@m+c_b_age@age))
    r_rhs=float(r*mr-rr['running_risk_source']@m-deriv['events']
                +bdot*(r_b_active@m+r_b_age@age))
    return {'time':t,'boundary':b,'wall_velocity':bdot,'compiled_positive_cost':cost,
            'boundary_recovery_error':abs(qvi.boundary-b),'call_observation':mc,'risk_observation':mr,
            'event_rate':float(deriv['events']),'blocked_release_rate':float(deriv['blocked_release']),
            'call_semidiscrete_derivative':c_lhs,'call_continuum_balance':c_rhs,
            'call_balance_defect':abs(c_lhs-c_rhs),
            'risk_semidiscrete_derivative':r_lhs,'risk_continuum_balance':r_rhs,
            'risk_balance_defect':abs(r_lhs-r_rhs)}


def main():
    output=HERE/'RESULTS.json'
    if output.exists():raise FileExistsError('Retain previous results; move them explicitly before rerunning')
    start=time.perf_counter()
    p=Contract()
    early=[]
    renewal=[]
    moving=[]
    rejected={}
    for h in [.1,.05,.025,.0125]:
        for speed in [0.,.25]:
            b=lambda t,s=speed:s*t
            velocity=lambda t,s=speed:s
            law=make(p,b,velocity,h,abs(speed),p.reset_level)
            summary=law.advance(.4)
            edges=np.arange(len(law.active)+1)*h
            truth=oracle.killed_cell_mass(.4,edges,p.reset_level,p.drift-speed,p.volatility)
            hit=oracle.hit_cdf(.4,p.reset_level,p.drift-speed,p.volatility)
            result={'speed':speed,**summary,'analytic_hit_probability':hit,
                    'active_density_cell_l1_error':float(np.abs(law.active-truth).sum()),
                    'hit_probability_error':abs(summary['refractory_mass']-hit)}
            if speed:
                wrong=make(p,b,velocity,h,abs(speed),p.reset_level)
                bad=wrong.advance(.4,omit_wall_velocity=True)
                result['omitted_wall_velocity_negative_control']={
                    'active_density_cell_l1_error':float(np.abs(wrong.active-truth).sum()),
                    'hit_probability_error':abs(bad['refractory_mass']-hit)}
            early.append(result)
        law=make(p,lambda t:0.,lambda t:0.,h,0.,p.reset_level)
        summary=law.advance(6.)
        event_truth=oracle.cumulative_events(6.,p.reset_level,p.reset_level,p.drift,p.volatility,p.delay)
        age_truth=oracle.refractory_probability(6.,p.reset_level,p.reset_level,p.drift,p.volatility,p.delay)
        renewal.append({**summary,'analytic_cumulative_events':event_truth,
                        'analytic_refractory_probability':age_truth,
                        'cumulative_events_error':abs(summary['expected_cumulative_events']-event_truth),
                        'refractory_mass_error':abs(summary['refractory_mass']-age_truth),
                        'moments':moment_check(law)})
        b=lambda t:.1*math.sin(2*math.pi*t/3)
        velocity=lambda t:.1*2*math.pi/3*math.cos(2*math.pi*t/3)
        law=make(p,b,velocity,h,.1*2*math.pi/3,p.reset_level)
        summary=law.advance(3.)
        moving.append({'case':'positive_reset_gap',**summary,'moments':moment_check(law)})
        p_cross=replace(p,reset_level=-2.)
        b=lambda t:-2.05+.15*math.sin(math.pi*t)
        velocity=lambda t:.15*math.pi*math.cos(math.pi*t)
        law=make(p_cross,b,velocity,h,.15*math.pi,-1.7)
        summary=law.advance(3.)
        moving.append({'case':'reset_crosses_wall',**summary,'moments':moment_check(law)})
    try:
        Contract(delay=0.)
    except ValueError:rejected['zero_delay']=True
    try:
        law=Law(p,lambda t:0.,lambda t:0.,length=8,spacing=.025,age_cells=1)
        law.initialize_active_atom(p.reset_level)
        law.step()
    except ValueError:rejected['positivity_cfl_violation']=True
    all_cases=early+renewal+moving
    max_mass=max(case['maximum_mass_error'] for case in all_cases)
    max_escape=max(case['escaped_mass'] for case in all_cases)
    min_mass=min(case['minimum_cell_mass'] for case in all_cases)
    gates={'mass_conservation':max_mass<1e-11,'right_truncation_small':max_escape<1e-10,
           'nonnegative_mass':min_mass>=-2e-16,'refusals':len(rejected)==2 and all(rejected.values())}
    for speed in [0.,.25]:
        series=[case for case in early if case['speed']==speed]
        gates[f'early_density_refines_speed_{speed}']=series[-1]['active_density_cell_l1_error']<series[0]['active_density_cell_l1_error']
        gates[f'early_hit_refines_speed_{speed}']=series[-1]['hit_probability_error']<series[0]['hit_probability_error']
    gates['renewal_event_refinement']=renewal[-1]['cumulative_events_error']<renewal[0]['cumulative_events_error']
    gates['renewal_age_refinement']=renewal[-1]['refractory_mass_error']<renewal[0]['refractory_mass_error']
    for name in ['positive_reset_gap','reset_crosses_wall']:
        series=[case for case in moving if case['case']==name]
        for channel in ['call','risk']:
            gates[f'{name}_{channel}_moment_refinement']=series[-1]['moments'][f'{channel}_balance_defect']<series[0]['moments'][f'{channel}_balance_defect']
    negative=[case for case in early if case['speed']==.25][-1]
    gates['missing_wall_velocity_detected']=negative['omitted_wall_velocity_negative_control']['active_density_cell_l1_error']>5*negative['active_density_cell_l1_error']
    gates['release_into_stop_exercised']=all(case['expected_blocked_release_events']>0 for case in moving if case['case']=='reset_crosses_wall')
    gates={key:bool(value) for key,value in gates.items()}
    sources=[HERE/'law.py',HERE/'analytic_oracle.py',HERE/'qualify.py',HERE/'PROTOCOL.md',
             HERE.parent/'new_free_boundary'/'model.py',ROOT/'weight_work'/'smooth_risk'/'model.py']
    result={'scope':'prescribed C1 wall; one Brownian generator; positive refractory delay; no network optimality claim',
            'contract':asdict(p),'grid_spacings':[.1,.05,.025,.0125],'domain_length':12.,'early_killed_checks':early,
            'constant_wall_renewal':renewal,'moving_wall_laws':moving,'refusals':rejected,'gates':gates,
            'summary':{'maximum_mass_error':max_mass,'maximum_escaped_mass':max_escape,
                       'minimum_cell_mass':min_mass,'all_gates':all(gates.values())},
            'wall_seconds':time.perf_counter()-start,
            'environment':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},
            'source_sha256':{str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}}
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'summary':result['summary'],'gates':gates,'wall_seconds':result['wall_seconds'],
                      'fine_renewal':renewal[-1],'fine_moving':moving[-2:],
                      'fine_linear_wall':negative},indent=2))
    if not all(gates.values()):raise AssertionError('Qualification gate failure retained in results')


if __name__=='__main__':main()
