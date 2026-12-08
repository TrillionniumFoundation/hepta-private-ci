"""Fixed refinement sequence preserving physical refractory/transmission delays."""
import argparse
import time

import numpy as np

import delayed_finite_volume as op
from experiment import (DIRECTORY, PROTOCOL, make_case, boundary_trajectory,
                        source_identity, save_receipt)


def refinement():
    started = time.perf_counter()
    records = []
    sequences = []
    for factor in PROTOCOL['refinement']['factors']:
        grid, state, _, teacher, steps, _ = make_case(factor)
        final, emitted, tape = op.rollout(state, teacher, grid, steps, retain_tape=True)
        boundary = boundary_trajectory(tape, grid)
        states = [state, *[c.new for c in tape]]
        record = {'factor': factor, 'cells': grid.population.cells,
                  'refractory_bins': grid.population.delay_steps,
                  'transmission_slots': grid.transmission_steps,
                  'dt': grid.population.dt, 'steps': steps,
                  'physical_refractory': grid.population.delay,
                  'physical_transmission': grid.transmission_delay,
                  'horizon': grid.population.dt*steps,
                  'mass_max_error': max(float(np.max(np.abs(s.mass()-1.))) for s in states),
                  'minimum_mass': min(float(min(s.active.min(), s.refractory.min())) for s in states),
                  'minimum_guard_gap': float(min(np.min(boundary-grid.population.lower_guard),
                                                np.min(grid.population.upper_guard-boundary))),
                  'boundary_trajectory': boundary.tolist(),
                  'emitted_mass_trajectory': emitted.tolist()}
        records.append(record)
        sequences.append((factor, grid, boundary, emitted))
    comparisons = []
    for coarse, fine in zip(sequences[:-1], sequences[1:]):
        factor, cg, cb, ce = coarse
        ffactor, fg, fb, fe = fine
        ratio = ffactor//factor
        aligned_b = fb[ratio-1::ratio]
        fine_rate = fe.reshape(len(ce), ratio, ce.shape[1]).sum(axis=1)/cg.population.dt
        coarse_rate = ce/cg.population.dt
        b_error, rate_error = cb-aligned_b, coarse_rate-fine_rate
        comparisons.append({'coarse_factor': factor, 'fine_factor': ffactor,
            'boundary_rms_difference': float(np.sqrt(np.mean(b_error**2))),
            'boundary_max_difference': float(np.max(np.abs(b_error))),
            'coarse_bin_emitted_rate_rms_difference': float(np.sqrt(np.mean(rate_error**2))),
            'coarse_bin_emitted_rate_max_difference': float(np.max(np.abs(rate_error))),
            'cumulative_emitted_mass_max_difference': float(np.max(np.abs(
                ce.sum(axis=0)-fe.sum(axis=0))))})
    return {'scope': 'Predetermined synthetic numerical refinement; descriptive differences between successive grids, not comparison to an exact solution or a global convergence theorem.',
            'same_physical_parameters_and_continuum_initial_law': True,
            'all_grid_records': records, 'comparisons': comparisons,
            'observed_boundary_rms_reduction': comparisons[1]['boundary_rms_difference']
                                              /comparisons[0]['boundary_rms_difference'],
            'observed_rate_rms_reduction': comparisons[1]['coarse_bin_emitted_rate_rms_difference']
                                          /comparisons[0]['coarse_bin_emitted_rate_rms_difference'],
            'source_sha256': source_identity(['verify_refinement.py']),
            'wall_seconds': time.perf_counter()-started}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=str(DIRECTORY/'REFINEMENT.json'))
    arguments = parser.parse_args()
    result = refinement()
    save_receipt(arguments.output, result)
    print({'comparisons': result['comparisons'], 'wall_seconds': result['wall_seconds']})
