"""One bounded analysis of six already observed hidden/mask aliases."""
import ast
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
CPU0, WALL0 = time.process_time(), time.monotonic()
COUNTS = dict(model_forwards=0, hidden_reconstructions=0, output_head_applications=0,
              Bellman_DP=0, fits=0, new_worlds=0, gzip_bytes=0, exact_operations=0,
              saved_hidden_rows_scanned=0, public43_evaluations=0, linear_forms=0,
              nonzero_weight_products=0)
BIT_CAP = 32768
OUTPUT_BYTES = 0


def need(condition, message):
    if not condition:
        raise ValueError(message)


def exact(x):
    if isinstance(x, str):
        need(len(x) <= 20000, 'bounded rational text')
    x = F(x)
    need(abs(x.numerator).bit_length() <= BIT_CAP and
         x.denominator.bit_length() <= BIT_CAP, 'rational result cap')
    return x


def add(a, b):
    COUNTS['exact_operations'] += 1
    need(COUNTS['exact_operations'] <= 40000, 'arithmetic operation cap')
    need(max(abs(a.numerator).bit_length()+b.denominator.bit_length(),
             abs(b.numerator).bit_length()+a.denominator.bit_length())+1 <= 2*BIT_CAP+1,
         'addition preallocation bound')
    return exact(a+b)


def sub(a, b):
    return add(a, -b)


def mul(a, b):
    COUNTS['exact_operations'] += 1
    need(COUNTS['exact_operations'] <= 40000, 'arithmetic operation cap')
    need(abs(a.numerator).bit_length()+abs(b.numerator).bit_length() <= 2*BIT_CAP and
         a.denominator.bit_length()+b.denominator.bit_length() <= 2*BIT_CAP,
         'multiplication preallocation bound')
    return exact(a*b)


def record(x):
    return {'exact': str(x), 'display': float(x)}


def save(path, value):
    global OUTPUT_BYTES
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    need(OUTPUT_BYTES+len(raw) <= 4*1024*1024, 'total output cap')
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    OUTPUT_BYTES += len(raw)
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    import numpy as np
    manifest_bytes = (ROOT/'PREPARED_INPUTS.json').read_bytes()
    manifest = json.loads(manifest_bytes)
    need(manifest['worlds'] == 5 and manifest['states_metadata'] == 1873, 'frozen scope')
    files = {}
    for e in manifest['entries']:
        p = ROOT/e['local']
        need(p.stat().st_size == e['bytes'] <= 2*1024*1024, 'compressed input bound')
        raw = p.read_bytes()
        need(hashlib.sha256(raw).hexdigest() == e['sha256'], 'input identity')
        if p.suffix == '.gz':
            with gzip.open(p, 'rb') as f:
                data = f.read(4*1024*1024+1)
            need(len(data) <= 4*1024*1024, 'decompressed input bound')
            COUNTS['gzip_bytes'] += len(data)
            need(COUNTS['gzip_bytes'] <= 24*1024*1024, 'total decompression bound')
        else:
            data = raw
        files[(e.get('world'), e['role'])] = data
    need(len(files) == 30, 'unique input roles')
    namespace = {'np': np}
    ast_bindings = []
    for filename, exported in [('legacy_task.py', 'legacy_public_features'),
                               ('joint_task.py', 'public_features')]:
        source = files[(None, filename)]
        tree = ast.parse(source)
        funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'public_features']
        need(len(funcs) == 1, 'one original feature function')
        unit = ast.Module(body=funcs, type_ignores=[])
        ast_bindings.append({'file': filename, 'source_sha256': hashlib.sha256(source).hexdigest(),
                             'ast_sha256': hashlib.sha256(ast.dump(unit).encode()).hexdigest()})
        exec(compile(ast.fix_missing_locations(unit), filename, 'exec'), namespace)
        namespace[exported] = namespace['public_features']
    aliases = json.loads(files[(None, 'aliases')])
    groups = aliases['conflicts']
    need(len(groups) == aliases['conflicting_input_groups'] == 6, 'all six groups')
    matches = [[] for _ in groups]
    by_key = {(bytes.fromhex(g['hidden_f64le_hex']), g['mask_bits']): j for j, g in enumerate(groups)}
    need(len(by_key) == 6, 'distinct conflict keys')
    worlds = sorted(set(e['world'] for e in manifest['entries'] if 'world' in e))
    for name in worlds:
        world = json.loads(files[(name, 'world')])
        teacher = json.loads(files[(name, 'teacher_optimal')])
        graph = json.loads(files[(name, 'teacher_graph')])
        hraw, fraw = files[(name, 'hidden')], files[(name, 'forward50')]
        n = len(world['states'])
        need(len(hraw) == n*384 and len(fraw) == n*400, 'stored array shapes')
        for i, (state, mask) in enumerate(zip(world['states'], world['masks'], strict=True)):
            COUNTS['saved_hidden_rows_scanned'] += 1
            key = (hraw[i*384:(i+1)*384], sum((1 << a) for a, yes in enumerate(mask) if yes))
            if key not in by_key:
                continue
            j = by_key[key]
            pub = np.asarray(namespace['public_features'](world['public'], state), dtype='<f8')
            COUNTS['public43_evaluations'] += 1
            need(pub.shape == (43,) and np.isfinite(pub).all(), 'public43 shape/finite')
            raw_x = pub.tobytes()+fraw[i*400+64:(i+1)*400]
            x = struct.unpack('<85d', raw_x)
            need(all(math.isfinite(v) for v in x), 'finite saved input words')
            q = [None if v is None else exact(v) for v in teacher['q'][i]]
            val = exact(teacher['values'][i])
            need(all((v is not None) == bool(mask[a]) for a, v in enumerate(q)), 'Q/mask')
            bits = sum(1 << a for a, v in enumerate(q) if v is not None and v == val)
            need(bits == teacher['optimal_actions_bitset'][i] and all(v is None or v <= val for v in q), 'teacher maxima')
            gaps = [None if v is None else sub(val, v) for v in q]
            need(all(v is None or v == exact(teacher['gaps'][i][a]) for a, v in enumerate(gaps)), 'saved gap identity')
            matches[j].append({'world': name, 'state_index': i, 'state': state,
                'public': world['public'], 'mask': mask, 'x': x, 'x_bytes': raw_x,
                'value': val, 'q': q, 'gaps': gaps, 'bits': bits,
                'forward50': struct.unpack('<50d', fraw[i*400:(i+1)*400]),
                'graph_row': {'posterior': graph['posterior'][i],
                              'terminal_rewards': graph['terminal_rewards'][i], 'edges': graph['edges'][i]}})
    need(COUNTS['saved_hidden_rows_scanned'] == 1873, 'all five-world saved rows')
    need(sum(map(len, matches)) == 13, 'complete thirteen members')
    return finish(groups, matches, files, manifest_bytes, ast_bindings, np)


