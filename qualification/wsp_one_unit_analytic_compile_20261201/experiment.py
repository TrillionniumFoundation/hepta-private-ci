"""Compile the existing analytic probability into one existing tanh unit.

Disclosed-world diagnosis, not a new holdout or a constrained-budget winner.
"""
from copy import deepcopy
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import sys
import time
import zipfile

import numpy as np

HERE = Path(__file__).parent
ROOT = HERE.parent
BASE = ROOT / 'neuron_cloud_confirmation_b/input/candidates/KEEP.MODEL.json.gz'
ARCHIVE = ROOT / 'Hepta_Analytic_Belief_Native_Program_20261201.zip'
GRAPH_ROOT = Path('/tmp/hepta-wsp-3fa/neuron/advantage_confirmation_v1')
ORACLE = ROOT / 'neuron_audit_repo/qualification/wsp_robust_actual_replay_20261201/validate.py'
ARMS = ('KEEP', 'PRUNE_Q', 'REWIRE_UNIT', 'COMPILE_B')
EXPECTED_ARCHIVE = '0a46f8dea913d6de2f690cc348966aef046d3e3a6cb730f8e084936c8d652bfc'
EXPECTED_ORACLE = 'c03df07b0595f043c31b3bf8309d3ccc15ca7733663ab7306188d7702e552449'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_new(name, value):
    with (HERE / name).open('x') as f:
        json.dump(value, f, indent=2)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def vector(model):
    return np.concatenate([np.asarray(model['network'][k], dtype=np.float64).ravel()
                           for k in ('w1', 'b1', 'w2', 'b2')])


def prepare():
    raw = BASE.read_bytes()
    base = json.loads(gzip.decompress(raw))
    assert base['family'] == 'renewal' and base['fit'] == 53
    assert base['head_dimensions'] == [85, 48, 4]
    assert vector(base).size == 4324
    weights = np.asarray(base['network']['w2'], dtype=np.float64)
    selection = np.max(np.abs(weights[:3]), axis=0)
    unit = int(np.argmin(selection))
    models = {'KEEP': base}
    m = deepcopy(base)
    for q in range(3):
        m['network']['w2'][q][unit] = 0.0
    models['PRUNE_Q'] = m
    m = deepcopy(m)
    m['network']['w1'][unit] = [0.0] * 85
    m['network']['w1'][unit][83] = 1.0
    m['network']['b1'][unit] = -0.5
    models['REWIRE_UNIT'] = m
    m = deepcopy(m)
    m['network']['w2'][3] = [0.0] * 48
    m['network']['w2'][3][unit] = 4.0
    m['network']['b2'][3] = 0.0
    models['COMPILE_B'] = m
    records = {}
    for arm, model in models.items():
        data = gzip.compress(canonical(model), mtime=0)
        path = HERE / (arm + '.MODEL.private.json.gz')
        with path.open('xb') as f:
            f.write(data)
        a, b = vector(base), vector(model)
        diff = [F(float(y)) - F(float(x)) for x, y in zip(a, b)]
        squared = sum((d*d for d in diff), F(0))
        assert model['core'] == base['core'] and model['confusion'] == base['confusion']
        records[arm] = {'file': path.name, 'sha256': sha(data), 'network_parameters': 4324,
                        'changed_f64_words': int(np.sum(a.view(np.uint64) != b.view(np.uint64))),
                        'delta_l2_display': math.sqrt(float(squared)),
                        'delta_l2_squared_exact': [str(squared.numerator), str(squared.denominator)],
                        'physical_core_unchanged': True}
    boundary = []
    for p in (0.0, math.nextafter(0.5, -math.inf), 0.5, math.nextafter(0.5, math.inf), 1.0):
        h = float(np.tanh(p-0.5))
        probability = float(1/(1+np.exp(-4*h)))
        boundary.append({'input_probability': p, 'tanh_unit': h,
                         'compiled_probability': probability,
                         'input_side': int(np.sign(p-0.5)),
                         'output_side': int(np.sign(probability-0.5))})
    seal = {'schema': 'hepta.one-unit-analytic-belief.preparation.v1',
            'source_sha256': sha(Path(__file__).read_bytes()),
            'protocol_sha256': sha((HERE/'PROTOCOL.json').read_bytes()),
            'base_gzip_sha256': sha(raw), 'base_core_sha256': sha(canonical(base['core'])),
            'selection': 'argmin_j max_a_in_1_2_3 abs(W2[a,j]); first index tie-break; weights only',
            'selected_hidden_unit': unit, 'q_pruning_bound_real_arithmetic': float(selection[unit]),
            'candidates': records, 'floating_point_boundary_cases': boundary,
            'same_architecture': True, 'old_0_67156_norm_budget_claim': False,
            'analytic_core_changes': 0, 'training_steps': 0,
            'disclosed_worlds_evaluated_before_seal': 0, 'production_adoption': False}
    write_new('PREPARATION.private.json', seal)
    print(json.dumps(seal))


