"""Reload all six actual checkpoints and independently verify recursive exact DAG values."""
from fractions import Fraction
from functools import lru_cache
import copy
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np


def run(original, prepared, graph_archive, source_archive):
    started = time.process_time()
    sys.path.insert(0, str(original/'authenticated_v1/044/outer/source/reference'))
    import value_graph as vg
    import data_contract as dc
    prep = json.loads((prepared/'PREPARATION.json').read_text())
    observations = json.loads((prepared/'evaluation/OBSERVATIONS.private.json').read_text())
    models = {}
    for arm, item in prep['models'].items():
        raw = (prepared/item['path']).read_bytes()
        assert len(raw) == item['bytes'] and hashlib.sha256(raw).hexdigest() == item['sha256']
        models[arm] = json.loads(gzip.decompress(raw))
    center = prep['center_binary64']
    for arm, model in models.items():
        head, body = arm.split('_', 1)
        parent = models[head+'_ORIGINAL']
        reverted = copy.deepcopy(model)
        for i in range(48):
            if body != 'ORIGINAL':
                assert np.float64(model['network']['w1'][i][3]).tobytes() == np.float64(0.).tobytes()
                expected_bias = parent['network']['b1'][i]
                if body == 'CENTER_CHARGE':
                    expected_bias += parent['network']['w1'][i][3]*center
                assert np.float64(expected_bias).tobytes() == np.float64(model['network']['b1'][i]).tobytes()
            reverted['network']['w1'][i][3] = parent['network']['w1'][i][3]
            reverted['network']['b1'][i] = parent['network']['b1'][i]
        assert reverted == parent
    checked_actions = 0
    exact_dps = 0
    root_gains = {arm: [] for arm in models}
    with zipfile.ZipFile(graph_archive) as graph_zip, zipfile.ZipFile(source_archive) as source_zip:
        for record in observations:
            ordinal = record['ordinal']
            graph_raw = gzip.decompress(graph_zip.read(f'repair/confirmation/world_{ordinal:03}/graph.private.json.gz'))
            assert hashlib.sha256(graph_raw).hexdigest() == record['graph_sha256']
            graph = json.loads(graph_raw)
            with np.load(BytesIO(source_zip.read(f'world_{ordinal:03}.source.private.npz')), allow_pickle=False) as a:
                inputs = a['inputs'].copy()
            actions_by_arm = {}
            with np.load(prepared/f'evaluation/world_{ordinal:03}.private.npz', allow_pickle=False) as a:
                for arm in models:
                    actions_by_arm[arm] = a[arm+'_actions'].copy()
            values_by_arm = {}
            for arm, model in models.items():
                hidden = vg.strict_hidden(model, inputs)
                scores = vg.strict_scores(dc.head(model), hidden)[0]
                actual = np.where(graph['masks'], scores, -np.inf).argmax(1)
                assert np.array_equal(actual, actions_by_arm[arm])
                checked_actions += len(actual)

                @lru_cache(None)
                def visit(i):
                    action = int(actual[i])
                    assert graph['masks'][i][action]
                    if action in (0, 4, 5):
                        return Fraction(graph['terminal'][i][action])
                    value = Fraction(0)
                    for p, j, cost in graph['edges'][i][action-1]:
                        assert p >= 0 and graph['states'][j]['tick'] > graph['states'][i]['tick']
                        value += Fraction(p)*(visit(j)-Fraction(cost))
                    return value

                values_by_arm[arm] = [visit(i) for i in range(len(actual))]
                exact_dps += 1
            base = values_by_arm['KEEP_ORIGINAL']
            for arm, values in values_by_arm.items():
                actual = actions_by_arm[arm]
                exact_gain = values[graph['initial']]-base[graph['initial']]
                assert str(exact_gain) == record['arms'][arm]['initial_gain_exact']
                assert sum(v < b for v, b in zip(values, base)) == record['arms'][arm]['worse_value_states']
                negative = 0
                for i, action in enumerate(actual):
                    q = Fraction(graph['terminal'][i][int(action)]) if action in (0, 4, 5) else sum(
                        (Fraction(p)*(base[j]-Fraction(fee)) for p, j, fee in graph['edges'][i][int(action)-1]), Fraction(0))
                    negative += q < base[i]
                assert negative == record['arms'][arm]['negative_KEEP_advantage_states']
                root_gains[arm].append({'domain': record['domain'], 'exact': exact_gain})
    reported = json.loads((prepared/'evaluation/RESULT.json').read_text())
    for domain in ('IID', 'OOD'):
        for arm in models:
            selected = [r['exact'] for r in root_gains[arm] if r['domain'] == domain]
            summary = reported['statistics'][domain][arm]
            assert len(selected) == 64
            assert float(sum(selected, Fraction(0))/64) == summary['mean_gain']
            assert sum(v > 0 for v in selected) == summary['wins']
            assert sum(v == 0 for v in selected) == summary['ties']
            assert sum(v < 0 for v in selected) == summary['losses']
    result = {'status': 'INDEPENDENT_CHARGE_PROJECTION_READBACK_VERIFIED',
              'worlds': 128, 'checkpoints_reloaded': len(models), 'actual_actions_checked': checked_actions,
              'independent_recursive_Fraction_DPs': exact_dps, 'all_exact_root_gains_reproduced': True,
              'all_state_declines_and_negative_advantages_reproduced': True,
              'only_declared_body_words_changed': True, 'original_schema_and_selector_retained': True,
              'disclosed_diagnostic_only': True, 'population_or_market_guarantee': False,
              'new_random_worlds': 0, 'new_training_steps': 0, 'cpu_seconds': time.process_time()-started}
    (prepared/'INDEPENDENT_READBACK.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    run(*(Path(x) for x in sys.argv[1:]))
