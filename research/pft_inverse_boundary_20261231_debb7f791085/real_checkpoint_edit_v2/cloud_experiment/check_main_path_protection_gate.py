"""Exercise the actual acceptance function by AST extraction, without imports."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import time


def check():
    source = Path(__file__).with_name('runner_body.py').read_bytes()
    tree = ast.parse(source)
    selected = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'port_acceptance']
    assert len(selected) == 1
    ns = {}
    exec(compile(ast.Module(body=selected, type_ignores=[]), 'runner_gate_only', 'exec'), ns)
    gate = ns['port_acceptance']
    base = [True, {'accepted_stored_effective_row': True}, {'accepted_cpu_torch_row_path': True},
            {'original_profile_accepted': True}, {'protection': {'scorer_change_max_abs': 0.,
             'action_change_max_abs': 0., 'price_argmax_flip_count': 0, 'action_argmax_flip_count': 0}}, True]
    checks = []
    for name, value, expected in [('zero', 0., True), ('exact_boundary', 1e-5, True),
                                  ('above_boundary', 1.25e-5, False), ('nan', float('nan'), False),
                                  ('infinity', float('inf'), False)]:
        args = copy.deepcopy(base)
        args[4]['protection']['scorer_change_max_abs'] = value
        accepted, gates = gate(*args)
        assert accepted is expected and gates['main_path_scorer_protection'] is expected
        checks.append({'case': name, 'accepted': accepted, 'passed': True})
    args = copy.deepcopy(base)
    del args[4]['protection']['scorer_change_max_abs']
    try:
        gate(*args)
    except KeyError:
        checks.append({'case': 'missing_main_path_metric', 'rejected': True, 'passed': True})
    else:
        raise AssertionError('Missing measurement was accepted')
    for index, field in [(1, 'accepted_stored_effective_row'), (2, 'accepted_cpu_torch_row_path'),
                         (3, 'original_profile_accepted')]:
        args = copy.deepcopy(base); args[index][field] = False
        assert gate(*args)[0] is False
        checks.append({'case': field + '_still_required', 'passed': True})
    for field, value in [('action_change_max_abs', 1.25e-5), ('price_argmax_flip_count', 1),
                          ('action_argmax_flip_count', 1)]:
        args = copy.deepcopy(base); args[4]['protection'][field] = value
        assert gate(*args)[0] is False
        checks.append({'case': field + '_still_required', 'passed': True})
    for index, name in [(0, 'proposal'), (5, 'margin')]:
        args = copy.deepcopy(base); args[index] = False
        assert gate(*args)[0] is False
        checks.append({'case': name + '_still_required', 'passed': True})
    assert 'torch' not in sys.modules and 'numpy' not in sys.modules
    frozen = {}
    for folder in ('cloud_frozen_v3', 'cloud_frozen_v3_identity'):
        data = Path(__file__).parent.parent.joinpath(folder, 'cloud_source.py').read_bytes()
        observed = hashlib.sha256(data).hexdigest()
        assert len(data) == 64059 and observed == 'd165f1a5a7cfe1ec21893f5f5a7dfcc19732f2b71436ef5c3e74bf579d8289f7'
        frozen[folder] = {'bytes': len(data), 'sha256': observed}
    return {'schema': 'pft.main-path-protection-gate-check.v2', 'passed': True,
            'checks': checks, 'runner_sha256': hashlib.sha256(source).hexdigest(),
            'check_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'frozen_science_sources_unchanged': frozen, 'model_calls': 0,
            'torch_imported': False, 'numpy_imported': False,
            'scope': 'Acceptance-function regression only; no new cross-shape FP32 experiment',
            'recovery': 'Fresh check after workspace reconstruction; does not impersonate the lost interim check'}


if __name__ == '__main__':
    wall, cpu = time.monotonic(), time.process_time()
    result = check()
    result['wall_seconds'] = time.monotonic() - wall
    result['cpu_seconds'] = time.process_time() - cpu
    with Path(sys.argv[1]).open('x') as stream:
        json.dump(result, stream, sort_keys=True, indent=2); stream.write('\n')
    print(json.dumps({'passed': True, 'checks': len(result['checks']),
                      'runner_sha256': result['runner_sha256'], 'wall_seconds': result['wall_seconds']}))
