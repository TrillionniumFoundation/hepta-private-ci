"""Frozen charge-path body projection, on authenticated disclosed full-state DAGs."""
from collections import defaultdict
import copy
from fractions import Fraction as F
import gzip
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import sys
import time
import zipfile

import numpy as np

ARMS = tuple(f'{h}_{b}' for h in ('KEEP', 'B49')
             for b in ('ORIGINAL', 'ZERO_CHARGE', 'CENTER_CHARGE'))
KEEP_SHA = 'b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24'
B49_SHA = '5868f3ed9ea1a3c3a14999f6f03b2c848cdaae2e2b2ececb259005e448db3827'
GRAPH_ARCHIVE_SHA = '5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca'
INPUT_ARCHIVE_SHA = '0a46f8dea913d6de2f690cc348966aef046d3e3a6cb730f8e084936c8d652bfc'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def imports(original):
    sys.path.insert(0, str(original/'source'))
    sys.path.insert(0, str(original/'authenticated_v1/044/outer/source/reference'))
    sys.path.insert(0, str(Path(__file__).parent.parent/'wsp_b49_safe_polytope_20261201'))
    import value_graph
    import data_contract
    import frame_groups
    import world_journal
    from verify import values
    return value_graph, data_contract, frame_groups, world_journal, values


def occupancy(graph, actions):
    out = [F(0)]*len(actions)
    out[graph['initial']] = F(1)
    for i in sorted(range(len(actions)), key=lambda j: graph['states'][j]['tick']):
        action = int(actions[i])
        if action in (1, 2, 3):
            for p, j, _ in graph['edges'][i][action-1]:
                out[j] += out[i]*F(float(p))
    return out


def prepare(original, keep_path, b49_path, output):
    started = time.process_time()
    output.mkdir(exist_ok=False)
    vg, dc, fg, wj, _ = imports(original)
    inputs = {'KEEP': keep_path.read_bytes(), 'B49': b49_path.read_bytes()}
    assert digest(inputs['KEEP']) == KEEP_SHA and digest(inputs['B49']) == B49_SHA
    models = {name: json.loads(gzip.decompress(raw)) for name, raw in inputs.items()}
    assert models['KEEP']['network']['w1'] == models['B49']['network']['w1']
    assert models['KEEP']['network']['b1'] == models['B49']['network']['b1']
    numerator, denominator, frame_pins = F(0), F(0), {}
    for domain in ('IID', 'OOD'):
        raw = (original/f'actual_v1/owner/science/INPUT_frame_{domain}.original').read_bytes()
        _, body = fg.decode(raw, {}, lambda: None)
        prefix = wj.recover(body, {}, lambda: None)['checkpoint']['prefix']
        graph = prefix['graph']
        actions = prefix['raw']['KEEP']['actions']
        d = occupancy(graph, actions)
        numerator += sum((p*F(float(s['charges'])) for p, s in zip(d, graph['states'])), F(0))
        denominator += sum(d, F(0))
        frame_pins[domain] = {'sha256': digest(raw), 'states': len(d)}
    assert denominator > 0
    exact_center = numerator/denominator
    center = float(exact_center)
    w = np.asarray(models['KEEP']['network']['w1'])[:, 3]
    assert np.dot(w, w) > 0
    manifests = {}
    for head in ('KEEP', 'B49'):
        for body in ('ORIGINAL', 'ZERO_CHARGE', 'CENTER_CHARGE'):
            name = f'{head}_{body}'
            before = models[head]
            model = copy.deepcopy(before)
            if body != 'ORIGINAL':
                for j in range(48):
                    if body == 'CENTER_CHARGE':
                        product = float(float(before['network']['w1'][j][3])*center)
                        model['network']['b1'][j] = float(float(before['network']['b1'][j])+product)
                    model['network']['w1'][j][3] = 0.0
            assert model['schema'] == before['schema'] == 'joint-policy-v1'
            assert model['head_dimensions'] == before['head_dimensions'] == [85, 48, 4]
            restored = copy.deepcopy(model)
            for j in range(48):
                restored['network']['w1'][j][3] = before['network']['w1'][j][3]
                restored['network']['b1'][j] = before['network']['b1'][j]
            assert restored == before
            raw = gzip.compress((canonical(model)+'\n').encode(), mtime=0)
            path = output/f'{name}.MODEL.json.gz'
            path.write_bytes(raw)
            displacement = sum(((F(model['network']['w1'][j][3])-F(before['network']['w1'][j][3]))**2+
                                (F(model['network']['b1'][j])-F(before['network']['b1'][j]))**2
                                for j in range(48)), F(0))
            manifests[name] = {'path': path.name, 'bytes': len(raw), 'sha256': digest(raw),
                               'body_delta_norm_squared_exact': str(displacement),
                               'body_delta_norm_display': math.sqrt(float(displacement))}
    result = {'status': 'FROZEN_CHARGE_PROJECTIONS_PREPARED_FROM_OLD_980_ONLY',
              'center_exact': str(exact_center), 'center_binary64': center,
              'center_binary64_hex': center.hex(), 'exact_occupancy_mass': str(denominator),
              'frames': frame_pins, 'models': manifests,
              'original_input_sha256': {'KEEP': KEEP_SHA, 'B49': B49_SHA},
              'protocol_sha256': digest((Path(__file__).parent/'PROTOCOL.json').read_bytes()),
              'source_sha256': digest(Path(__file__).read_bytes()),
              'new_random_worlds': 0, 'training_steps': 0, 'old_128_opened': False,
              'cpu_seconds': time.process_time()-started}
    write_json(output/'PREPARATION.json', result)
    print(json.dumps(result), flush=True)


