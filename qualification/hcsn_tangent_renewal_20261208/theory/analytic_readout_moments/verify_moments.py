"""One frozen check of analytic value/risk and conditional observable moments."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.integrate import solve_bvp

from analytic_moments import (Parameters, channels, geometry, propagate_moments,
                              readouts, reward, stationary_moments)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'transmission_delayed_guard'))
from reflected_volterra import Parameters as FluxParameters, solve_prescribed_boundary
sys.path.insert(0, str(HERE.parent/'population_operator'))
import finite_volume as fv


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def boundary(t, duration):
    return -.7+.12*np.sin(2*np.pi*np.asarray(t)/duration)+.05*np.asarray(t)


def boundary_speed(t, duration):
    return .12*2*np.pi/duration*np.cos(2*np.pi*np.asarray(t)/duration)+.05


def bvp_checks(b, p, plan):
    mesh = np.linspace(0, 1, 129)
    sampled_y = np.linspace(b, p.upper, 257)
    exact = channels(sampled_y, b, p)
    K = float(exact['cost'])
    guess_b = b+plan['boundary_initial_guess_shift']
    left_y = guess_b+(p.reset-guess_b)*mesh
    right_y = p.reset+(p.upper-p.reset)*mesh
    left, right = channels(left_y, guess_b, p), channels(right_y, guess_b, p)
    guess = np.vstack([left['value'], left['value_y'], right['value'], right['value_y']])

    def ode(x, u, parameters):
        current_b = parameters[0]
        zl, zr = p.reset-current_b, p.upper-p.reset
        yl, yr = current_b+zl*x, p.reset+zr*x
        return np.vstack([zl*u[1], zl*(p.discount*u[0]-reward(yl, p))/p.diffusion,
                          zr*u[3], zr*(p.discount*u[2]-reward(yr, p))/p.diffusion])

    def bc(left_endpoint, right_endpoint, parameters):
        return np.asarray([left_endpoint[1], right_endpoint[3],
                           right_endpoint[0]-left_endpoint[2],
                           right_endpoint[1]-left_endpoint[3],
                           left_endpoint[0]+K-p.survival_discount*left_endpoint[2]])

    solution = solve_bvp(ode, bc, mesh, guess, p=[guess_b],
                         tol=plan['bvp_tolerance'], max_nodes=20000)
    found = float(solution.p[0])
    coordinates_left = (sampled_y[sampled_y <= p.reset]-found)/(p.reset-found)
    coordinates_right = (sampled_y[sampled_y > p.reset]-p.reset)/(p.upper-p.reset)
    reconstructed = np.concatenate([solution.sol(coordinates_left)[0], solution.sol(coordinates_right)[2]])
    Z = p.upper-b
    risk = solve_bvp(lambda x, h: np.vstack([Z*h[1], Z*p.discount/p.diffusion*h[0]]),
                     lambda first, last: np.asarray([first[0]-1, last[1]]),
                     mesh, np.vstack([np.ones_like(mesh), np.zeros_like(mesh)]),
                     tol=plan['bvp_tolerance'], max_nodes=20000)
    yy = np.linspace(b+.05*(p.reset-b), p.upper, 81)
    step = plan['cost_difference_step']
    plus, minus = channels(yy, b+step, p), channels(yy, b-step, p)
    numerical = (plus['value']-minus['value'])/(plus['cost']-minus['cost'])
    return {'boundary': b, 'positive_cost': K > 0, 'cost': K,
            'cost_derivative': float(exact['cost_b']),
            'minimum_interior_call': float(exact['call'][1:].min()),
            'minimum_interior_value_derivative': float(exact['value_y'][1:-1].min()),
            'generator_residual': float(np.max(np.abs(p.diffusion*exact['value_yy']
                                                     -p.discount*exact['value']+reward(sampled_y,p)))),
            'smooth_fit_error': abs(float(exact['value_y'][0])),
            'upper_reflection_error': abs(float(exact['value_y'][-1])),
            'value_matching_error': abs(float(exact['boundary_value']+K-p.survival_discount*exact['reset_value'])),
            'unknown_boundary_bvp_success': bool(solution.success),
            'unknown_boundary_bvp_nodes': int(solution.x.size),
            'recovered_boundary': found, 'boundary_error': abs(found-b),
            'maximum_value_bvp_error': float(np.max(np.abs(reconstructed-exact['value']))),
            'risk_bvp_success': bool(risk.success),
            'maximum_risk_bvp_error': float(np.max(np.abs(risk.sol((sampled_y-b)/Z)[0]-exact['hitting']))),
            'cost_envelope_fd_error': float(np.max(np.abs(numerical+channels(yy,b,p)['renewal'])))}


def numerical_moments(state, grid, p):
    b = float(fv.boundary_from_coordinate(state.coordinate, grid)[0][0])
    y = b+(p.upper-b)*(np.arange(grid.cells)+.5)/grid.cells
    mass = state.active[0]
    age_left = np.arange(grid.delay_steps)*grid.dt
    age_weight = (p.survival_discount*np.exp(p.discount*age_left)
                  *np.expm1(p.discount*grid.dt)/(p.discount*grid.dt))
    return np.asarray([mass.sum(), np.dot(mass,np.cosh(p.reward_frequency*(p.upper-y))),
                       np.dot(mass,np.cosh(p.k*(p.upper-y))),
                       np.dot(state.refractory[0],age_weight)])


def finite_volume(cells, bins, p, duration):
    grid = fv.Grid(cells=cells, delay_steps=bins, dt=p.refractory/bins,
                   upper=p.upper, reset=p.reset, lower_guard=p.lower, upper_guard=.8)
    b0 = -.7
    exact_initial, rate = stationary_moments(b0,p)
    distance = (p.upper-b0)*np.linspace(0,1,cells+1)
    gap = p.reset-b0
    primitive = np.where(distance <= gap, .5*distance**2, gap*distance-.5*gap**2)
    active = rate/p.diffusion*np.diff(primitive)
    state = fv.State(active[None,:],np.full((1,bins),rate*grid.dt),
                     fv.coordinate_from_boundary(np.asarray([b0]),grid))
    parameters = fv.Parameters(np.asarray([p.diffusion]),np.ones(1),np.zeros(1),np.zeros((1,1)))
    count = int(round(duration/grid.dt))
    if count*grid.dt != duration and abs(count*grid.dt-duration)>1e-14:
        raise ValueError('Duration must align with the fixed mesh.')
    times = np.linspace(0,duration,count+1)
    moments = np.empty((count+1,4));moments[0] = numerical_moments(state,grid,p)
    flux = np.empty(count+1);flux[0]=rate
    maximum_mass = abs(float(state.mass()[0])-1)
    minimum_mass = min(float(state.active.min()),float(state.refractory.min()))
    boundary_error=0.;source_error=0.
    for n in range(count):
        old_b,_=fv.boundary_from_coordinate(state.coordinate,grid)
        target = np.asarray([boundary(times[n+1],duration)])
        target_q=fv.coordinate_from_boundary(target,grid)
        forcing=(target_q-state.coordinate)/grid.dt+old_b
        source_error=max(source_error,abs(float(state.refractory[0,-1]/grid.dt)-rate))
        state,emitted,_=fv.step(state,parameters,grid,forcing)
        current_b,_=fv.boundary_from_coordinate(state.coordinate,grid)
        moments[n+1]=numerical_moments(state,grid,p)
        flux[n+1]=float(fv.instantaneous_flux(state,parameters,grid)[0])
        maximum_mass=max(maximum_mass,abs(float(state.mass()[0])-1))
        minimum_mass=min(minimum_mass,float(state.active.min()),float(state.refractory.min()))
        boundary_error=max(boundary_error,float(np.max(np.abs(current_b-target))))
    return {'cells':cells,'refractory_bins':bins,'time_steps':count,'dt':grid.dt,
            'times':times,'moments':moments,'flux':flux,
            'readouts':readouts(moments,boundary(times,duration),p),
            'maximum_mass_drift':maximum_mass,'minimum_mass':minimum_mass,
            'maximum_boundary_error':boundary_error,'maximum_source_error':source_error,
            'initial_moment_quadrature_error':float(np.max(np.abs(moments[0]-exact_initial)))}


def serial(value):
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,dict):return {k:serial(v) for k,v in value.items()}
    if isinstance(value,list):return [serial(v) for v in value]
    if isinstance(value,np.generic):return value.item()
    return value


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError('Use a fresh output, preserving all previous results.')
    start_cpu,start_wall=time.process_time(),time.perf_counter()
    plan=json.loads((HERE/'PROTOCOL.json').read_text());p=Parameters(**plan['parameters']);p.validate()
    static=[bvp_checks(b,p,plan) for b in plan['static_boundaries']]
    initial,rate=stationary_moments(-.7,p);duration=p.refractory/2
    fp=FluxParameters(diffusion=p.diffusion,upper=p.upper,reset=p.reset,
                      refractory=p.refractory,initial_boundary=-.7)
    histories=[]
    for steps in plan['volterra_steps']:
        times=np.linspace(0,duration,steps+1)
        solved=solve_prescribed_boundary(times,lambda t:boundary(t,duration),
                                          lambda t:boundary_speed(t,duration),fp)
        moments=propagate_moments(times,solved['boundaries'],solved['flux'],
                                  np.full_like(times,rate),initial,p)
        histories.append({'steps':steps,'times':times,'boundary':solved['boundaries'],
            'flux':solved['flux'],'moments':moments,'readouts':readouts(moments,solved['boundaries'],p),
            'minimum_collocation_diagonal':solved['minimum_collocation_diagonal'],
            'minimum_moment':float(moments.min())})
    finest=histories[-1];comparisons=[]
    names=['active_call','active_hitting','full_renewal']
    for cells,bins in plan['finite_volume_grids']:
        candidate=finite_volume(cells,bins,p,duration);errors={}
        for name in names:
            target=np.interp(candidate['times'],finest['times'],finest['readouts'][name])
            difference=candidate['readouts'][name]-target
            errors[name]={'relative_trajectory_l2':float(np.linalg.norm(difference)/np.linalg.norm(target)),
                          'maximum_absolute':float(np.max(np.abs(difference)))}
        candidate['versus_memoryful_volterra_moment_readout']=errors
        comparisons.append(candidate)
    convergence=[]
    for coarse,fine in zip(histories[:-1],histories[1:]):
        convergence.append({'coarse_steps':coarse['steps'],'fine_steps':fine['steps'],
            'readout_max_differences':{name:float(np.max(np.abs(coarse['readouts'][name]
               -fine['readouts'][name][::2]))) for name in names}})
    limits=plan['numerical_gates'];checks={
        'all_costs_positive_and_continuation_increasing':all(v['positive_cost'] and v['cost_derivative']<0
            and v['minimum_interior_call']>0 and v['minimum_interior_value_derivative']>0 for v in static),
        'generator_and_boundary_conditions':all(max(v['generator_residual'],v['smooth_fit_error'],
            v['upper_reflection_error'],v['value_matching_error'])<=limits['generator_residual_max'] for v in static),
        'unknown_boundary_bvp':all(v['unknown_boundary_bvp_success'] and v['boundary_error']<=limits['boundary_error_max']
            and v['maximum_value_bvp_error']<=limits['value_bvp_error_max'] for v in static),
        'risk_bvp':all(v['risk_bvp_success'] and v['maximum_risk_bvp_error']<=limits['risk_bvp_error_max'] for v in static),
        'cost_envelope_fd':all(v['cost_envelope_fd_error']<=limits['cost_envelope_fd_max'] for v in static),
        'mass_and_nonnegativity':all(v['maximum_mass_drift']<=limits['mass_drift_max'] and v['minimum_mass']>=0
            for v in comparisons) and all(v['minimum_moment']>=0 for v in histories),
        'stationary_count_identity':abs(float(readouts(initial,-.7,p)['full_renewal'])-rate/p.discount)<1e-13}
    for name in names:
        errors=[c['versus_memoryful_volterra_moment_readout'][name]['relative_trajectory_l2'] for c in comparisons]
        checks[name+'_fixed_finest_error_gate']=errors[-1]<=limits['final_relative_'+name+'_error_max']
        checks[name+'_grid_discrepancy_reduces']=errors[-1]<errors[0]
    artifacts={}
    for category,records,identifier in [('volterra',histories,'steps'),('finite_volume',comparisons,'cells')]:
        for record in records:
            target=args.output.with_name(args.output.stem+'.'+category+'_'+str(record[identifier])+'.json')
            if target.exists():raise FileExistsError('Preserve existing semantic result records.')
            target.write_text(json.dumps(serial(record),separators=(',',':'),allow_nan=False)+'\n')
            artifacts[target.name]={'sha256':sha(target),'bytes':target.stat().st_size,
                'role':category,'grid_identifier':record[identifier]}
    sources=[HERE/'PROTOCOL.json',HERE/'THEORY.md',HERE/'analytic_moments.py',Path(__file__),
             HERE.parent/'transmission_delayed_guard/reflected_volterra.py',HERE.parent/'population_operator/finite_volume.py']
    result={'scope':plan['scope'],'all_checks_passed':all(checks.values()),'checks':checks,'static':static,
        'semantic_artifacts':artifacts,'successive_moment_refinement':convergence,
        'independent_density_comparison':[{k:v for k,v in row.items() if k not in
            ['times','moments','flux','readouts']} for row in comparisons],
        'initial_moments':initial,'initial_rate':rate,
        'no_population_closure_claimed':True,'number_of_training_runs':0,'dataset_files_read':0,
        'source_sha256':{str(f.relative_to(HERE.parent)):sha(f) for f in sources},
        'clock':{'process_cpu_seconds':time.process_time()-start_cpu,'wall_seconds':time.perf_counter()-start_wall,
                 'scope':plan['cost_scope']}}
    args.output.write_text(json.dumps(serial(result),indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'all_checks_passed':result['all_checks_passed'],'checks':checks,
        'static_max_boundary_error':max(v['boundary_error'] for v in static),
        'last_readout_errors':comparisons[-1]['versus_memoryful_volterra_moment_readout'],'clock':result['clock']},indent=2))


if __name__=='__main__':main()
