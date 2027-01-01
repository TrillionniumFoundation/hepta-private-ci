"""Allowed support expansion only: no Actor, policy-value DP or risk optimizer."""
from collections import deque
from fractions import Fraction as F
from pathlib import Path
import ctypes
import gzip
import hashlib
import json
import math
import os
import platform
import resource
import sys
import sysconfig
import time
import traceback
import zipfile


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, expected):
    raw = Path(path).read_bytes()
    if pin(raw) != expected:
        raise ValueError('input identity mismatch: ' + str(path))
    return raw


def decode(raw, path):
    return json.loads(gzip.decompress(raw) if str(path).endswith('.gz') else raw)


def expand(world, graph, check_budget, caps):
    if set(world) != {'public', 'states', 'masks', 'root'} or world['root'] != 0:
        raise ValueError('allowed-world schema')
    states, masks = world['states'], world['masks']
    if len(states) != len(masks) or len(graph['edges']) != len(states):
        raise ValueError('state axes')
    raw_edges = []
    formal_edges = zero_edges = 0
    for s, row in enumerate(graph['edges']):
        if len(row) != 3 or len(masks[s]) != 6 or not all(type(x) is bool for x in masks[s]):
            raise ValueError('action axes')
        outgoing = []
        for a, values in enumerate(row, 1):
            if bool(values) != masks[s][a]:
                raise ValueError('continuation legality')
            edges = []
            for p, target, fee in values:
                if not math.isfinite(p) or p < 0 or not math.isfinite(fee) or fee < 0:
                    raise ValueError('nonnegative finite words')
                if not 0 <= target < len(states) or states[target]['tick'] != states[s]['tick'] + 1:
                    raise ValueError('strict time DAG')
                if not 0 <= states[target]['tick'] <= 6:
                    raise ValueError('horizon')
                edges.append((target, F(fee)))
                formal_edges += 1
                zero_edges += p == 0
            if values and sum(F(x[0]) for x in values) <= 0:
                raise ValueError('zero probability row')
            outgoing.append(edges)
        raw_edges.append(outgoing)
    seen = {(0, F(0))}
    queue = deque(seen)
    while queue:
        s, fee = queue.popleft()
        check_budget()
        for values in raw_edges[s]:
            for target, extra in values:
                total = fee + extra
                if max(total.numerator.bit_length(), total.denominator.bit_length()) > caps['fee_bits']:
                    raise ValueError('fee bit cap')
                key = (target, total)
                if key not in seen:
                    seen.add(key)
                    if len(seen) > caps['nodes_per_world']:
                        raise ValueError('augmented node cap')
                    queue.append(key)
    if {s for s, _ in seen} != set(range(len(states))):
        raise ValueError('formal support does not cover full raw state axis')
    nodes = sorted(seen, key=lambda x: (states[x[0]]['tick'], x[0], x[1]))
    indices = {key: i for i, key in enumerate(nodes)}
    atoms = set()
    targets = []
    for s, fee in nodes:
        check_budget()
        if masks[s][0]:
            atoms.add(fee)
        if masks[s][4] or masks[s][5]:
            atoms.update((fee - 1, fee + 1))
        if len(atoms) > caps['loss_atoms_per_world']:
            raise ValueError('loss atom cap')
        targets.append([[indices[(j, fee + f)] for j, f in row] for row in raw_edges[s]])
    return {'nodes': [[s, str(f)] for s, f in nodes], 'targets_by_continuation_123': targets,
            'loss_atoms': list(map(str, sorted(atoms))), 'root': indices[(0, F(0))],
            'max_fee_exact': str(max(f for _, f in nodes)), 'raw_states': len(states),
            'raw_formal_edges': formal_edges, 'raw_zero_probability_edges': zero_edges,
            'zero_probability_edges_retained': True}


