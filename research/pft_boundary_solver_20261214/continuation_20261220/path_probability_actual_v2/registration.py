"""Stdlib startup/source/input binding, before importing any model library."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

CASE_IDS = ('case_01', 'case_02', 'case_03')
REQUIRED_SOURCES = {
    'registration.py', 'runner_helpers.py', 'run_model_experiment.py', 'execute_registered.py', 'PROTOCOL.json',
    '../path_probability_floor/v2/path_probability_floor.py', '../path_probability_floor/v2/PROTOCOL_V2.json',
    '../path_probability_floor/v2/newton_cg_refinement.py',
    '../probability_resume_v2/run_model_experiment.py', '../probability_resume_v2/bounded_metrics.py',
    '../probability_resume_v2/probability_boundary.py', '../probability_resume_v2/INPUT_SELECTION.json',
    '../probability_resume_v2/PROTOCOL.json', '../probability_resume_v2/SOURCE_FREEZE.json',
    '../probability_boundary/run_model_experiment.py', '../output_margin/run_model_experiment.py',
    '../output_margin/INPUTS.json'}


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for data in iter(lambda: stream.read(1048576), b''):
            value.update(data)
    return value.hexdigest()


def write_json(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def case_paths(case):
    if case not in CASE_IDS:
        raise ValueError('only the three previously registered exposed cases are allowed')
    prior = '../probability_resume_v2/'+case+'_run_v1/'
    return {'margin_candidate': '../output_margin/actual_run_v1/'+case+'_margin_qp_candidate.npz',
            'archived_exact_candidate': prior+case+'_exact_logodds_minimum_energy_candidate.npz',
            'archived_exact_arm': prior+case+'_exact_logodds_minimum_energy.json',
            'archived_exact_results': prior+'RESULTS.json',
            'archived_exact_receipt': prior+'EXECUTION_RECEIPT.json'}


def required_inputs():
    values = {'../output_margin/INPUTS.npz', '../output_margin/actual_run_v1/RESULTS.json',
              '../output_margin/actual_run_v1/EXECUTION_RECEIPT.json'}
    for case in CASE_IDS:
        values.update(case_paths(case).values())
    return values


def validate_freeze(source, model, freeze, protocol):
    if not REQUIRED_SOURCES.issubset(freeze.get('files', {})):
        raise ValueError('source freeze omits a required direct or transitive dependency')
    if not required_inputs().issubset(freeze.get('input_files', {})):
        raise ValueError('source freeze omits registered input/candidate/terminal evidence')
    if tuple(protocol['case_ids']) != CASE_IDS or protocol['rho'] != .95 or protocol['metric'] != 'identity':
        raise ValueError('fixed cases/rho/metric differ')
    if freeze.get('model') != protocol['model_files']:
        raise ValueError('model freeze differs from every pinned checkpoint/config identity')
    for name, expected in protocol['frozen_dependency_sha256'].items():
        if freeze['files'].get(name) != expected:
            raise ValueError('previously frozen dependency identity differs: '+name)
    for section, base in [('files', source), ('input_files', source), ('model', model)]:
        for name, expected in freeze[section].items():
            if re.fullmatch(r'[0-9a-f]{64}', expected) is None or digest(base/name) != expected:
                raise ValueError('registered bytes differ: '+section+'/'+name)


def load_bound_module(name, source, relative, freeze):
    path = (source/relative).resolve()
    if relative not in freeze['files'] or digest(path) != freeze['files'][relative]:
        raise ValueError('dependency changed before import: '+relative)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