def forward(model, X):
    n = {k: np.asarray(v, dtype=np.float64) for k, v in model['network'].items()}
    H = np.ones((len(X), 49))
    for lo in range(0, len(X), 128):
        hi = min(lo+128, len(X))
        H[lo:hi, :48] = np.tanh((X[lo:hi, None, :] * n['w1'][None, :, :]).sum(-1) + n['b1'])
    rows = np.column_stack((n['w2'], n['b2']))
    logits = np.empty((len(X), 4))
    for lo in range(0, len(X), 256):
        logits[lo:lo+256] = (H[lo:lo+256, None, :] * rows[None, :, :]).sum(-1)
    belief = 1/(1+np.exp(-np.clip(logits[:, 3], -700, 700)))
    scores = np.column_stack((np.zeros(len(X)), logits[:, :3], 1-2*belief, 2*belief-1))
    assert np.isfinite(scores).all()
    return H, scores, belief


def check_input_binding(graph, inp, source_record):
    X = inp['inputs']
    assert sha(X.tobytes()) == source_record['input_sha256']
    assert len(X) == source_record['states'] == len(graph['states'])
    public, physical = graph['public'], {}
    reverse = {}
    for index, state in enumerate(graph['states']):
        assert canonical(state).decode() == graph['keys'][index]
        pending = state['pending']
        row = [state['tick']/6, state['budget']/3, state['elapsed']/9, state['charges'],
               float(state['broken']), float(pending is not None),
               (pending['due_tick']-state['tick'])/2 if pending else 0.,
               state['last_symbol'], state['last_reliability'], public['latency_price'],
               public['repair_price'], public['failure_probability']]
        for i in range(6):
            row += [public['duration'][i]/2, public['reliability'][i],
                    public['read_price'][i], public['read_delay'][i]/2]
        row += public['drive'] + [public['prior_distance']]
        assert np.array_equal(np.asarray(row).view(np.uint64), X[index,:43].view(np.uint64))
        key = canonical([state['tick'], [(h['observation_tick'], h['observation'], h['reliability']) for h in state['history']]])
        cache_index = int(inp['state_key'][index])
        if cache_index in physical:
            old_key, old_index = physical[cache_index]
            assert key == old_key
            assert np.array_equal(X[index,43:].view(np.uint64), X[old_index,43:].view(np.uint64))
        else:
            assert key not in reverse
            physical[cache_index] = key, index
            reverse[key] = cache_index
    assert len(physical) == source_record['physical_keys']


