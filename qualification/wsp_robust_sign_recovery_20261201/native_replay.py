"""Serialize pinned policy graphs and check every Rust bound using Fractions."""
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import time

import numpy as np

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location('exact_replay', HERE / 'replay.py')
exact = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exact)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fraction_record(value):
    lower = float(value)
    if F(lower) > value:
        lower = math.nextafter(lower, -math.inf)
    assert F(lower) <= value
    return {'exact_fraction': [str(value.numerator), str(value.denominator)],
            'downward_binary64': lower}


def world(ordinal, pin):
    directory = exact.CONFIRM / f'world_{ordinal:03}'
    assert digest(directory / 'arrays.private.npz') == pin['arrays_sha256']
    assert digest(directory / 'graph.private.json.gz') == pin['graph_sha256']
    graph = json.loads(gzip.decompress((directory / 'graph.private.json.gz').read_bytes()))
    with np.load(directory / 'arrays.private.npz', allow_pickle=False) as arrays:
        scores = arrays['KEEP_scores'].copy()
        actions = arrays['KEEP_actions'].copy()
    assert np.array_equal(np.where(np.asarray(graph['masks']), scores, -np.inf).argmax(1), actions)
    return graph, scores, actions


def prepare():
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    previous = json.loads((HERE / 'PRE_EXECUTION_SEAL.private.json').read_text())
    original = (HERE / 'INPUT.private.bin').read_bytes()
    total, nr = struct.unpack_from('<II', original, 8)
    rows = np.frombuffer(original, dtype='<f8', offset=16 + nr * 8).reshape(total, 8)
    alphas = protocol['transition_total_variation_radii']
    data = bytearray(b'RGGRAPH2' + struct.pack('<III', 128, total, len(alphas)))
    data.extend(struct.pack('<' + 'd' * len(alphas), *alphas))
    offset = 0
    for ordinal, pin in enumerate(previous['disclosed_input_pins']):
        graph, scores, _ = world(ordinal, pin)
        n = len(scores)
        assert np.array_equal(rows[offset:offset+n, 2:].view(np.uint64), scores.view(np.uint64))
        data.extend(struct.pack('<II', n, graph['initial']))
        for i, node in enumerate(graph['states']):
            mask = sum(int(v) << j for j, v in enumerate(graph['masks'][i]))
            data.extend(struct.pack('<IB8d', node['tick'], mask, *rows[offset+i]))
            for edges in graph['edges'][i]:
                data.extend(struct.pack('<B', len(edges)))
                for probability, successor, _fee in edges:
                    data.extend(struct.pack('<dI', probability, successor))
        offset += n
    assert offset == total
    path = HERE / 'NATIVE_GRAPH.private.bin'
    with path.open('xb') as handle:
        handle.write(data)
    names = ['native_gain.rs', 'native_replay.py', 'RECOVERY_PROTOCOL.json', 'PROTOCOL.json',
             'replay.py', 'NATIVE_GRAPH.private.bin', 'INPUT.private.bin', 'OUTPUT.private.bin']
    seal = {'schema': 'hepta.native-coupled-gain-seal.v2',
            'files': {name: digest(HERE / name) for name in names},
            'original_disclosed_input_pins': previous['disclosed_input_pins'],
            'worlds': 128, 'states': total, 'posterior_radii': protocol['posterior_absolute_error_radii'],
            'transition_radii': alphas, 'acceptance': '0 <= native <= exact Fraction at every state; no tolerance',
            'new_random_worlds': 0, 'new_model_forwards': 0, 'new_weight_edits': 0,
            'prior_lost_native_gain_attempt_outcome': 'UNKNOWN', 'production_adoption': False}
    (HERE / 'NATIVE_GAIN_SEAL.private.json').write_text(json.dumps(seal, indent=2) + '\n')
    print(json.dumps({'states': total, 'graph_bytes': len(data), 'graph_sha256': digest(path)}))


