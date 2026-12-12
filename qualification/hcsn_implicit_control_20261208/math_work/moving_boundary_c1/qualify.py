"""Qualify the declared compact centred law, without training a network."""
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

from law import Contract,Law,cubic_basis


HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


QVI=load('_centred_qvi',HERE.parent/'new_free_boundary'/'model.py')
ORACLE=load('_centred_brownian_oracle',HERE.parent/'moving_boundary'/'analytic_oracle.py')


def main():
    output=HERE/'RESULTS.json'
    if output.exists():raise FileExistsError('Keep previous results; move explicitly before a new run')
    start=time.perf_counter()
    p=Contract()
    qvi_contract=QVI.Contract(drift=p.drift,volatility=p.volatility,discount=.5,reward_slope=1,
                              reset_cost=.2,reset_level=p.reset_level,delay=p.delay)
    base=QVI.Solution(qvi_contract)
    b_low,b_high=-.45,-.05
    boundaries=[b_low,-.25,b_high]
    costs=[]
    for b in boundaries:
        cost=base.cost_for_boundary(b)
        actual=QVI.Solution(replace(qvi_contract,reset_cost=cost))
        costs.append({'boundary':b,'compiled_cost':cost,'recovered_boundary':actual.boundary,
                      'boundary_recovery_error':abs(actual.boundary-b),
                      'gap':p.reset_level-b,'cost_boundary_derivative':1/actual.boundary_cost_derivative})
    D=.5*p.volatility**2
    wall_speed=1.5*(b_high-b_low)
    max_drift=abs(p.drift)+wall_speed
    domain={'mu':p.drift,'sigma':p.volatility,'D':D,'discount':.5,'reward_slope':1.,
            'reset_level':p.reset_level,'delay':p.delay,'boundary_interval':[b_low,b_high],
            'maximum_wall_speed':wall_speed,'maximum_absolute_coordinate_drift':max_drift,
            'reset_gap_interval':[p.reset_level-b_high,p.reset_level-b_low],
            'cost_interval':[costs[-1]['compiled_cost'],costs[0]['compiled_cost']],
            'h':.05,'L':2.,'dt':.0125,'age_cells':8,
            'peclet_bound':max_drift*.05/D,
            'minimum_centered_rate':D/.05**2-max_drift/(2*.05),
            'maximum_cfl':.0125*(3*D/.05**2+max_drift/(2*.05)),
            'endpoint_cost_derivative_proof':'c_b=-(q/r)*(1-delta*exp(-kappa*(a-b)))<0 on the whole interval'}
    spline=[]
    probe=Law(p,lambda t:-.25,lambda t:0.)
    for gap in [.25,.275,.325,.4,.425,.575,.65]:
        w,dw,ddw=probe.reset_weights(gap)
        errors=[]
        for step in [1e-5,1e-6]:
            plus=probe.reset_weights(gap+step)[0]
            minus=probe.reset_weights(gap-step)[0]
            errors.append({'step':step,'first_derivative_max_error':float(np.max(np.abs((plus-minus)/(2*step)-dw)))})
        spline.append({'gap':gap,'mass_error':abs(float(w.sum())-1),
                       'first_moment_error':abs(float(w@probe.y)-gap),'minimum_weight':float(w.min()),
                       'derivative_mass_error':abs(float(dw.sum())),
                       'second_derivative_mass_error':abs(float(ddw.sum())),'finite_differences':errors})
    early=[]
    renewal=[]
    for h,M in [(.05,8),(.025,32),(.0125,128)]:
        b=-.25
        law=Law(p,lambda t,b=b:b,lambda t:0.,spacing=h,age_cells=M)
        first_gap=.15
        law.initialize_active_atom(b+first_gap)
        run=law.advance(.075)
        edges=np.arange(len(law.active)+1)*h
        exact=ORACLE.killed_cell_mass(.075,edges,first_gap,p.drift,p.volatility)
        hit=ORACLE.hit_cdf(.075,first_gap,p.drift,p.volatility)
        early.append({**run,'exact_hit_probability':hit,
                      'hit_error':abs(run['refractory_mass']-hit),
                      'active_density_cell_l1_error':float(np.abs(law.active-exact).sum())})
        for b in boundaries:
            law=Law(p,lambda t,b=b:b,lambda t:0.,spacing=h,age_cells=M)
            law.initialize_active_atom(b+first_gap)
            run=law.advance(2.)
            reset_gap=p.reset_level-b
            events=ORACLE.cumulative_events(2.,first_gap,reset_gap,p.drift,p.volatility,p.delay)
            age=ORACLE.refractory_probability(2.,first_gap,reset_gap,p.drift,p.volatility,p.delay)
            renewal.append({'boundary':b,**run,'exact_cumulative_events':events,
                            'exact_refractory_mass':age,
                            'cumulative_events_error':abs(run['expected_cumulative_events']-events),
                            'refractory_mass_error':abs(run['refractory_mass']-age)})
    extreme=[]
    for speed in [-.6,.6]:
        law=Law(p,lambda t,s=speed:-.25+s*t,lambda t,s=speed:s)
        law.initialize_active_atom(.15)
        law.active*=.7
        law.refractory[:]=.3/len(law.age)
        extreme.append({'wall_speed':speed,**law.advance(law.dt)})
    rejected={}
    for name,velocity,M,b in [('peclet',3.,8,-.25),('cfl',0.,1,-.25),('reset_support',0.,8,.15)]:
        try:
            law=Law(p,lambda t,b=b:b,lambda t,v=velocity:v,age_cells=M)
            law.active[len(law.active)//2]=1.
            law.step()
        except ValueError:rejected[name]=True
    runs=early+renewal+extreme
    max_mass=max(x['maximum_mass_error'] for x in runs)
    max_escape=max(x['escaped_mass'] for x in runs)
    min_mass=min(x['minimum_cell_mass'] for x in runs)
    gates={'positive_cost_domain':domain['cost_interval'][0]>0,
           'centered_rate_domain':domain['minimum_centered_rate']>0,
           'cfl_domain':domain['maximum_cfl']<1,
           'cubic_support_domain':domain['reset_gap_interval'][0]>.1 and domain['reset_gap_interval'][1]<1.9,
           'mass_conservation':max_mass<1e-11,'right_escape_small':max_escape<1e-7,'nonnegative_mass':min_mass>=-2e-16,
           'spline_partition_unity':max(x['mass_error'] for x in spline)<2e-14,
           'spline_first_moment':max(x['first_moment_error'] for x in spline)<2e-14,
           'spline_derivative':max(x['finite_differences'][-1]['first_derivative_max_error'] for x in spline)<2e-7,
           'early_density_refines':early[-1]['active_density_cell_l1_error']<early[0]['active_density_cell_l1_error'],
           'early_hit_refines':early[-1]['hit_error']<early[0]['hit_error'],
           'refusals':len(rejected)==3 and all(rejected.values())}
    for b in boundaries:
        series=[x for x in renewal if x['boundary']==b]
        gates[f'events_refine_b_{b}']=series[-1]['cumulative_events_error']<series[0]['cumulative_events_error']
        gates[f'age_refine_b_{b}']=series[-1]['refractory_mass_error']<series[0]['refractory_mass_error']
    gates={k:bool(v) for k,v in gates.items()}
    sources=[HERE/'law.py',HERE/'qualify.py',HERE/'PROTOCOL.md',
             HERE.parent/'new_free_boundary'/'model.py',HERE.parent/'moving_boundary'/'analytic_oracle.py']
    result={'domain':domain,'qvi_recovery':costs,'spline':spline,'early_killed':early,
            'constant_wall_renewal':renewal,'extreme_wall_speed_step':extreme,'refusals':rejected,
            'gates':gates,'summary':{'maximum_mass_error':max_mass,'maximum_escape':max_escape,
                                   'minimum_cell_mass':min_mass,'all_gates':all(gates.values())},
            'wall_seconds':time.perf_counter()-start,
            'environment':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},
            'source_sha256':{str(x.relative_to(ROOT)):hashlib.sha256(x.read_bytes()).hexdigest() for x in sources}}
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'domain':domain,'summary':result['summary'],'gates':gates,
                      'fine_early':early[-1],'fine_renewal':renewal[-3:],'wall_seconds':result['wall_seconds']},indent=2))
    if not all(gates.values()):raise AssertionError('Qualification failure retained')


if __name__=='__main__':main()
