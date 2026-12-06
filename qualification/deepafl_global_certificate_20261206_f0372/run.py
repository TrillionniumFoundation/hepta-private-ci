"""One frozen global certificate audit; no fit, selection, retry or inverse."""
import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

START_WALL, START_CPU = time.perf_counter(), time.process_time()
sys.dont_write_bytecode = True
import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

import certificate
import replay

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def dump(path, value):
    data = replay.canonical(value)+b'\n'
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def append(path, value):
    with path.open('ab') as stream:
        stream.write(replay.canonical(value)+b'\n')
        stream.flush()
        os.fsync(stream.fileno())


def phase(output, name, operation):
    wall, cpu = time.perf_counter(), time.process_time()
    append(output/'phases.jsonl', {'phase': name, 'event': 'started',
        'started_monotonic_ns': time.monotonic_ns(), 'started_unix_time_ns': time.time_ns()})
    sync_directory(output)
    value, failure = None, None
    try:
        value = operation()
    except Exception as error:
        failure = error
    finally:
        cost = {'wall_seconds': time.perf_counter()-wall, 'cpu_seconds': time.process_time()-cpu}
    row = {'phase': name, 'event': 'finished', 'cost': cost,
           'status': 'returned' if failure is None else 'raised'}
    if failure is not None:
        row['error'] = {'type': type(failure).__name__, 'message': str(failure),
                        'traceback': ''.join(traceback.format_exception(failure))}
    append(output/'phases.jsonl', row)
    if failure is not None:
        raise failure
    return value


def authenticate(protocol, frozen):
    paths = {key: ROOT/path for key, path in protocol['inputs'].items()}
    for key, path in paths.items():
        if sha(path) != protocol['input_sha256'][key]:
            raise ValueError('sealed input changed: '+key)
    for path, expected in protocol['source_dependencies'].items():
        if sha(ROOT/path) != expected:
            raise ValueError('sealed dependency changed: '+path)
    if any(sha(ROOT/path) != expected for path, expected in frozen['files'].items()):
        raise ValueError('frozen candidate source or input changed')
    required = {str((HERE/name).relative_to(ROOT)) for name in
                ('run.py', 'replay.py', 'certificate.py', 'execute_once.py', 'PROTOCOL.json', 'THEORY.zh-CN.md')}
    required.update(protocol['inputs'].values())
    required.update(protocol['source_dependencies'])
    if set(frozen['files']) != required:
        raise ValueError('freeze must contain the complete exact declared source and input set')
    return paths


def integer_checker():
    path = ROOT/'deepafl_integer_relation_20261206_f0372/integer_relation.py'
    spec = importlib.util.spec_from_file_location('global_frozen_integer_relation', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def save_arrays(path, arrays):
    with path.open('xb') as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())


