"""Exact one-step-safe charge quotient programs and finite infeasibility witnesses."""
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np

ARCHIVE_SHA = '5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca'
MODEL_SHA = 'b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24'
ARMS = ('KEEP', 'SAFE_QUOTIENT', 'UNRESTRICTED_ONE_STEP_KEEP_GREEDY', 'FULL_DAG_OPTIMAL')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def key(state):
    future = dict(state)
    del future['charges']
    return canonical(future)


def action_values(graph, values, i):
    result = [None]*6
    for action, legal in enumerate(graph['masks'][i]):
        if legal:
            result[action] = F(graph['terminal'][i][action]) if action in (0, 4, 5) else sum(
                (F(p)*(values[j]-F(fee)) for p, j, fee in graph['edges'][i][action-1]), F(0))
    return result


def evaluate(graph, actions):
    values = [None]*len(actions)
    for i in sorted(range(len(actions)), key=lambda i: (-graph['states'][i]['tick'], -i)):
        action = int(actions[i])
        assert graph['masks'][i][action]
        if action in (0, 4, 5):
            values[i] = F(graph['terminal'][i][action])
        else:
            values[i] = sum((F(p)*(values[j]-F(fee)) for p, j, fee in graph['edges'][i][action-1]), F(0))
    return values


def run(archive, output):
    started = time.process_time()
    output.mkdir(exist_ok=False)
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA
    observations, all_witnesses = [], []
    with zipfile.ZipFile(archive) as z:
        inventory = [json.loads(line) for line in z.read('repair/confirmation/OBSERVATIONS.jsonl').decode().splitlines()]
        assert len(inventory) == 128
        for metadata in inventory:
            ordinal = metadata['ordinal']
            prefix = f'repair/confirmation/world_{ordinal:03}/'
            raw = gzip.decompress(z.read(prefix+'graph.private.json.gz'))
            assert hashlib.sha256(raw).hexdigest() == metadata['graph_sha256']
            graph = json.loads(raw)
            states = graph['states']
            assert len(set(canonical(s) for s in states)) == len(states)
            for i, rows in enumerate(graph['edges']):
                for offset, row in enumerate(rows):
                    assert bool(row) == bool(graph['masks'][i][offset+1])
                    for p, j, fee in row:
                        assert p >= 0 and fee >= 0 and 0 <= j < len(states)
                        assert states[j]['tick'] == states[i]['tick']+1
            with np.load(BytesIO(z.read(prefix+'arrays.private.npz')), allow_pickle=False) as a:
                old_actions = a['KEEP_actions'].copy()
            baseline = evaluate(graph, old_actions)
            q = [action_values(graph, baseline, i) for i in range(len(states))]
            for i, action in enumerate(old_actions):
                assert q[i][int(action)] == baseline[i]
            groups = defaultdict(list)
            for i, state in enumerate(states):
                groups[key(state)].append(i)
            actions = {'KEEP': old_actions, 'SAFE_QUOTIENT': old_actions.copy(),
                       'UNRESTRICTED_ONE_STEP_KEEP_GREEDY': np.array([
                           max((a for a in range(6) if q[i][a] is not None), key=lambda a: (q[i][a], -a))
                           for i in range(len(states))], dtype=np.int64)}
            program_rows, witnesses = [], []
            conflicts, repaired, abstained, multi_charge = 0, 0, 0, 0
            for future_key, members in groups.items():
                assert all(graph['masks'][i] == graph['masks'][members[0]] for i in members)
                has_charge_variants = len({float(states[i]['charges']).hex() for i in members}) > 1
                multi_charge += has_charge_variants
                if len({int(old_actions[i]) for i in members}) == 1:
                    continue
                assert has_charge_variants
                conflicts += 1
                legal = [a for a in range(6) if q[members[0]][a] is not None]
                minimum = {a: min(q[i][a]-baseline[i] for i in members) for a in legal}
                common = [a for a in legal if minimum[a] >= 0]
                entry = {'future_key': future_key, 'members': members,
                         'admitted_exact_state_sha256': [hashlib.sha256(canonical(states[i]).encode()).hexdigest() for i in members]}
                if common:
                    selected = max(common, key=lambda a: (minimum[a], -a))
                    actions['SAFE_QUOTIENT'][members] = selected
                    repaired += 1
                    entry.update(status='UNIFY', action=selected, common_safe_actions=common,
                                 minimum_exact_KEEP_advantage=str(minimum[selected]))
                else:
                    abstained += 1
                    certificate = []
                    for a in legal:
                        witness = next(i for i in members if q[i][a] < baseline[i])
                        certificate.append({'action': a, 'state': witness,
                                            'exact_KEEP_advantage': str(q[witness][a]-baseline[witness])})
                    entry.update(status='ABSTAIN_KEEP', exclusion_witnesses=certificate)
                    witnesses.append({'future_key': future_key, 'members': members, 'exclusion_witnesses': certificate})
                program_rows.append(entry)
            optimal = [None]*len(states)
            optimal_actions = np.zeros(len(states), dtype=np.int64)
            for i in sorted(range(len(states)), key=lambda i: (-states[i]['tick'], -i)):
                row = action_values(graph, optimal, i)
                a = max((a for a in range(6) if row[a] is not None), key=lambda a: (row[a], -a))
                optimal_actions[i], optimal[i] = a, row[a]
            actions['FULL_DAG_OPTIMAL'] = optimal_actions
            values = {'KEEP': baseline, 'FULL_DAG_OPTIMAL': optimal}
            results = {}
            for arm in ARMS:
                if arm not in values:
                    values[arm] = evaluate(graph, actions[arm])
                assert all(v >= b for v, b in zip(values[arm], baseline))
                negative_advantages = sum(q[i][int(a)] < baseline[i] for i, a in enumerate(actions[arm]))
                if arm != 'FULL_DAG_OPTIMAL':
                    assert negative_advantages == 0
                gain = values[arm][graph['initial']]-baseline[graph['initial']]
                results[arm] = {'root_gain_exact': str(gain), 'root_gain': float(gain),
                                'strictly_better_value_states': sum(v > b for v, b in zip(values[arm], baseline)),
                                'changed_actions': int(np.sum(actions[arm] != old_actions)),
                                'negative_KEEP_advantage_states': negative_advantages,
                                'remaining_disagreement_groups': sum(len({int(actions[arm][i]) for i in ids}) > 1 for ids in groups.values())}
            assert results['SAFE_QUOTIENT']['remaining_disagreement_groups'] == abstained
            program = {'schema': 'hepta.closed-world.safe-charge-quotient.v1',
                       'public_schedule_sha256': hashlib.sha256(canonical(graph['public']).encode()).hexdigest(),
                       'checkpoint_sha256': MODEL_SHA, 'graph_sha256': metadata['graph_sha256'],
                       'unknown_state_behavior': 'KEEP', 'rows': program_rows}
            packed = gzip.compress((canonical(program)+'\n').encode(), mtime=0)
            (output/f'world_{ordinal:03}.program.private.json.gz').write_bytes(packed)
            np.savez_compressed(output/f'world_{ordinal:03}.actions.private.npz', **actions)
            observations.append({'ordinal': ordinal, 'domain': metadata['domain'], 'states': len(states),
                                 'future_groups': len(groups), 'multiple_charge_groups': multi_charge,
                                 'conflicting_groups': conflicts, 'repaired_groups': repaired, 'abstained_groups': abstained,
                                 'program_bytes': len(packed), 'program_sha256': hashlib.sha256(packed).hexdigest(),
                                 'graph_sha256': metadata['graph_sha256'], 'results': results})
            all_witnesses.append({'ordinal': ordinal, 'domain': metadata['domain'], 'witnesses': witnesses})
    statistics = {}
    for domain in ('IID', 'OOD'):
        rows = [r for r in observations if r['domain'] == domain]
        assert len(rows) == 64
        statistics[domain] = {}
        for arm in ARMS:
            gains = [F(r['results'][arm]['root_gain_exact']) for r in rows]
            statistics[domain][arm] = {'mean_gain': float(sum(gains, F(0))/64),
                'wins': sum(g > 0 for g in gains), 'ties': sum(g == 0 for g in gains), 'losses': sum(g < 0 for g in gains),
                'minimum_gain': float(min(gains)), 'maximum_gain': float(max(gains)),
                'changed_actions': sum(r['results'][arm]['changed_actions'] for r in rows),
                'remaining_disagreement_groups': sum(r['results'][arm]['remaining_disagreement_groups'] for r in rows),
                'negative_KEEP_advantage_states': sum(r['results'][arm]['negative_KEEP_advantage_states'] for r in rows)}
    result = {'status': 'COMPLETE_EXACT_DISCLOSED_CHARGE_QUOTIENT_DIAGNOSIS', 'worlds': 128,
              'totals': {k: sum(r[k] for r in observations) for k in ('states', 'future_groups', 'multiple_charge_groups', 'conflicting_groups', 'repaired_groups', 'abstained_groups', 'program_bytes')},
              'statistics': statistics, 'all_state_exact_value_noninferiority': True,
              'all_SAFE_QUOTIENT_KEEP_advantages_nonnegative': True,
              'source_graph_reconstruction_cost_included': False,
              'new_worlds': 0, 'training_steps': 0, 'checkpoint_weights_modified': False,
              'new_cloud512_used': False, 'source_archive_sha256': ARCHIVE_SHA,
              'protocol_sha256': hashlib.sha256((Path(__file__).parent/'PROTOCOL.json').read_bytes()).hexdigest(),
              'scope': 'closed disclosed model-law graphs; explicit lookup/control program; no independent population or market guarantee',
              'cpu_seconds': time.process_time()-started}
    for name, data in [('RESULT.json', result), ('OBSERVATIONS.private.json', observations), ('INFEASIBILITY_WITNESSES.private.json', all_witnesses)]:
        (output/name).write_text(json.dumps(data, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    run(*(Path(x) for x in sys.argv[1:]))
