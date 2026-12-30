"""Full-size synthetic runner controls; no actual model/data files are read."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import numpy as np

F = Fraction
ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2)+'\n')


def one_case(root, name, singular=False, solve_cap=256, wrong_module=False):
    case = root/name
    case.mkdir()
    source = case/'source'
    source.mkdir()
    for file in ('exact_margin_qp.py', 'run_exact_head_bound.py'):
        shutil.copy2(ROOT/file, source/file)
    h = np.zeros((6, 7, 768), dtype=np.float64)
    if not singular:
        for group in range(6):
            for slot in range(1, 7):
                h[group, slot, 6*group+slot-1] = -1
    base = np.zeros(768, dtype=np.float64)
    base[-1] = 1
    arrays = {'captured_h3': h, 'target_slots': np.zeros(6, dtype=np.int64),
              'base_w3': base, 'b3': np.ones((1, 1), dtype=np.float64),
              'a3': np.zeros((1, 768), dtype=np.float64)}
    inputs = case/'SYNTHETIC_INPUT.npz'
    np.savez_compressed(inputs, **arrays)
    manifest = case/'INPUT_MANIFEST.json'
    write(manifest, {'arrays': {k: {'shape': list(a.shape), 'dtype': str(a.dtype),
                                  'sha256': hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()}
                               for k, a in arrays.items()}})
    protocol = case/'PROTOCOL.json'
    write(protocol, {'input_sha256': sha(inputs), 'input_manifest_sha256': sha(manifest),
                     'margin': '1/1024', 'max_working_set_solves': solve_cap,
                     'solver_time_budget_seconds': 120, 'synthetic_control': True})
    source_manifest = source/'SOURCE_MANIFEST.json'
    write(source_manifest, {'files': [{'path': f.name, 'bytes': f.stat().st_size, 'sha256': sha(f)}
                                      for f in sorted(source.iterdir()) if f.suffix == '.py']})
    args = ['--input', str(inputs), '--input-manifest', str(manifest), '--protocol', str(protocol),
            '--protocol-sha256', sha(protocol), '--source-manifest', str(source_manifest),
            '--source-manifest-sha256', sha(source_manifest), '--out', str(case/'output')]
    if wrong_module:
        wrong = case/'wrong_import'
        wrong.mkdir()
        shutil.copy2(ROOT/'exact_margin_qp.py', wrong/'exact_margin_qp.py')
        code = ('import runpy,sys;sys.path.insert(0,sys.argv[1]);'
                'p=sys.argv[2];sys.argv=[p]+sys.argv[3:];runpy.run_path(p,run_name="__main__")')
        command = [sys.executable, '-c', code, str(wrong), str(source/'run_exact_head_bound.py')]+args
    else:
        command = [sys.executable, str(source/'run_exact_head_bound.py')]+args
    env = os.environ.copy()
    env.update(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    result = subprocess.run(command, text=True, capture_output=True, env=env, timeout=30)
    (case/'stdout.txt').write_text(result.stdout)
    (case/'stderr.txt').write_text(result.stderr)
    public = case/'output/EXACT_HEAD_OPTIMUM_RESULTS.json'
    data = json.loads(public.read_text()) if public.exists() else None
    return result, data, case


def main():
    start = time.perf_counter()
    temp = Path(tempfile.mkdtemp(prefix='exact-head-runner-controls-', dir='/tmp'))
    cases, checks = [], {}
    for name, kwargs in [('orthogonal', {}), ('singular', {'singular': True}),
                         ('capped', {'solve_cap': 0}), ('wrong_module', {'wrong_module': True})]:
        process, result, case = one_case(temp, name, **kwargs)
        cases.append({'name': name, 'exit_code': process.returncode,
                      'public_sha256': sha(case/'output/EXACT_HEAD_OPTIMUM_RESULTS.json') if result else None,
                      'status': result['status'] if result else 'rejected_before_input_load'})
        if name == 'orthogonal':
            expected = F(18, 1024**2)
            actual = result['optimal_objective']
            checks['full_shape_exact_closed_form'] = F(actual['lower_decimal']) <= expected <= F(actual['upper_decimal'])
            checks['full_shape_kkt_and_exit'] = process.returncode == 0 and result['exact_optimum_proved'] and all(result['checks'].values())
            checks['source_input_pre_post_binding'] = result['input_and_source_identities_unchanged']
        elif name == 'singular':
            checks['singular_is_structured_incomplete'] = process.returncode == 1 and result['status'] == 'solver_exception' and not result['exact_optimum_proved']
            checks['unknown_counts_and_rank_not_filled'] = result['working_set_solves'] is None and result['gram_positive_definite'] is None and result['outer_steps'] is None
            checks['fallback_not_mislabelled_last_iterate'] = result['dual_witness_type'] == 'zero_fallback_after_exception' and not result['partial_solver_state_available']
            checks['failure_keeps_exact_problem_witness'] = (case/'output/EXACT_HEAD_OPTIMUM_WITNESS.private.json').exists()
        elif name == 'capped':
            checks['cap_retains_feasible_dual_without_optimality'] = process.returncode == 1 and result['status'] == 'working_set_limit' and not result['exact_optimum_proved'] and result['dual_lower_bound']['lower_decimal'] == '0.000000000000000000'
        else:
            checks['loaded_core_path_gate'] = process.returncode != 0 and result is None and 'loaded module path is not the frozen source' in process.stderr
    if not all(checks.values()):
        raise AssertionError({k: v for k, v in checks.items() if not v})
    output = {'schema': 'hepta.exact_head.runner-controls.v1', 'checks': checks,
              'passed': sum(checks.values()), 'total': len(checks), 'cases': cases,
              'source_sha256': sha(ROOT/'run_exact_head_bound.py'),
              'core_sha256': sha(ROOT/'exact_margin_qp.py'), 'test_sha256': sha(__file__),
              'real_private_inputs_read': 0, 'model_forwards': 0,
              'synthetic_full_shape_cases': 4, 'wall_seconds': time.perf_counter()-start}
    target = ROOT/'EXACT_HEAD_RUNNER_CONTROLS.json'
    write(target, output)
    print(json.dumps({'passed': output['passed'], 'total': output['total'],
                      'sha256': sha(target), 'retained_synthetic_directory': str(temp),
                      'wall_seconds': output['wall_seconds']}))


if __name__ == '__main__':
    main()