def group_info(graph, inputs, actions_by_arm):
    groups = defaultdict(list)
    for i, state in enumerate(graph['states']):
        q = dict(state)
        del q['charges']
        groups[canonical(q)].append(i)
    mult = [indices for indices in groups.values()
            if len({float(graph['states'][i]['charges']).hex() for i in indices}) > 1]
    meaningful = [ids for ids in mult if np.ptp(inputs[ids, 3]) > 1e-12]
    failures = 0
    for ids in mult:
        reference = np.delete(inputs[ids[0]], 3).tobytes()
        failures += any(np.delete(inputs[i], 3).tobytes() != reference for i in ids)
    assert failures == 0, 'Removing only charges did not leave identical source features'
    disagreements = {name: sum(len({int(actions[i]) for i in ids}) > 1 for ids in meaningful)
                     for name, actions in actions_by_arm.items()}
    for name in ARMS:
        if not name.endswith('ORIGINAL'):
            assert disagreements[name] == 0
            assert all(len({int(actions_by_arm[name][i]) for i in ids}) == 1 for ids in mult)
    return {'different_charge_groups': len(mult), 'meaningful_charge_span_groups': len(meaningful),
            'states_in_meaningful_groups': sum(map(len, meaningful)),
            'maximum_charge_span': max((float(np.ptp(inputs[ids, 3])) for ids in mult), default=0.),
            'noncharge_feature_bit_mismatches': failures, 'action_disagreement_groups': disagreements}