def run():
    start = time.process_time()
    seal = json.loads((HERE/'PREPARATION.private.json').read_bytes())
    assert sha(Path(__file__).read_bytes()) == seal['source_sha256']
    assert sha((HERE/'PROTOCOL.json').read_bytes()) == seal['protocol_sha256']
    assert sha(ARCHIVE.read_bytes()) == EXPECTED_ARCHIVE
    oracle_bytes = ORACLE.read_bytes()
    assert sha(oracle_bytes) == EXPECTED_ORACLE
    spec = importlib.util.spec_from_file_location('exact_frozen_policy_oracle', ORACLE)
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    models = {}
    for arm, record in seal['candidates'].items():
        raw = (HERE/record['file']).read_bytes()
        assert sha(raw) == record['sha256']
        models[arm] = json.loads(gzip.decompress(raw))
    write_new('EXECUTION_INTENT.private.json', {'status': 'STARTED', 'clock': time.time(),
              'source_sha256': seal['source_sha256'], 'new_random_worlds': 0})
    records, total_states, bitwise_checks = [], 0, 0
    unit = seal['selected_hidden_unit']
    output = HERE/'observations'
    output.mkdir(exist_ok=False)
    with zipfile.ZipFile(ARCHIVE) as z:
        source_records = json.loads(z.read('SOURCE_ROWS.private.json'))
        for ordinal in range(128):
            directory = GRAPH_ROOT / f'world_{ordinal:03d}'
            graph_raw = (directory/'graph.private.json.gz').read_bytes()
            graph = json.loads(gzip.decompress(graph_raw))
            arr_raw = (directory/'arrays.private.npz').read_bytes()
            original = np.load(io.BytesIO(arr_raw), allow_pickle=False)
            input_raw = z.read(f'world_{ordinal:03d}.source.private.npz')
            inp = np.load(io.BytesIO(input_raw), allow_pickle=False)
            assert source_records[ordinal]['world'] == ordinal
            check_input_binding(graph, inp, source_records[ordinal])
            X, masks = inp['inputs'], np.asarray(graph['masks'], dtype=bool)
            assert X.shape == (len(graph['states']), 85)
            assert masks[:, [0,4,5]].all()
            root, n = graph['initial'], len(X)
            total_states += n
            values, actions, scores, probabilities = {}, {}, {}, {}
            saved = {}
            for arm in ARMS:
                H, score, belief = forward(models[arm], X)
                if arm == 'KEEP':
                    assert np.array_equal(H.view(np.uint64), original['hidden'].view(np.uint64))
                    assert np.array_equal(score.view(np.uint64), original['KEEP_scores'].view(np.uint64))
                    bitwise_checks += H.size + score.size
                scores[arm], probabilities[arm] = score, belief
                actions[arm] = np.where(masks, score, -np.inf).argmax(1).astype(np.uint8)
                values[arm] = oracle.exact_values(graph, actions[arm])
                saved[arm+'_scores'] = score
                saved[arm+'_actions'] = actions[arm]
            # With the Q column disconnected, rewiring and replacing B must not alter Q.
            assert np.array_equal(scores['PRUNE_Q'][:, :4].view(np.uint64), scores['REWIRE_UNIT'][:, :4].view(np.uint64))
            assert np.array_equal(scores['PRUNE_Q'][:, :4].view(np.uint64), scores['COMPILE_B'][:, :4].view(np.uint64))
            control_belief = 1/(1+np.exp(-4*np.tanh(X[:, 83]-0.5)))
            assert np.array_equal(probabilities['COMPILE_B'].view(np.uint64), control_belief.view(np.uint64))
            np.savez_compressed(output/f'world_{ordinal:03d}.npz', **saved)
            world = {'ordinal': ordinal, 'domain': 'IID' if ordinal < 64 else 'OOD',
                     'states': n, 'graph_sha256': sha(graph_raw), 'old_arrays_sha256': sha(arr_raw),
                     'source_input_sha256': sha(input_raw), 'arms': {}}
            for arm in ARMS:
                delta = [v-b for v,b in zip(values[arm], values['KEEP'])]
                d = delta[root]
                old_terminal = np.isin(actions['KEEP'], [0,4,5])
                new_terminal = np.isin(actions[arm], [0,4,5])
                predicted_terminal = np.argmax(scores[arm][:, [0,4,5]], axis=1)
                true_terminal = np.asarray(graph['terminal'])[:, [0,4,5]]
                rank_gap = true_terminal.max(1)-true_terminal[np.arange(n), predicted_terminal]
                world['arms'][arm] = {'root_gain_display': float(d),
                    'root_gain_exact': [str(d.numerator), str(d.denominator)],
                    'all_state_negative': sum(v < 0 for v in delta),
                    'minimum_state_gain_display': float(min(delta)),
                    'changed_actions': int(np.sum(actions[arm] != actions['KEEP'])),
                    'stop_continue_changes': int(np.sum(old_terminal != new_terminal)),
                    'terminal_rank_losses': int(np.sum(rank_gap > 0)),
                    'maximum_terminal_rank_gap': float(rank_gap.max()),
                    'belief_mse_unweighted': float(np.mean((probabilities[arm]-np.asarray(graph['posterior']))**2))}
            write_new('observations/'+f'world_{ordinal:03d}.json', world)
            records.append(world)
    summary = []
    for domain in ('IID', 'OOD'):
        group = [r for r in records if r['domain'] == domain]
        for arm in ARMS:
            gains = [F(*map(int, r['arms'][arm]['root_gain_exact'])) for r in group]
            mean = sum(gains, F(0))/len(gains)
            summary.append({'domain': domain, 'arm': arm, 'mean_gain_display': float(mean),
                 'mean_gain_exact': [str(mean.numerator), str(mean.denominator)],
                 'win_tie_loss': [sum(v>0 for v in gains), sum(v==0 for v in gains), sum(v<0 for v in gains)],
                 'worst_root_gain': float(min(gains)),
                 'all_state_negative': sum(r['arms'][arm]['all_state_negative'] for r in group),
                 'stop_continue_changes': sum(r['arms'][arm]['stop_continue_changes'] for r in group),
                 'terminal_rank_losses': sum(r['arms'][arm]['terminal_rank_losses'] for r in group)})
    result = {'schema': 'hepta.one-unit-analytic-belief.actual-diagnosis.v1',
              'status': 'COMPLETE_DIAGNOSTIC_NOT_PROMOTED', 'states': total_states, 'worlds': 128,
              'forward_rows': 4*total_states, 'forward_calls': 512, 'exact_policy_DPs': 512,
              'original_forward_word_checks': bitwise_checks,
              'external_same_formula_control_belief_bitwise_equal': True,
              'old_0_67156_norm_budget_claim': False, 'new_holdout_worlds': 0,
              'training_steps': 0, 'cpu_seconds': time.process_time()-start,
              'production_adoption': False, 'summary': summary}
    write_new('RESULT.private.json', result)
    print(json.dumps(result))


if __name__ == '__main__':
    {'prepare': prepare, 'run': run}[sys.argv[1]]()
