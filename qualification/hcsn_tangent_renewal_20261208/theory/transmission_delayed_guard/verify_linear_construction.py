"""Small independent checks of the reflected moving-boundary construction.

No dataset, model fitting, Monte Carlo, or cloud allocation is used. The
prescribed-boundary Volterra calculation is compared with the existing ALE
finite-volume solver only on a time interval shorter than refractory time,
so its reinjection source is a known constant initial-age release.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.integrate import quad
from scipy.special import erfc

from reflected_volterra import (Parameters, gaussian, slab_bounds,
                               solve_prescribed_boundary, weighted_kernel)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'population_operator'))
from finite_volume import (Grid, Parameters as FVParameters, State,
                           boundary_from_coordinate, coordinate_from_boundary,
                           step as fv_step)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def moving_boundary(time, duration):
    return -.7+.12*np.sin(2*np.pi*np.asarray(time)/duration)+.05*np.asarray(time)


def moving_derivative(time, duration):
    return .12*2*np.pi/duration*np.cos(2*np.pi*np.asarray(time)/duration)+.05


def finite_volume_known_boundary(cells, delay_bins, p, duration):
    grid = Grid(cells=cells, delay_steps=delay_bins, dt=p.refractory/delay_bins,
                upper=p.upper, reset=p.reset)
    grid.validate()
    count = int(round(duration/grid.dt))
    if abs(count*grid.dt-duration) > 1e-14 or not duration < p.refractory:
        raise ValueError('Require an exact time grid shorter than the refractory period.')
    edges = np.linspace(p.initial_boundary, p.upper, cells+1)
    distance = edges-p.initial_boundary
    reset_distance = p.reset-p.initial_boundary
    primitive = np.where(distance <= reset_distance, .5*distance**2,
                         reset_distance*distance-.5*reset_distance**2)
    mass = p.rate*np.diff(primitive)/p.diffusion
    q = coordinate_from_boundary(np.asarray([p.initial_boundary]), grid)
    state = State(mass[None, :], np.full((1, delay_bins), p.rate*grid.dt), q)
    parameters = FVParameters(np.asarray([p.diffusion]), np.ones(1), np.zeros(1),
                              np.zeros((1, 1)))
    times = np.linspace(0, duration, count+1)
    flux = np.empty(count+1); flux[0] = p.rate
    emission = 0.; maximum_mass = abs(float(state.mass()[0])-1)
    minimum_mass = min(float(state.active.min()), float(state.refractory.min()))
    boundary_error = 0.; source_error = 0.
    for i in range(count):
        old_boundary, _ = boundary_from_coordinate(state.coordinate, grid)
        target_boundary = np.asarray([moving_boundary(times[i+1], duration)])
        target_coordinate = coordinate_from_boundary(target_boundary, grid)
        forcing = (target_coordinate-state.coordinate)/grid.dt+old_boundary
        source_error = max(source_error, abs(float(state.refractory[0, -1]/grid.dt)-p.rate))
        state, emitted, _ = fv_step(state, parameters, grid, forcing)
        boundary, _ = boundary_from_coordinate(state.coordinate, grid)
        flux[i+1] = 2*p.diffusion*state.active[0, 0]/((p.upper-boundary[0])**2*grid.h**2)
        emission += float(emitted[0])
        boundary_error = max(boundary_error, float(np.max(np.abs(boundary-target_boundary))))
        maximum_mass = max(maximum_mass, abs(float(state.mass()[0])-1))
        minimum_mass = min(minimum_mass, float(state.active.min()), float(state.refractory.min()))
    return {'times': times, 'flux': flux, 'actual_emitted_mass': emission,
            'maximum_mass_drift': maximum_mass, 'minimum_mass': minimum_mass,
            'maximum_prescribed_boundary_error': boundary_error,
            'maximum_constant_source_error': source_error}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=HERE/'RESULTS.json')
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('Use a new output file for an independent verification.')
    start = time.process_time()
    p = Parameters(); duration = p.refractory/2
    source_paths = [HERE/'THEORY.md', HERE/'reflected_volterra.py', Path(__file__),
                    HERE.parent/'population_operator'/'finite_volume.py']
    sources = {str(path.relative_to(HERE.parent)): digest(path) for path in source_paths}

    erfc_checks = []
    for distance in [.1, .7, 2.]:
        for end in [.01, .2, 1.]:
            value = quad(lambda t: distance*float(gaussian(t, distance, 1.))/(2*t),
                         0, end, epsabs=2e-13, epsrel=2e-13)[0]
            analytic = .5*erfc(distance/np.sqrt(4*end))
            erfc_checks.append({'distance': distance, 'duration': end,
                                'error': abs(value-analytic)})

    fixed = []
    for boundary in [-1., 0., .5]:
        example = Parameters(initial_boundary=boundary)
        for intervals in [256, 1024]:
            times = np.linspace(0, duration, intervals+1)
            answer = solve_prescribed_boundary(times, lambda t: np.full_like(t, boundary),
                                               lambda t: np.zeros_like(t), example)
            fixed.append({'boundary': boundary, 'intervals': intervals,
                          'exact_stationary_flux': example.rate,
                          'maximum_absolute_flux_error': float(np.max(np.abs(answer['flux']-example.rate))),
                          'minimum_flux': float(answer['flux'].min())})

    moving = {}
    for intervals in [512, 1024, 2048]:
        moving[intervals] = solve_prescribed_boundary(
            np.linspace(0, duration, intervals+1),
            lambda t: moving_boundary(t, duration),
            lambda t: moving_derivative(t, duration), p)
    reference = moving[2048]
    coarse_difference = float(np.max(np.abs(moving[512]['flux']-moving[1024]['flux'][::2])))
    fine_difference = float(np.max(np.abs(moving[1024]['flux']-reference['flux'][::2])))
    speed = .12*2*np.pi/duration+.05
    bounds = slab_bounds(p.diffusion, p.upper-.8, speed, p.rate/p.diffusion, p.rate, duration)
    max_kernel_ratio = 0.
    for i in range(1, len(moving[512]['times'])):
        times = moving[512]['times']; boundaries = moving[512]['boundaries']
        weighted = weighted_kernel(times[i], times[:i], boundaries[i], boundaries[:i],
                                   p.diffusion, p.upper)
        max_kernel_ratio = max(max_kernel_ratio, float(np.max(np.abs(weighted)))/bounds['kernel_constant'])
    # The reflection part alone attains its elementary envelope when z1=1.
    test_boundary = .5; upper_gap = p.upper-test_boundary
    optimal_time = upper_gap**2/p.diffusion
    reflection_value = float(abs(weighted_kernel(optimal_time, 0., test_boundary,
                                                  test_boundary, p.diffusion, p.upper)))
    reflection_bound = (2*p.diffusion/(np.e*upper_gap))/np.sqrt(4*np.pi*p.diffusion)

    pde = []
    for cells, delay_bins in [(32, 128), (64, 256), (128, 512)]:
        answer = finite_volume_known_boundary(cells, delay_bins, p, duration)
        ratio = 2048//(len(answer['times'])-1)
        target = reference['flux'][::ratio]
        if target.shape != answer['flux'].shape:
            raise AssertionError('Time grids did not align exactly.')
        error = answer['flux']-target
        target_emission = float(np.trapezoid(reference['flux'], reference['times']))
        pde.append({'cells': cells, 'delay_bins': delay_bins, 'time_steps': len(answer['times'])-1,
                    'relative_flux_l2_error': float(np.linalg.norm(error)/np.linalg.norm(target)),
                    'maximum_absolute_flux_error': float(np.max(np.abs(error))),
                    'actual_emitted_mass': answer['actual_emitted_mass'],
                    'volterra_integrated_flux': target_emission,
                    'absolute_emitted_mass_error': abs(answer['actual_emitted_mass']-target_emission),
                    **{key: answer[key] for key in ['maximum_mass_drift', 'minimum_mass',
                           'maximum_prescribed_boundary_error', 'maximum_constant_source_error']}})

    checks = {
        'source_erfc_identity': max(row['error'] for row in erfc_checks) < 2e-11,
        'stationary_flux_identity': max(row['maximum_absolute_flux_error'] for row in fixed
                                        if row['intervals'] == 1024) < 2e-6,
        'moving_volterra_refines': 0 < fine_difference < coarse_difference,
        'moving_volterra_resolution': fine_difference < 2e-4,
        'kernel_envelope_on_sample': max_kernel_ratio <= 1+1e-13,
        'reflection_envelope_equality': abs(reflection_value/reflection_bound-1) < 1e-13,
        'pde_errors_decrease': all(pde[i+1]['relative_flux_l2_error'] < pde[i]['relative_flux_l2_error']
                                    for i in range(len(pde)-1)),
        'pde_final_flux_error_below_two_percent': pde[-1]['relative_flux_l2_error'] < .02,
        'pde_mass_and_positivity': all(row['maximum_mass_drift'] < 5e-11 and row['minimum_mass'] >= 0 for row in pde),
        'pde_boundary_and_source_match': all(row['maximum_prescribed_boundary_error'] < 1e-12
                                             and row['maximum_constant_source_error'] < 1e-12 for row in pde),
        'analytic_flux_bound_exceeds_observation': bounds['flux_bound'] >= float(reference['flux'].max())
    }
    checks = {key: bool(value) for key, value in checks.items()}
    result = {
        'scope': 'Mathematical verification only. No data access, fitting, Monte Carlo, or modified zero-delay audio experiment. Prescribed boundary and known constant reinjection on a horizon shorter than refractory time; independent Volterra versus existing ALE FV discretization.',
        'source_sha256': sources,
        'source_unchanged': all(digest(path) == sources[str(path.relative_to(HERE.parent))] for path in source_paths),
        'parameters': vars(p), 'duration': duration, 'prescribed_boundary': '-.7+.12*sin(2*pi*t/T)+.05*t',
        'erfc_source_checks': erfc_checks, 'fixed_boundary_checks': fixed,
        'moving_volterra': {'grids': [512, 1024, 2048], 'coarse_to_medium_max_difference': coarse_difference,
             'medium_to_fine_max_difference': fine_difference, 'difference_ratio': coarse_difference/fine_difference,
             'minimum_flux': float(reference['flux'].min()), 'maximum_flux': float(reference['flux'].max()),
             'flux_at_final_time': float(reference['flux'][-1]),
             'minimum_collocation_diagonal': reference['minimum_collocation_diagonal'],
             'maximum_sampled_kernel_over_bound': max_kernel_ratio,
             'reflection_kernel_at_envelope_ratio': reflection_value/reflection_bound},
        'analytic_slab_bounds': bounds, 'independent_pde_comparison': pde,
        'checks': checks, 'all_checks_passed': all(checks.values()),
        'cpu_seconds': time.process_time()-start,
        'verification_development_note': 'An initial deterministic check reached JSON serialization but could not export NumPy booleans. The exporter was corrected to native booleans; the formulas, grids, tolerances, and data-free verification cases were unchanged.',
        'limits': ['Numerical convergence is evidence for factors, signs, and implementation; the continuum existence proof is in THEORY.md.',
                   'This is not a full delayed closed-loop simulation or a global numerical stability certificate.',
                   'The old FV controller flux dt*J_old differs from conserved emitted mass E; the comparison reports them separately and does not assume their equality.',
                   'The reflection/flux inequalities are proved algebraically; their sampled check is not an interval-arithmetic proof over all boundaries.']}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2, allow_nan=False))
    if not all(checks.values()):
        raise SystemExit('A verification diagnostic failed; the complete receipt was retained.')


if __name__ == '__main__':
    main()