def evaluate(original, prepared, graph_archive, input_archive, output):
    started = time.process_time()
    output.mkdir(exist_ok=False)
    vg, dc, _, _, values = imports(original)
    assert digest(graph_archive.read_bytes()) == GRAPH_ARCHIVE_SHA
    assert digest(input_archive.read_bytes()) == INPUT_ARCHIVE_SHA
    prep = json.loads((prepared/'PREPARATION.json').read_text())
    assert prep['source_sha256'] == digest(Path(__file__).read_bytes())
    assert prep['protocol_sha256'] == digest((Path(__file__).parent/'PROTOCOL.json').read_bytes())
    models = {}
    for name, pin in prep['models'].items():
        raw = (prepared/pin['path']).read_bytes()
        assert len(raw) == pin['bytes'] and digest(raw) == pin['sha256']
        models[name] = json.loads(gzip.decompress(raw))
    heads = {h: dc.head(models[f'{h}_ORIGINAL']) for h in ('KEEP', 'B49')}
    rows = []
    with zipfile.ZipFile(graph_archive) as gz, zipfile.ZipFile(input_archive) as xz:
        observations = [json.loads(line) for line in gz.read('repair/confirmation/OBSERVATIONS.jsonl').decode().splitlines()]
        assert len(observations) == 128
        for observation in observations:
            ordinal = observation['ordinal']
            prefix = f'repair/confirmation/world_{ordinal:03}/'
            graph_raw = gzip.decompress(gz.read(prefix+'graph.private.json.gz'))
            assert digest(graph_raw) == observation['graph_sha256']
            graph = json.loads(graph_raw)
            with np.load(BytesIO(xz.read(f'world_{ordinal:03}.source.private.npz')), allow_pickle=False) as a:
                X = a['inputs'].copy()
            with np.load(BytesIO(gz.read(prefix+'arrays.private.npz')), allow_pickle=False) as a:
                old_h = a['hidden'].copy()
                old_scores = a['KEEP_scores'].copy()
                old_actions = a['KEEP_actions'].copy()
            assert X.shape == (len(graph['states']), 85)
            assert X[:, 3].tobytes() == np.asarray([s['charges'] for s in graph['states']], dtype=np.float64).tobytes()
            hidden = {body: vg.strict_hidden(models[f'KEEP_{body}'], X)
                      for body in ('ORIGINAL', 'ZERO_CHARGE', 'CENTER_CHARGE')}
            assert hidden['ORIGINAL'].tobytes() == old_h.tobytes()
            scores = {name: vg.strict_scores(heads[name.split('_', 1)[0]], hidden[name.split('_', 1)[1]])[0]
                      for name in ARMS}
            assert scores['KEEP_ORIGINAL'].tobytes() == old_scores.tobytes()
            actions = {name: np.where(graph['masks'], score, -np.inf).argmax(1) for name, score in scores.items()}
            assert actions['KEEP_ORIGINAL'].tobytes() == old_actions.tobytes()
            old_values = values(graph, old_actions)
            per_arm = {}
            saved = {}
            for name in ARMS:
                new = old_values if name == 'KEEP_ORIGINAL' else values(graph, actions[name])
                gain = new[graph['initial']]-old_values[graph['initial']]
                negative_advantages = 0
                for i, a in enumerate(actions[name]):
                    q = F(graph['terminal'][i][int(a)]) if a in (0, 4, 5) else sum(
                        (F(p)*(old_values[j]-F(fee)) for p, j, fee in graph['edges'][i][int(a)-1]), F(0))
                    negative_advantages += int(q < old_values[i])
                per_arm[name] = {'initial_gain_exact': str(gain), 'initial_gain': float(gain),
                                 'worse_value_states': sum(v < b for v, b in zip(new, old_values)),
                                 'negative_KEEP_advantage_states': negative_advantages,
                                 'changed_actions': int(np.sum(actions[name] != old_actions)),
                                 'continuation_or_stopping_changes': sum(int(a != b and (a in (1, 2, 3) or b in (1, 2, 3)))
                                     for a, b in zip(actions[name], old_actions))}
                saved[name+'_actions'] = actions[name]
            controls = {}
            for body, center in (('ZERO_CHARGE', 0.), ('CENTER_CHARGE', prep['center_binary64'])):
                canonical_X = X.copy()
                canonical_X[:, 3] = center
                control_h = vg.strict_hidden(models['KEEP_ORIGINAL'], canonical_X)
                for head in ('KEEP', 'B49'):
                    name = f'{head}_{body}'
                    control_score = vg.strict_scores(heads[head], control_h)[0]
                    control_action = np.where(graph['masks'], control_score, -np.inf).argmax(1)
                    controls[name] = {'maximum_absolute_score_difference': float(np.max(np.abs(control_score-scores[name]))),
                                      'score_words_identical': control_score.tobytes() == scores[name].tobytes(),
                                      'action_disagreements': int(np.sum(control_action != actions[name]))}
            group = group_info(graph, X, actions)
            np.savez_compressed(output/f'world_{ordinal:03}.private.npz', **saved)
            row = {'ordinal': ordinal, 'domain': observation['domain'], 'states': len(X),
                   'graph_sha256': observation['graph_sha256'], 'arms': per_arm,
                   'charge_groups': group, 'no_weight_canonicalization_controls': controls}
            rows.append(row)
    statistics = {}
    for domain in ('IID', 'OOD'):
        selected = [r for r in rows if r['domain'] == domain]
        assert len(selected) == 64
        statistics[domain] = {}
        for name in ARMS:
            gains = [F(r['arms'][name]['initial_gain_exact']) for r in selected]
            statistics[domain][name] = {'n': 64, 'mean_gain': float(sum(gains, F(0))/64),
                'wins': sum(v > 0 for v in gains), 'ties': sum(v == 0 for v in gains), 'losses': sum(v < 0 for v in gains),
                'minimum_gain': float(min(gains)), 'maximum_gain': float(max(gains)),
                'losses_below_minus_005': sum(v < -F(1, 20) for v in gains),
                'worse_value_states': sum(r['arms'][name]['worse_value_states'] for r in selected),
                'negative_KEEP_advantage_states': sum(r['arms'][name]['negative_KEEP_advantage_states'] for r in selected),
                'continuation_or_stopping_changes': sum(r['arms'][name]['continuation_or_stopping_changes'] for r in selected),
                'charge_group_action_disagreements': sum(r['charge_groups']['action_disagreement_groups'][name] for r in selected)}
    result = {'status': 'COMPLETE_FROZEN_SUNK_CHARGE_DISCLOSED_DIAGNOSTIC', 'worlds': 128,
              'states': sum(r['states'] for r in rows), 'statistics': statistics,
              'charge_groups': {k: sum(r['charge_groups'][k] for r in rows) for k in
                                ('different_charge_groups', 'meaningful_charge_span_groups', 'states_in_meaningful_groups', 'noncharge_feature_bit_mismatches')},
              'no_weight_controls': {name: {'maximum_absolute_score_difference': max(r['no_weight_canonicalization_controls'][name]['maximum_absolute_score_difference'] for r in rows),
                    'all_score_words_identical': all(r['no_weight_canonicalization_controls'][name]['score_words_identical'] for r in rows),
                    'action_disagreements': sum(r['no_weight_canonicalization_controls'][name]['action_disagreements'] for r in rows)}
                    for name in ARMS if not name.endswith('ORIGINAL')},
              'preparation_sha256': digest((prepared/'PREPARATION.json').read_bytes()),
              'source_archive_sha256': INPUT_ARCHIVE_SHA, 'graph_archive_sha256': GRAPH_ARCHIVE_SHA,
              'model_manifests': prep['models'], 'center_binary64': prep['center_binary64'],
              'new_random_worlds': 0, 'training_steps': 0, 'old_128_used_to_select_parameters': False,
              'new_cloud_512_used': False, 'population_quality_claim': False, 'adopted': False,
              'exact_policy_DPs': 128*len(ARMS), 'source_work': vg.WORK,
              'cpu_seconds': time.process_time()-started}
    write_json(output/'OBSERVATIONS.private.json', rows)
    write_json(output/'RESULT.json', result)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    command, *args = sys.argv[1:]
    if command == 'prepare':
        prepare(*(Path(x) for x in args))
    elif command == 'evaluate':
        evaluate(*(Path(x) for x in args))
    else:
        raise ValueError('expected prepare or evaluate')