def execute(output, protocol):
    frozen = json.loads((HERE/'FREEZE.json').read_text())
    paths = phase(output, 'source_authentication', lambda: authenticate(protocol, frozen))
    integer = integer_checker()
    base = integer.base
    dump(output/'run_lock.json', {'freeze_sha256': sha(HERE/'FREEZE.json'), 'files': frozen['files'],
        'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=HERE, text=True).strip(),
        'python': sys.version, 'numpy': np.__version__, 'threadpools': threadpool_info()})
    prepared = phase(output, 'original_input_replay_and_single_materialization', lambda: replay.prepare(protocol, paths))
    arrays = prepared.pop('arrays')
    phase(output, 'replayed_array_persistence', lambda: save_arrays(output/'replayed_inputs_and_candidate.npz', arrays))
    dump(output/'replay_admission.json', prepared)
    if not prepared['admitted']:
        raise ValueError('replay input identity blocker; preserve arrays and do not relax byte equality')
    target_id, candidate_id = prepared['target_digest'], prepared['candidate_digest']

    def produce():
        problems, packets = [], []
        for i in range(4):
            context = {'global_target_digest': target_id, 'client': i,
                       'row_ids': arrays[f'client{i}_ids'].tolist(),
                       'source_scope': 'admitted sealed-recipe research replay, not production authority'}
            p = base.problem(arrays[f'client{i}_F'], arrays[f'client{i}_R'], context)
            a, g = base.exact_statistics(p['f'], p['residual'])
            problems.append(p)
            packets.append(base.packet(p, a, g))
        return problems, packets

    problems, packets = phase(output, 'four_input_profiles_and_exact_statistic_producers', produce)
    batch = {'schema': protocol['schema'], 'freeze_sha256': sha(HERE/'FREEZE.json'),
        'global_target_digest': target_id, 'candidate_digest': candidate_id,
        'clients': [{'client': i, 'input_commitment': p['input_commitment'],
                     'packet_digest': base.digest(packets[i])} for i, p in enumerate(problems)]}
    batch_id = replay.digest(batch)

    def commit():
        dump(output/'target.json', prepared['target'])
        dump(output/'candidate.json', prepared['candidate'])
        for i, p in enumerate(problems):
            dump(output/f'client{i}_input.json', p['input'])
            dump(output/f'client{i}_packet.json', packets[i])
        dump(output/'batch_commitment.json', batch)
        sync_directory(output)

    phase(output, 'four_packet_and_batch_durable_commitment', commit)

    def challenge():
        result = [integer.draw_challenge(p, batch_id) for p in problems]
        for i, value in enumerate(result):
            dump(output/f'client{i}_challenge.json', value)
        sync_directory(output)
        return result

    challenges = phase(output, 'four_postcommit_challenges_and_persistence', challenge)
    verifications = []
    for i, p in enumerate(problems):
        def verify(i=i, p=p):
            value = json.loads((output/f'client{i}_packet.json').read_text())
            return integer.verify(p, value, batch['clients'][i]['packet_digest'], challenges[i], batch_id)
        result = phase(output, f'client{i}_complete_relation_verification', verify)
        dump(output/f'client{i}_verification.json', result)
        verifications.append(result)
        if not result['arithmetic_pass']:
            raise ValueError(f'client{i} relation refused; no redraw or alternate packet')

    def aggregate():
        a_total, g_total = [[0]*24 for _ in range(24)], [[0]*10 for _ in range(24)]
        for i, p in enumerate(problems):
            value = json.loads((output/f'client{i}_packet.json').read_text())
            a, g = base.open_packet(p, value, batch['clients'][i]['packet_digest'])
            for row in range(24):
                for column in range(24):
                    a_total[row][column] += a[row][column]
                for column in range(10):
                    g_total[row][column] += g[row][column]
        return a_total, g_total

    a, g = phase(output, 'reopen_verified_packets_and_exact_global_sum', aggregate)
    dump(output/'aggregate.json', {'target_digest': target_id, 'batch_digest': batch_id,
        'denominator_squared': str(base.DENOMINATOR**2),
        'Az': [[str(x) for x in row] for row in a], 'Gz': [[str(x) for x in row] for row in g],
        'global_gamma_additions': 1, 'client_gamma_additions': 0})
    numeric = phase(output, 'exact_conversion_and_strong_convexity_certificate', lambda: certificate.calculate(
        a, g, [p['residual'] for p in problems], arrays['W'], arrays['Omega'], base.DENOMINATOR, Fraction(100)))
    binding = {'target_digest': target_id, 'candidate_digest': candidate_id, 'batch_digest': batch_id,
        'challenge_sha256': [sha(output/f'client{i}_challenge.json') for i in range(4)],
        'packet_digest': [row['packet_digest'] for row in batch['clients']]}
    dump(output/'certificate.json', {**binding, **numeric['report'],
        'exact_half_gradient': certificate.record_matrix(numeric['g'])})
    raw = phase(output, 'all1077_rows_exact_raw_gradient_crosscheck', lambda: certificate.raw_gradient(
        [p['f'] for p in problems], [p['residual'] for p in problems], numeric['w'], numeric['omega'],
        base.DENOMINATOR, Fraction(100)))
    identical = raw == numeric['g']
    dump(output/'raw_gradient_crosscheck.json', {**binding, 'exact_equal': identical,
        'exact_half_gradient': certificate.record_matrix(raw),
        'scope': 'different full-input association, shared exact matrix primitives; no optimum oracle'})
    if not identical:
        raise ArithmeticError('full raw-input half-gradient differs from statistics path')
    controls = phase(output, 'closed_form_arithmetic_controls', certificate.controls)
    dump(output/'controls.json', controls)
    if not controls['all_pass']:
        raise AssertionError('closed-form arithmetic control failed')
    unchanged = phase(output, 'final_source_authentication', lambda: authenticate(protocol, frozen)) is not None
    report = {'schema': protocol['schema'], **binding, 'rows': [p['n'] for p in problems],
        'global_rows': sum(p['n'] for p in problems), 'replay_admitted': prepared['admitted'],
        'all_four_relations_pass': all(row['arithmetic_pass'] for row in verifications),
        'raw_gradient_exact_equal': identical, 'controls_pass': controls['all_pass'],
        'sources_unchanged': unchanged, 'candidate_accuracy_certified': numeric['report']['accepted_frozen_accuracy_gate'],
        'certificate': numeric['report'], 'false_composed_claim_probability_upper': {'numerator': '4', 'denominator': str(1 << 64)},
        'probability_scope': protocol['statistics']['soundness'], 'scope': protocol['scope'],
        'no_refitting_or_candidate_selection': True, 'hessian_or_inverse_constructed': False}
    dump(output/'report.json', report)
    sync_directory(output)
    return report['candidate_accuracy_certified']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    sync_directory(args.output.parent)
    result = {'exit_code': 1, 'status': 'failed'}
    try:
        protocol = json.loads((HERE/'PROTOCOL.json').read_text())
        with threadpool_limits(limits=1):
            certified = execute(args.output, protocol)
        result = {'exit_code': 0 if certified else 2,
                  'status': 'completed_certified' if certified else 'completed_with_accuracy_blocker'}
    except Exception as error:
        result.update({'error': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()})
        dump(args.output/'failure.json', result)
    result.update({'wall_seconds_including_numeric_imports': time.perf_counter()-START_WALL,
                   'cpu_seconds_including_numeric_imports': time.process_time()-START_CPU})
    dump(args.output/'execution.json', result)
    sync_directory(args.output)
    print(json.dumps(result), flush=True)
    return result['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