def main(root, expected_protocol, entry_context=None):
    root = Path(root).resolve()
    start, cpu = time.monotonic(), time.process_time()
    protocol_raw = (root / 'PREFLIGHT_PROTOCOL_FROZEN.json').read_bytes()
    if hashlib.sha256(protocol_raw).hexdigest() != expected_protocol:
        raise ValueError('frozen protocol identity')
    protocol = json.loads(protocol_raw)
    for name, expected in protocol['files'].items():
        read(root / name, expected)
    manifest_raw = read(root / 'PREFLIGHT_INPUTS.json', protocol['files']['PREFLIGHT_INPUTS.json'])
    manifest = json.loads(manifest_raw)
    caps = protocol['caps']
    profile = {'python': sys.version, 'platform': sys.platform,
               'uname': list(os.uname()), 'float_radix': sys.float_info.radix,
               'float_mant_dig': sys.float_info.mant_dig, 'fegetround': ctypes.CDLL(None).fegetround()}
    if sys.float_info.radix != 2 or sys.float_info.mant_dig != 53 or profile['fegetround'] != 0:
        raise ValueError('nearest-even binary64 word parser required')
    resource.setrlimit(resource.RLIMIT_CPU, (caps['cpu_seconds'], caps['cpu_seconds'] + 1))
    resource.setrlimit(resource.RLIMIT_AS, (caps['memory_bytes'], caps['memory_bytes']))
    resource.setrlimit(resource.RLIMIT_FSIZE, (caps['file_bytes'], caps['file_bytes']))
    output = root / 'preflight'
    output.mkdir(exist_ok=False)
    declared = {str((root / name).resolve()) for name in manifest['inputs']}
    declared.update(str((root / name).resolve()) for name in protocol['files'])
    stdlib = str(Path(sysconfig.get_path('stdlib')).resolve())
    profile['dependency_read_root'] = stdlib
    events, files, rows = [], [], []
    used = 0
    artifact = root.parent / protocol['artifact']
    receipt_path = root.parent / protocol['receipt_artifact']
    entry_start = (entry_context or {}).get('wall_started_monotonic', start)

    def audit(event, args):
        if event != 'open':
            return
        if isinstance(args[0], int):
            raise ValueError('unexpected FD open')
        path = str(Path(args[0]).resolve())
        mode, flags = args[1] or '', args[2]
        writing = any(x in str(mode) for x in 'wax+') or bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
        dependency = path.startswith(stdlib + '/')
        output_path = path.startswith(str(output) + '/')
        allowed = (output_path or path in {str(artifact), str(receipt_path)}) if writing else (
            path in declared or dependency or path in {str(output / r['name']) for r in files}
            or path == str(artifact))
        events.append({'path': path, 'writing': writing, 'dependency': dependency, 'allowed': allowed})
        if not allowed:
            raise ValueError('undeclared open: ' + path)

    def check_budget():
        if time.process_time() > caps['cpu_seconds'] - 2 or time.monotonic() - entry_start > caps['wall_seconds'] - 2:
            raise TimeoutError('budget exhausted before next support operation')

    def save(name, raw, reserve=True):
        nonlocal used
        limit = caps['output_bytes'] - (caps['result_reserve_bytes'] if reserve else 0)
        if used + len(raw) > limit:
            raise ValueError('total output cap')
        p = output / name
        with p.open('xb') as stream:
            stream.write(raw)
        used += len(raw)
        files.append({'name': name, **pin(raw)})

    sys.addaudithook(audit)
    result = {'completed': False, 'protocol': pin(protocol_raw), 'inputs': pin(manifest_raw),
              'profile': profile, 'actor_calls': 0, 'policy_value_DP': 0, 'risk_oracles': 0,
              'baseline_mean_or_CVaR_computations': 0, 'new_worlds': 0, 'gradient_steps': 0,
              'entry_context': entry_context}
    total_nodes = 0
    current_case = None
    try:
        if len(manifest['cases']) != caps['worlds']:
            raise ValueError('frozen case count')
        for case in manifest['cases']:
            current_case = case['index']
            check_budget()
            raw = {key: read(root / name, manifest['inputs'][name]) for key, name in case['files'].items()}
            world = decode(raw['world'], case['files']['world'])
            graph = decode(raw['graph'], case['files']['graph'])
            if len(world['states']) != case['source_case']['states']:
                raise ValueError('case state count')
            for arm in ('e6', 'r3'):
                actions = raw[arm]
                if len(actions) != len(world['states']) or any(a >= 6 or not m[a] for a, m in zip(actions, world['masks'])):
                    raise ValueError('baseline action axes/legality')
            began = time.process_time()
            support = expand(world, graph, check_budget, caps)
            total_nodes += len(support['nodes'])
            if total_nodes > caps['total_nodes']:
                raise ValueError('total augmented node cap')
            support.update({'schema': 'allowed-fee-support-v1', 'case': case,
                            'input_identities': {key: pin(value) for key, value in raw.items()}})
            name = 'case_' + str(case['index']).zfill(4) + '_AUGMENTED.json.gz'
            save(name, gzip.compress(jb(support), mtime=0))
            row = {'index': case['index'], 'source_case': case['source_case'],
                   'nodes': len(support['nodes']), 'loss_atoms': len(support['loss_atoms']),
                   'max_fee_exact': support['max_fee_exact'],
                   'raw_states': support['raw_states'], 'raw_formal_edges': support['raw_formal_edges'],
                   'raw_zero_probability_edges': support['raw_zero_probability_edges'],
                   'construction_cpu_seconds': time.process_time() - began, 'output': name}
            rows.append(row)
            if len(rows) % 25 == 0:
                print(json.dumps({'worlds': len(rows), 'augmented_nodes': total_nodes}), flush=True)
        check_budget()
        result['completed'] = True
    except BaseException as exc:
        result['failure'] = {'case': current_case, 'type': type(exc).__name__, 'message': str(exc),
                             'traceback': traceback.format_exc()}
    result.update({'worlds_completed': len(rows), 'total_augmented_nodes': total_nodes,
                   'cases': rows, 'cpu_seconds_through_summary': time.process_time() - cpu,
                   'wall_seconds_through_summary': time.monotonic() - start,
                   'open_events_before_result': events.copy(), 'bytes_before_result': used})
    save('RESULT.json', jb(result), reserve=False)
    save('OUTPUT_MANIFEST.json', jb(files.copy()), reserve=False)
    with zipfile.ZipFile(artifact, 'x', zipfile.ZIP_STORED, allowZip64=False) as archive:
        for row in files:
            archive.writestr(row['name'], read(output / row['name'],
                             {k: row[k] for k in ('bytes', 'sha256')}))
    if artifact.stat().st_size > caps['file_bytes']:
        raise ValueError('artifact file cap')
    print(json.dumps({'completed': result['completed'], 'worlds': len(rows), 'nodes': total_nodes}), flush=True)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    sys.set_int_max_str_digits(50000)
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
