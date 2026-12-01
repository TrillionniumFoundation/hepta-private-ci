"""Independent recursive exact validation of the existing fifteenth-arm score words."""
from fractions import Fraction as F
from functools import lru_cache
import gzip
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import sys
import time
import zipfile

import numpy as np


def values(graph, actions):
    @lru_cache(None)
    def visit(i):
        action = int(actions[i]); assert graph['masks'][i][action]
        if action in (0, 4, 5): return F(graph['terminal'][i][action])
        value = F(0)
        for probability, child, fee in graph['edges'][i][action-1]:
            assert probability >= 0 and fee >= 0 and graph['states'][child]['tick'] > graph['states'][i]['tick']
            value += F(probability)*(visit(child)-F(fee))
        return value
    return [visit(i) for i in range(len(actions))]


def run(root):
    started = time.process_time(); folder = root/'appendix_v1'
    raw = (folder/'B49_APPENDIX_RAW.zip').read_bytes()
    receipt = json.loads((folder/'COMPLETE_FETCH.json').read_text())
    assert len(raw) == receipt['bytes'] and hashlib.sha256(raw).hexdigest() == receipt['sha256']
    original = root/'analysis_v1/aggregate'
    total = 0; actions_checked = 0; all_gains = {'IID': [], 'OOD': []}
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        result = json.loads(archive.read('RESULT.json'))
        observations = json.loads(archive.read('OBSERVATIONS.private.json'))
        protocol = json.loads(archive.read('REGISTERED_PROTOCOL.json'))
        manifest = json.loads(archive.read('MANIFEST.json'))
        assert len(observations) == 512 and [x['ordinal'] for x in observations] == list(range(512))
        for name, pin in manifest.items():
            data = archive.read(name)
            assert len(data) == pin['bytes'] and hashlib.sha256(data).hexdigest() == pin['sha256']
        assert hashlib.sha256(archive.read('B49_ACTION_REPAIR.MODEL.json.gz')).hexdigest() == protocol['checkpoint_sha256']
        for row in observations:
            i = row['ordinal']; current = original/f'world_{i:03}'
            graph_raw = gzip.decompress((current/'graph.private.json.gz').read_bytes())
            assert hashlib.sha256(graph_raw).hexdigest() == row['graph_sha256']
            graph = json.loads(graph_raw)
            with np.load(current/'inputs.private.npz', allow_pickle=False) as saved:
                old_scores = saved['KEEP_scores'].copy()
            with np.load(current/'evaluations.private.npz', allow_pickle=False) as saved:
                old_actions, old_values = saved['KEEP_actions'].copy(), saved['KEEP_values'].copy()
            with np.load(BytesIO(archive.read(f'world_{i:03}.private.npz')), allow_pickle=False) as saved:
                new_scores, actions, new_values = (saved[k].copy() for k in ('scores', 'actions', 'values'))
            assert new_scores[:, :4].tobytes() == old_scores[:, :4].tobytes()
            assert np.array_equal(np.where(graph['masks'], new_scores, -np.inf).argmax(1), actions)
            assert np.array_equal(np.where(graph['masks'], old_scores, -np.inf).argmax(1), old_actions)
            old = values(graph, old_actions); new = values(graph, actions)
            assert all(float(v) == saved for v, saved in zip(old, old_values))
            assert all(float(v) == saved for v, saved in zip(new, new_values))
            gain = new[graph['initial']]-old[graph['initial']]
            assert gain == F(row['root_gain_exact']) and float(gain) == row['root_gain']
            assert sum(v < b for v, b in zip(new, old)) == row['worse_value_states']
            assert int(np.sum(actions != old_actions)) == row['changed_actions']
            negative = 0
            for state, action in enumerate(actions):
                q = F(graph['terminal'][state][action]) if int(action) in (0, 4, 5) else sum(
                    (F(p)*(old[j]-F(fee)) for p, j, fee in graph['edges'][state][int(action)-1]), F(0))
                negative += int(q < old[state])
            assert negative == row['negative_KEEP_advantage_states']
            all_gains[row['domain']].append(gain); total += len(actions); actions_checked += 2*len(actions)
    for domain, gains in all_gains.items():
        assert len(gains) == 256
        stats = result['statistics'][domain]
        assert str(sum(gains, F(0))/256) == stats['mean_gain_exact']
        assert math.fsum(float(g) for g in gains)/256 == stats['mean_gain']
        assert sum(g < 0 for g in gains) == stats['losses']
        assert sum(g < -F(1, 20) for g in gains) == stats['declines_below_minus_0_05']
        assert float(min(gains)) == stats['minimum_gain'] and float(max(gains)) == stats['maximum_gain']
        lower = stats['mean_gain']-protocol['bound'][domain]*math.sqrt(2*math.log(200)/256)
        assert lower == stats['paired_Hoeffding_lower_alpha_0_005']
    assert total == result['states'] == 231918
    assert result['positive_mean_gate'] is False and result['adopted'] is False
    verification = {'status': 'INDEPENDENT_PRE_REGISTERED_B49_APPENDIX_EXACT_READBACK_PASS',
        'worlds': 512, 'states': total, 'exact_recursive_policy_DP_passes': 1024,
        'captured_actual_score_action_and_value_pairs': actions_checked,
        'all_Q147_score_words_preserved': True, 'all_negative_advantage_and_value_counts_verified': True,
        'all_per_world_and_domain_mean_gains_verified_exactly': True,
        'original_checkpoint_gzip_sha256': protocol['checkpoint_sha256'],
        'raw_appendix_archive_sha256': receipt['sha256'], 'positive_mean_gate': False, 'adopted': False,
        'new_random_worlds': 0, 'new_parameters_or_thresholds': 0, 'H_neural_exp_forward_reexecuted': False,
        'neural_word_origin': 'Source-pinned actual same-Colab execution and immutable artifact receipt; H checks captured words and exact policy semantics.',
        'cpu_seconds': time.process_time()-started}
    with (folder/'INDEPENDENT_READBACK.json').open('x') as out:
        json.dump(verification, out, indent=2); out.write('\n'); out.flush(); os.fsync(out.fileno())
    print(json.dumps(verification), flush=True)


if __name__ == '__main__':
    run(Path(sys.argv[1]))
