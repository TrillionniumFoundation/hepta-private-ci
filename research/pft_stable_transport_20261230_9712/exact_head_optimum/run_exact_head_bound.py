"""One frozen exact bound computation; no native forward or stored weight edit."""
import argparse
from fractions import Fraction
import hashlib
import json
from math import isqrt, lcm
import os
from pathlib import Path
import resource
import time
import traceback
import numpy as np

import exact_margin_qp as qp
from exact_margin_qp import dot, solve_margin_dual, verify_kkt
F = Fraction


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encoded(value):
    if isinstance(value, Fraction):
        return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): encoded(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encoded(v) for v in value]
    return value


def decimal_integer(value, digits=18):
    body = str(abs(value)).rjust(digits+1, '0')
    return ('-' if value < 0 else '')+body[:-digits]+'.'+body[-digits:]


def interval(value, square_root=False, digits=18):
    scale = 10**digits
    if square_root:
        if value < 0:
            raise ValueError('negative square root')
        lo = isqrt(value.numerator*scale*scale//value.denominator)
        hi = lo if lo*lo*value.denominator == value.numerator*scale*scale else lo+1
        if not F(lo, scale)**2 <= value <= F(hi, scale)**2:
            raise ArithmeticError('square-root enclosure failed')
    else:
        lo = value.numerator*scale//value.denominator
        hi = -((-value.numerator*scale)//value.denominator)
        if not F(lo, scale) <= value <= F(hi, scale):
            raise ArithmeticError('rational enclosure failed')
    return {'lower_decimal': decimal_integer(lo, digits),
            'upper_decimal': decimal_integer(hi, digits), 'outward_verified': True}


def exact_vector(a):
    a = np.asarray(a)
    if not np.isfinite(a).all() or not np.array_equal(a.astype(np.float32).astype(np.float64), a):
        raise ValueError('bound array is not exact promoted finite F32')
    return [F(float(x)) for x in a.reshape(-1)]


def integer_vector(values):
    denominator = lcm(*(v.denominator for v in values))
    return [int(v*denominator) for v in values], denominator


def save(path, value, private=False):
    text = json.dumps(encoded(value), indent=2, ensure_ascii=False, allow_nan=False)+'\n'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if private else 0o644)
    with os.fdopen(fd, 'w') as stream:
        stream.write(text)


def main():
    parser = argparse.ArgumentParser()
    for key in ('input', 'input-manifest', 'protocol', 'source-manifest', 'out'):
        parser.add_argument('--'+key, type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    if sha(args.protocol) != args.protocol_sha256 or sha(args.source_manifest) != args.source_manifest_sha256:
        raise ValueError('frozen protocol/source manifest mismatch')
    protocol = json.loads(args.protocol.read_text())
    source_manifest = json.loads(args.source_manifest.read_text())
    source_root = args.source_manifest.parent
    source_names = [item['path'] for item in source_manifest['files']]
    if len(set(source_names)) != len(source_names):
        raise ValueError('duplicate source manifest entry')
    for name, loaded in [('run_exact_head_bound.py', __file__), ('exact_margin_qp.py', qp.__file__)]:
        if name not in source_names or Path(loaded).resolve() != (source_root/name).resolve():
            raise ValueError('loaded module path is not the frozen source: '+name)
    for item in source_manifest['files']:
        relative = Path(item['path'])
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('unsafe source path')
        path = source_root/relative
        if path.is_symlink() or path.stat().st_size != item['bytes'] or sha(path) != item['sha256']:
            raise ValueError('frozen source changed')
    if Path(__file__).resolve() not in [(source_root/item['path']).resolve() for item in source_manifest['files']]:
        raise ValueError('runner not present in frozen manifest')
    if sha(args.input) != protocol['input_sha256'] or sha(args.input_manifest) != protocol['input_manifest_sha256']:
        raise ValueError('input identity mismatch')
    bound_paths = {'input': args.input, 'input_manifest': args.input_manifest,
                   'protocol': args.protocol, 'source_manifest': args.source_manifest}
    bound_paths.update({'source:'+item['path']: source_root/item['path'] for item in source_manifest['files']})
    before = {name: sha(path) for name, path in bound_paths.items()}
    manifest = json.loads(args.input_manifest.read_text())
    with np.load(args.input, allow_pickle=False) as archive:
        data = {k: archive[k].copy() for k in archive.files}
    if set(data) != set(manifest['arrays']):
        raise ValueError('input array coverage mismatch')
    for name, a in data.items():
        item = manifest['arrays'][name]
        digest = hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
        if list(a.shape) != item['shape'] or str(a.dtype) != item['dtype'] or digest != item['sha256']:
            raise ValueError('input array mismatch: '+name)
    h = data['captured_h3']
    slots = data['target_slots']
    if h.shape != (6, 7, 768) or slots.shape != (6,) or not np.issubdtype(slots.dtype, np.integer):
        raise ValueError('frozen shape mismatch')
    if np.any(slots < 0) or np.any(slots >= 7):
        raise ValueError('target slot outside candidate range')
    base = exact_vector(data['base_w3'])
    left = exact_vector(data['b3'])
    right = exact_vector(data['a3'])
    if len(base) != 768 or len(left) != 1 or len(right) != 768 or left[0] == 0:
        raise ValueError('original head factor shape mismatch')
    w0 = [x+left[0]*y for x, y in zip(base, right)]
    wi, wd = integer_vector(w0)
    rows, denominators, order = [], [], []
    for group in range(6):
        target = int(slots[group])
        truth = exact_vector(h[group, target])
        for competitor in range(7):
            if competitor == target:
                continue
            other = exact_vector(h[group, competitor])
            values = [a-b for a, b in zip(truth, other)]
            row, denominator = integer_vector(values)
            rows.append(row); denominators.append(denominator)
            order.append([group, target, competitor])
    gram = [[F(0)]*36 for _ in range(36)]
    for i in range(36):
        for j in range(i+1):
            value = F(sum(x*y for x, y in zip(rows[i], rows[j])), denominators[i]*denominators[j])
            gram[i][j] = gram[j][i] = value
    margin = F(protocol['margin'])
    if margin != F(1, 1024):
        raise ValueError('only the frozen acceptance margin is allowed')
    rhs = [margin-F(sum(x*y for x, y in zip(row, wi)), denominator*wd)
           for row, denominator in zip(rows, denominators)]
    args.out.mkdir(parents=True, exist_ok=True)
    public_path = args.out/'EXACT_HEAD_OPTIMUM_RESULTS.json'
    private_path = args.out/'EXACT_HEAD_OPTIMUM_WITNESS.private.json'
    if public_path.exists() or private_path.exists():
        raise ValueError('preserve prior results; no repeated run')
    solver_started = time.perf_counter()
    solver_exception = None
    try:
        result = solve_margin_dual(gram, rhs, max_solves=protocol['max_working_set_solves'],
                                   time_budget=protocol['solver_time_budget_seconds'])
    except Exception as error:
        solver_exception = {'type': type(error).__name__, 'message': str(error),
                            'traceback': traceback.format_exc()}
        zero = [F(0)]*len(rhs)
        result = {'status': 'solver_exception', 'alpha': zero, 'active': [],
                  'working_set_solves': None, 'history': [], 'positive_ldl_pivots': [],
                  'kkt': verify_kkt(gram, rhs, zero),
                  'wall_seconds': time.perf_counter()-solver_started}
    after, identity_errors = {}, {}
    for name, path in bound_paths.items():
        try:
            after[name] = sha(path)
        except Exception as error:
            after[name] = None
            identity_errors[name] = type(error).__name__
    unchanged = before == after and not identity_errors
    norm0 = dot(w0, w0)
    if norm0 <= 0:
        raise ValueError('positive original physical head norm required')
    witness = {'schema': 'hepta.exact_head.optimum.private.v1',
               'input_sha256': protocol['input_sha256'], 'protocol_sha256': args.protocol_sha256,
               'source_manifest_sha256': args.source_manifest_sha256,
               'constraint_order': order, 'difference_integer_rows': rows,
               'difference_denominators': denominators, 'gram': gram, 'rhs': rhs,
               'original_physical_head_norm_squared': norm0, 'margin': margin, 'solver': result,
               'solver_exception': solver_exception,
               'fallback_is_not_last_solver_iterate': solver_exception is not None,
               'identities_before': before, 'identities_after': after,
               'identity_errors': identity_errors}
    save(private_path, witness, private=True)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    kkt = result['kkt']
    passed = unchanged and result['status'] == 'exact_optimum' and kkt['passed']
    status = result['status'] if unchanged else 'bound_identity_changed'
    public = {'schema': 'hepta.exact_head.optimum.public.v1', 'status': status,
              'input_sha256': protocol['input_sha256'], 'protocol_sha256': args.protocol_sha256,
              'source_manifest_sha256': args.source_manifest_sha256, 'private_witness_sha256': sha(private_path),
              'scope': 'Exact real linear head with fixed captured H3 and original exact physical head. Already exposed training groups. No storage/native/global-model claim.',
              'margin': str(margin), 'constraints': len(rhs), 'head_dimension': len(w0),
              'gram_positive_definite': (all(x > 0 for x in result['positive_ldl_pivots'])
                                         if len(result['positive_ldl_pivots']) == len(rhs) else None),
              'working_set_solves': result['working_set_solves'],
              'outer_steps': len(result['history']) if solver_exception is None else None,
              'removed_components': (sum(len(v['indices']) for h in result['history'] for v in h['removals'])
                                     if solver_exception is None else None),
              'positive_multipliers': sum(x > 0 for x in result['alpha']),
              'active_constraint_indices': [i for i, x in enumerate(result['alpha']) if x > 0],
              'checks': kkt['checks'], 'exact_optimum_proved': passed,
              'dual_lower_bound': interval(kkt['dual']) if unchanged else None,
              'optimal_objective': interval(kkt['primal']) if passed else None,
              'minimum_physical_update_norm': interval(2*kkt['primal'], True) if passed else None,
              'minimum_relative_to_original_head': interval(2*kkt['primal']/norm0, True) if passed else None,
              'minimum_slack': interval(min(kkt['slack'])),
              'original_head_norm': interval(norm0, True),
              'new_stored_model_candidates': 0, 'native_forwards': 0, 'production_writes': 0,
              'input_and_source_identities_unchanged': unchanged,
              'changed_identity_names': [name for name in before if before[name] != after[name]],
              'solver_exception_type': solver_exception['type'] if solver_exception else None,
              'dual_witness_type': 'zero_fallback_after_exception' if solver_exception else 'solver_output',
              'partial_solver_state_available': solver_exception is None,
              'solver_budget_scope': 'Soft budget checked between exact solves; outer supervisor enforces the frozen 240-second process limit.',
              'arithmetic': 'Exact Python integers/Fraction; exact LDL and Bareiss, no tolerance/clipping.',
              'cost': {'wall_seconds_after_import': time.perf_counter()-started,
                       'cpu_user_seconds': usage.ru_utime, 'cpu_system_seconds': usage.ru_stime,
                       'peak_rss_kib': usage.ru_maxrss, 'solver_seconds': result['wall_seconds']}}
    save(public_path, public)
    print(json.dumps({'public_sha256': sha(public_path), 'private_sha256': sha(private_path),
                      'status': status, 'exact_optimum_proved': passed, 'cost': public['cost']}))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
