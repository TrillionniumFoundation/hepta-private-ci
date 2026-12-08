"""Shared, protocol-fixed construction for synthetic checks only."""
from pathlib import Path
import hashlib
import json

import numpy as np

import delayed_finite_volume as op

DIRECTORY = Path(__file__).resolve().parent
PROTOCOL = json.loads((DIRECTORY/'PROTOCOL.json').read_text())


def make_case(factor=1):
    if type(factor) is not int or factor < 1:
        raise ValueError('Refinement factor must be a positive integer.')
    g = PROTOCOL['grid']
    p = PROTOCOL['parameters']
    population = op.fv.Grid(cells=g['cells']*factor,
                            delay_steps=g['refractory_steps']*factor,
                            dt=g['dt']/factor, upper=g['upper'], reset=g['reset'],
                            lower_guard=g['lower_guard'], upper_guard=g['upper_guard'],
                            source_width_cells=g['source_width_cells'])
    grid = op.Grid(population, g['transmission_steps']*factor)
    boundary = np.asarray(p['initial_boundary'])
    diffusion = np.asarray(p['diffusion'])
    tau = np.asarray(p['controller_time'])
    initial_w = np.asarray(p['initial_weights'])
    initial_b = np.asarray(p['initial_boundary_weights'])
    physical_d = g['dt']*g['refractory_steps']
    mean = ((g['upper']-boundary)**2-(g['upper']-g['reset'])**2)/(2*diffusion)
    rate = 1/(physical_d+mean)
    baseline = boundary-initial_w@rate-initial_b@boundary
    initial = op.Parameters(diffusion, tau, baseline, initial_w, initial_b)
    teacher = op.Parameters(diffusion, tau, baseline, p['teacher_weights'],
                            p['teacher_boundary_weights'])
    state, information = op.continuum_stationary_state(boundary, initial, grid)
    return grid, state, initial, teacher, g['steps']*factor, information


def add_parameters(p, direction, scale):
    return op.Parameters(p.diffusion+scale*direction.diffusion,
                          p.controller_time+scale*direction.controller_time,
                          p.baseline+scale*direction.baseline,
                          p.weights+scale*direction.weights,
                          p.boundary_weights+scale*direction.boundary_weights)


def boundary_trajectory(tape, grid):
    return np.asarray([op.fv.boundary_from_coordinate(c.new.coordinate,
                                                    grid.population)[0] for c in tape])


def source_identity(extra=()):
    names = ['PROTOCOL.json', 'delayed_finite_volume.py', 'experiment.py', *extra]
    records = {name: hashlib.sha256((DIRECTORY/name).read_bytes()).hexdigest()
               for name in names}
    records['../population_operator/finite_volume.py'] = hashlib.sha256(
        (DIRECTORY.parent/'population_operator'/'finite_volume.py').read_bytes()).hexdigest()
    if records['../population_operator/finite_volume.py'] != PROTOCOL['reference_source']['sha256']:
        raise RuntimeError('The frozen inherited population core changed.')
    return records


def save_receipt(path, result):
    path = Path(path)
    if path.exists():
        raise FileExistsError('Refusing to overwrite a scientific receipt.')
    path.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')


def all_finite(value):
    return all(np.all(np.isfinite(getattr(value, name))) for name in
               ('diffusion', 'controller_time', 'baseline', 'weights', 'boundary_weights'))