def finish(groups, matches, files, manifest_bytes, ast_bindings, np):
    model = json.loads(files[(None, 'e6.json.gz')])
    w1 = model['network']['w1']
    need(model['head_dimensions'] == [85, 48, 4] and len(w1) == 48 and all(len(v) == 85 for v in w1), 'W1 shape')
    outputs = []
    pair_count = 0
    for group, members in zip(groups, matches, strict=True):
        need(len(members) == group['states'], 'original complete group cardinality')
        locations = {(m['world'], m['state_index']): m for m in members}
        for witness in group['witnesses']:
            loc = witness['location']
            m = locations[(loc['world'], loc['state'])]
            need(m['bits'] == witness['teacher_optimal_bits'], 'original witness identity')
        legal = [a for a in range(6) if group['mask_bits'] & (1 << a)]
        worst = {a: max(m['gaps'][a] for m in members) for a in legal}
        avg = {}
        for a in legal:
            total = F(0)
            for m in members:
                total = add(total, m['gaps'][a])
            avg[a] = exact(total/len(members))
        min_worst, min_average = min(worst.values()), min(avg.values())
        need(min_worst > 0, 'exact optimal-set conflict persists')
        pairs = []
        for i in range(len(members)):
            for j in range(i+1, len(members)):
                pair_count += 1
                left, right = members[i], members[j]
                word_indices = [k for k in range(85) if left['x_bytes'][k*8:(k+1)*8] != right['x_bytes'][k*8:(k+1)*8]]
                dx = {k: sub(exact(right['x'][k]), exact(left['x'][k])) for k in word_indices}
                dx = {k: v for k, v in dx.items() if v}
                linear = []
                for row in w1:
                    value = F(0)
                    for k, delta in dx.items():
                        value = add(value, mul(exact(row[k]), delta))
                        COUNTS['nonzero_weight_products'] += 1
                    linear.append(value)
                    COUNTS['linear_forms'] += 1
                changed_fields = {}
                for key in sorted(set(left['state']) | set(right['state'])):
                    l, r = left['state'].get(key), right['state'].get(key)
                    if json.dumps(l, sort_keys=True) != json.dumps(r, sort_keys=True):
                        changed_fields[key] = {'left': l, 'right': r}
                pairs.append({'left': [left['world'], left['state_index']],
                    'right': [right['world'], right['state_index']],
                    'x85_word_difference_indices': word_indices,
                    'x85_exact_value_difference_indices': sorted(dx),
                    'public43_word_differences': [k for k in word_indices if k < 43],
                    'mass33_word_differences': [k-43 for k in word_indices if 43 <= k < 76],
                    'bank9_word_differences': [k-76 for k in word_indices if k >= 76],
                    'x85_differences': {str(k): record(v) for k, v in dx.items()},
                    'state_field_differences': changed_fields,
                    'W1_dx_exact': [str(v) for v in linear],
                    'W1_dx_nonzero_rows': [k for k, v in enumerate(linear) if v],
                    'W1_dx_max_abs': record(max(map(abs, linear))),
                    'same_saved_H48_bytes': True})
        published_members = []
        for m in members:
            published_members.append({'world': m['world'], 'state_index': m['state_index'],
                'state': m['state'], 'public': m['public'],
                'x85_f64le_hex': m['x_bytes'].hex(),
                'teacher_value': record(m['value']),
                'teacher_Q': [None if x is None else record(x) for x in m['q']],
                'teacher_gaps': [None if x is None else record(x) for x in m['gaps']],
                'teacher_optimal_bits': m['bits'],
                'parent_Q6_and_belief_logit': m['forward50'][:8],
                'saved_graph_row': m['graph_row']})
        outputs.append({'hidden_f64le_hex': group['hidden_f64le_hex'],
            'hidden_max_abs': max(abs(x) for x in struct.unpack('<48d', bytes.fromhex(group['hidden_f64le_hex']))),
            'mask_bits': group['mask_bits'], 'member_count': len(members), 'members': published_members,
            'pairs': pairs, 'common_action_worst_local_regret': {str(a): record(v) for a, v in worst.items()},
            'common_action_mean_local_regret': {str(a): record(v) for a, v in avg.items()},
            'minimax_local_regret': record(min_worst),
            'minimax_actions': [a for a, v in worst.items() if v == min_worst],
            'minimum_uniform_mean_local_regret': record(min_average),
            'uniform_mean_minimizers': [a for a, v in avg.items() if v == min_average]})
    need(pair_count == 8 and COUNTS['public43_evaluations'] == 13 and COUNTS['linear_forms'] == 384,
         'fixed pair/member/linear-form counts')
    result = {'schema': 'hepta.six-hidden-alias-diagnosis.v1', 'passed': True,
        'prepared_inputs_sha256': hashlib.sha256(manifest_bytes).hexdigest(),
        'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'feature_AST_bindings': ast_bindings,
        'profile': {'python': sys.version, 'numpy': np.__version__, 'machine': platform.machine(),
                    'affinity': sorted(os.sched_getaffinity(0)), 'original_full_model_profile_claim': False},
        'group_count': 6, 'member_count': 13, 'pair_count': 8,
        'counts': COUNTS, 'groups': outputs,
        'limits': {'local_teacher_gap_is_not_root_gain': True, 'no_new_hidden_or_output': True,
                   'exact_linear_analysis_is_not_BLAS_reexecution': True,
                   'all_inputs_previously_exposed': True, 'no_weight_change': True},
        'resources_before_result': {'CPU_seconds': time.process_time()-CPU0,
            'wall_seconds': time.monotonic()-WALL0,
            'max_RSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    return result


if __name__ == '__main__':
    os.environ['OPENBLAS_NUM_THREADS'] = '1'
    os.environ['OMP_NUM_THREADS'] = '1'
    os.environ['MKL_NUM_THREADS'] = '1'
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024, 512*1024*1024))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('wall cap')))
    signal.alarm(30)
    output = ROOT/'run_v1'
    output.mkdir()
    save(ROOT/'EXECUTE_ONCE.json', {'pid': os.getpid(), 'started_UTC': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                                  'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    try:
        result = main()
        pin = save(output/'RESULT.json', result)
        terminal = {'passed': True, 'RESULT': pin, 'counts': COUNTS,
            'CPU_after_RESULT_fsync_seconds': time.process_time()-CPU0,
            'wall_after_RESULT_fsync_seconds': time.monotonic()-WALL0,
            'max_RSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        save(output/'TERMINAL.json', terminal)
        print(json.dumps(terminal, sort_keys=True))
    except BaseException as e:
        import traceback
        save(output/'FAILED.json', {'error': repr(e), 'traceback': traceback.format_exc(), 'counts': COUNTS,
                                  'CPU_seconds': time.process_time()-CPU0, 'wall_seconds': time.monotonic()-WALL0})
        raise
