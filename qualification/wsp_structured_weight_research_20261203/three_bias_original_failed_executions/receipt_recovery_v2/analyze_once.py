"""One bounded exact analysis of the already generated two strict problems.

No model forward, value DP, QR, gradient, randomness or checkpoint mutation.
Only the three Q output biases vary in the mathematical restricted family.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse
import hashlib
import itertools
import json
import math
import os
import resource
import signal
import struct
import time


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path):
    data = Path(path).read_bytes()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def exact(value):
    value = F(value)
    return {'numerator_hex': format(value.numerator, 'x'),
            'denominator_hex': format(value.denominator, 'x')}


def save(path, obj):
    data = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    need(Path(path).read_bytes() == data, 'output full readback')


def read_rows(path, expected, work):
    raw = Path(path).read_bytes()
    need({'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} == expected,
         'complete frozen semantic wire identity')
    need(raw[:8] == b'HNPLAN01', 'original native wire magic')
    dimensions, count = struct.unpack_from('<II', raw, 8)
    need(dimensions == 147 and 0 < count <= 2048 and len(raw) == 16 + count * 148 * 8,
         'complete semantic row extent')
    rows = []
    for index in range(count):
        chunk = raw[16 + index * 1184:16 + (index + 1) * 1184]
        values = struct.unpack('<148d', chunk)
        need(all(math.isfinite(x) for x in values), 'finite stored row')
        rhs = F.from_float(values[0])
        coefficients = tuple(F.from_float(values[1 + i]) for i in (48, 97, 146))
        need(all(x in (-1, 0, 1) for x in coefficients), 'literal H49 bias coefficient')
        plus = [i + 1 for i, x in enumerate(coefficients) if x == 1]
        minus = [i + 1 for i, x in enumerate(coefficients) if x == -1]
        need(len(plus) <= 1 and len(minus) <= 1 and plus + minus,
             'one Q or Q-Q difference row; no unsupported zero row')
        a, b = (plus[0] if plus else 0), (minus[0] if minus else 0)
        need(a != b, 'distinct potential nodes')
        rows.append({'a': a, 'b': b, 'rhs': rhs, 'coefficients': coefficients,
                     'source': {'world': Path(path).name.split('.')[0], 'row': index,
                                'row_sha256': hashlib.sha256(chunk).hexdigest()}})
    work['complete_original_rows_read'] += count
    return rows


def collapse(rows, clearance):
    # For each fixed incidence vector retain the greatest RHS, preserving every
    # tied source identity. This is exactly equivalent in the bias-only family.
    edges = {}
    for row in rows:
        key = (row['a'], row['b'])
        rhs = row['rhs'] + clearance
        if key not in edges or rhs > edges[key]['rhs']:
            edges[key] = {**row, 'rhs': rhs, 'max_sources': [row['source']]}
        elif rhs == edges[key]['rhs']:
            edges[key]['max_sources'].append(row['source'])
    return [edges[key] for key in sorted(edges)]


def positive_cycle(edges, work):
    lookup = {(r['a'], r['b']): i for i, r in enumerate(edges)}
    for length in (2, 3, 4):
        for cycle in itertools.permutations(range(4), length):
            if cycle[0] != min(cycle):
                continue
            work['simple_cycles_examined'] += 1
            indices = []
            for position, previous in enumerate(cycle):
                following = cycle[(position + 1) % length]
                key = (following, previous)
                if key not in lookup:
                    break
                indices.append(lookup[key])
            if len(indices) != length:
                continue
            total = sum((edges[i]['rhs'] for i in indices), F(0))
            if total > 0:
                summed = tuple(sum((edges[i]['coefficients'][j] for i in indices), F(0))
                               for j in range(3))
                need(summed == (0, 0, 0), 'exact Farkas coefficient cancellation')
                return {'edge_indices': indices, 'potential_nodes': list(cycle),
                        'multipliers': [exact(1) for _ in indices],
                        'coefficient_sum': [exact(x) for x in summed],
                        'strict_positive_rhs_sum': exact(total)}
    return None


def solve_square(matrix, rhs):
    dimension = len(rhs)
    augmented = [list(row) + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(dimension):
        pivot = next((i for i in range(col, dimension) if augmented[i][col] != 0), None)
        if pivot is None:
            return None
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        divisor = augmented[col][col]
        augmented[col] = [v / divisor for v in augmented[col]]
        for row in range(dimension):
            if row != col:
                factor = augmented[row][col]
                augmented[row] = [x - factor * y for x, y in zip(augmented[row], augmented[col])]
    return [augmented[i][-1] for i in range(dimension)]


def minimum_norm(edges, work):
    # A returned certificate is sufficient by convex KKT, independently of the
    # active-set enumeration. No candidate without that certificate is accepted.
    for count in range(4):
        for subset in itertools.combinations(range(len(edges)), count):
            work['active_subsets_examined'] += 1
            active = [edges[i] for i in subset]
            gram = [[sum((a * b for a, b in zip(left['coefficients'], right['coefficients'])), F(0))
                     for right in active] for left in active]
            multipliers = solve_square(gram, [row['rhs'] for row in active]) if count else []
            if multipliers is None:
                work['singular_active_subsets'] += 1
                continue
            if any(x < 0 for x in multipliers):
                continue
            point = tuple(sum((multipliers[k] * active[k]['coefficients'][j] for k in range(count)), F(0))
                          for j in range(3))
            slacks = [sum((a * x for a, x in zip(row['coefficients'], point)), F(0)) - row['rhs']
                      for row in edges]
            work['exact_collapsed_slack_checks'] += len(edges)
            if any(x < 0 for x in slacks):
                continue
            need(all(slacks[i] == 0 for i in subset), 'active complementarity')
            norm = sum((x * x for x in point), F(0))
            dual = 2 * sum((multipliers[k] * active[k]['rhs'] for k in range(count)), F(0)) - norm
            need(dual == norm, 'exact primal-dual equality for squared norm')
            return point, {
                'active_edge_indices': list(subset), 'nonnegative_multipliers': [exact(x) for x in multipliers],
                'point': [exact(x) for x in point], 'squared_norm': exact(norm),
                'squared_norm_dual_lower_bound': exact(dual), 'all_collapsed_slacks': [exact(x) for x in slacks],
                'stationarity_by_construction': True, 'complementarity_checked': True,
            }
    raise ValueError('no positive cycle but no exact KKT certificate; implementation failure, not infeasibility')


def run_case(name, rows, clearance, radius, work):
    edges = collapse(rows, clearance)
    need(len(edges) <= 12, 'four-node complete difference family')
    summary = {'name': name, 'clearance': exact(clearance), 'original_rows': len(rows),
               'collapsed_edges': [{'a': r['a'], 'b': r['b'], 'rhs': exact(r['rhs']),
                                    'coefficients': [exact(x) for x in r['coefficients']],
                                    'max_sources': r['max_sources']} for r in edges],
               'family': 'only original three Q output biases; all other original parameters fixed'}
    cycle = positive_cycle(edges, work)
    if cycle is not None:
        return {**summary, 'status': 'EXACT_BIAS_FAMILY_INFEASIBLE', 'farkas_positive_cycle': cycle,
                'global_Q147_infeasibility_claimed': False, 'new_checkpoint_created': False}
    point, certificate = minimum_norm(edges, work)
    complete_slacks = [sum((a * x for a, x in zip(row['coefficients'], point)), F(0))
                       - row['rhs'] - clearance for row in rows]
    work['complete_original_slack_checks'] += len(rows)
    need(all(x >= 0 for x in complete_slacks), 'all original rows after lossless collapse')
    squared = sum((x*x for x in point), F(0))
    return {**summary, 'status': 'EXACT_BIAS_MINIMUM_NORM_CERTIFIED', 'minimum_norm_certificate': certificate,
            'within_original_ideal_radius': squared <= radius,
            'minimum_complete_original_slack': exact(min(complete_slacks)),
            'original_radius_squared': exact(radius), 'new_checkpoint_created': False,
            'actual_stored_rounding_and_value_gate_performed': False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    start = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.alarm(20)
    protocol_path = Path(args.protocol)
    protocol_raw = protocol_path.read_bytes()
    protocol_identity = {'bytes': len(protocol_raw), 'sha256': hashlib.sha256(protocol_raw).hexdigest()}
    protocol = json.loads(protocol_raw)
    need(protocol['status'] == 'FROZEN_AFTER_STATIC_REVIEW', 'pre-execution protocol freeze')
    need(pin(__file__) == protocol['source'], 'complete analysis source identity')
    output = Path(args.output)
    output.mkdir(parents=False, exist_ok=False)
    volume = os.statvfs(output)
    need(volume.f_bavail * volume.f_frsize >= 2 * 1024**3, 'actual execution volume free capacity')
    reserve = output / 'receipt-reserve.bin'
    reserve_bytes = hashlib.shake_256(b'hepta-three-bias-exact-v1').digest(1024**2)
    with reserve.open('xb') as stream:
        stream.write(reserve_bytes)
        stream.flush()
        os.fsync(stream.fileno())
    need(reserve.stat().st_blocks * 512 >= len(reserve_bytes) and reserve.read_bytes() == reserve_bytes,
         'physical fsynced/readback receipt reserve')
    work = {key: 0 for key in ('complete_original_rows_read', 'simple_cycles_examined',
            'active_subsets_examined', 'singular_active_subsets', 'exact_collapsed_slack_checks',
            'complete_original_slack_checks')}
    inputs = protocol['inputs']
    for path, expected in inputs.items():
        need(pin(path) == expected, 'complete fixed input pin')
    model = json.loads(Path(protocol['model_path']).read_text())['network']
    q_words = [F.from_float(value) for row in range(3) for value in model['w2'][row] + [model['b2'][row]]]
    need(len(q_words) == 147, 'original source49 Q147 coordinate order')
    radius = sum((x*x for x in q_words), F(0)) / 4
    rows = {name: read_rows(path, inputs[path], work) for name, path in protocol['world_wires'].items()}
    cases = []
    for name, group in (('IID_000', rows['IID_000']), ('IID_001', rows['IID_001']),
                        ('BOTH_ORIGINAL_GOALS', rows['IID_000'] + rows['IID_001'])):
        for clearance in (F(0), F(1, 2**30)):
            cases.append(run_case(name, group, clearance, radius, work))
    need(len(cases) == 6 and work['active_subsets_examined'] <= 1794,
         'complete fixed six cases and analytic work bound')
    for path, expected in inputs.items():
        need(pin(path) == expected, 'input identity after exact analysis')
    need(pin(__file__) == protocol['source'], 'source identity after exact analysis')
    need(pin(protocol_path) == protocol_identity, 'protocol identity after exact analysis')
    reserve.unlink()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = usage.ru_utime + usage.ru_stime
    wall = time.monotonic() - start
    cost_passes = cpu <= 5 and wall <= 10 and children.ru_utime + children.ru_stime == 0
    result = {'schema': 'hepta.three-q-bias.exact-restricted-family.v1',
              'status': 'COMPLETE_ALL_SIX_FIXED_EXACT_CASES' if cost_passes else 'COMPLETE_CASES_RESOURCE_GATE_FAILED', 'cases': cases,
              'work': work, 'source': protocol['source'], 'protocol': protocol_identity,
              'inputs': inputs, 'CPU_seconds_through_snapshot': cpu,
              'main_wall_seconds_through_snapshot': wall,
              'children_CPU_seconds_through_snapshot': children.ru_utime + children.ru_stime,
              'successful_cost_gate_passed': cost_passes,
              'cost_scope': 'CPU includes interpreter imports; main-entry wall excludes startup; final bounded JSON/readback/fsync only excluded.',
              'new_NN_DP_QR_gradient_entropy': 0, 'new_checkpoints_created': 0,
              'all_graphs_previously_seen_development': True,
              'quality_gate_or_native_transaction_executed': False}
    save(output / 'RESULT.json', result)
    directory = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(directory)
    os.close(directory)
    signal.alarm(0)
    print(json.dumps({'status': result['status'], 'result': pin(output / 'RESULT.json'),
                      'cost_CPU_snapshot': cpu, 'cost_main_wall_snapshot': wall,
                      'cost_children_CPU_snapshot': children.ru_utime + children.ru_stime, 'work': work,
                      'case_statuses': [{'name': x['name'], 'clearance': x['clearance'], 'status': x['status']}
                                        for x in cases]}), flush=True)
    need(cost_passes, 'same successful resource gate failed; all six results and observed costs preserved')


if __name__ == '__main__':
    main()