def verify():
    start = time.process_time()
    seal = json.loads((HERE / 'NATIVE_GAIN_SEAL.private.json').read_text())
    for name, expected in seal['files'].items():
        assert digest(HERE / name) == expected
    data = (HERE / 'NATIVE_BOUNDS.private.bin').read_bytes()
    assert data[:8] == b'RGBOUND2'
    nw, total, nr, na = struct.unpack_from('<IIII', data, 8)
    assert nw == 128 and total == seal['states']
    radii = struct.unpack_from('<' + 'd' * nr, data, 24)
    alphas = struct.unpack_from('<' + 'd' * na, data, 24 + 8 * nr)
    assert list(radii) == seal['posterior_radii'] and list(alphas) == seal['transition_radii']
    at = 24 + 8 * (nr + na)
    assert len(data) == at + 8 * nr * na * total
    native = np.frombuffer(data, dtype='<f8', offset=at).reshape(nr, na, total)
    assert np.isfinite(native).all() and (native >= 0).all()
    sign = (HERE / 'OUTPUT.private.bin').read_bytes()
    sign_base = 16 + 8 * nr
    allowance = F(json.loads((HERE / 'PROTOCOL.json').read_text())['terminal_reward_rounding_allowance'])
    rows = []
    checked = 0
    maximum_gap = F(0)
    offset = 0
    for ordinal, pin in enumerate(seal['original_disclosed_input_pins']):
        graph, scores, actions = world(ordinal, pin)
        n = len(scores)
        order = sorted(range(n), key=lambda i: (graph['states'][i]['tick'], i), reverse=True)
        masks = np.asarray(graph['masks'], dtype=bool)
        for ri, radius in enumerate(radii):
            lower_terminal = [F(0)] * n
            for i in range(n):
                lo, hi, *new_scores, flag = struct.unpack_from('<8dB', sign, sign_base + 65*(ri*total+offset+i))
                action = int(np.where(masks[i], new_scores, -np.inf).argmax())
                if action != actions[i]:
                    assert action in (4, 5) and flag == 1
                    margin = 4*F(lo)-2 if action == 5 else 2-4*F(hi)
                    assert margin > allowance
                    lower_terminal[i] = margin - allowance
            for ai, alpha in enumerate(alphas):
                lower = lower_terminal.copy()
                for i in order:
                    old = int(actions[i])
                    if old in (1, 2, 3):
                        entries = graph['edges'][i][old-1]
                        lower[i] = exact.row_min([F(e[0]) for e in entries], [lower[e[1]] for e in entries], F(alpha))
                    value = F(float(native[ri, ai, offset+i]))
                    assert F(0) <= value <= lower[i], (ordinal, ri, ai, i, value, lower[i])
                    maximum_gap = max(maximum_gap, lower[i] - value)
                    checked += 1
                root = graph['initial']
                rows.append({'ordinal': ordinal, 'domain': 'IID' if ordinal < 64 else 'OOD',
                    'posterior_radius': radius, 'transition_radius': alpha,
                    'native_root_lower': float(native[ri, ai, offset+root]),
                    'exact_root_lower_fraction': [str(lower[root].numerator), str(lower[root].denominator)]})
        offset += n
    assert offset == total and checked == nr * na * total
    summaries = []
    for domain in ('IID', 'OOD'):
        for radius in radii:
            for alpha in alphas:
                population = [r for r in rows if r['domain'] == domain and r['posterior_radius'] == radius and r['transition_radius'] == alpha]
                assert len(population) == 64
                nmean = sum((F(r['native_root_lower']) for r in population), F(0)) / 64
                emean = sum((F(*map(int, r['exact_root_lower_fraction'])) for r in population), F(0)) / 64
                summaries.append({'domain': domain, 'posterior_radius': radius, 'transition_radius': alpha,
                    'native_mean': fraction_record(nmean), 'exact_mean': fraction_record(emean),
                    'positive_native_worlds': sum(r['native_root_lower'] > 0 for r in population)})
    result = {'schema': 'hepta.native-gain-all-state-verification.v2', 'status': 'PASS',
              'worlds': nw, 'states': total, 'state_radius_pair_checks': checked,
              'maximum_state_bound_gap_display': float(maximum_gap),
              'verifier_cpu_seconds': time.process_time()-start,
              'native_output_sha256': digest(HERE / 'NATIVE_BOUNDS.private.bin'),
              'native_source_sha256': seal['files']['native_gain.rs'],
              'summary': summaries, 'gross_utility_only': True, 'calibrated_market_uncertainty': False,
              'future_world_distribution_calibrated': False, 'net_utility_guarantee': False,
              'new_model_forwards': 0, 'new_training_steps': 0, 'production_adoption': False}
    (HERE / 'NATIVE_GAIN_OBSERVATIONS.private.json').write_text(json.dumps(rows, indent=2)+'\n')
    (HERE / 'NATIVE_GAIN_RESULT.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k != 'summary'}))


if __name__ == '__main__':
    {'prepare': prepare, 'verify': verify}[sys.argv[1]]()
