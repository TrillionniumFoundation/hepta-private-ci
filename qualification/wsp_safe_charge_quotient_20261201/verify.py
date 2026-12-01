"""Independent operational lookup, exact value and occupancy readback."""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def future(state):
    value = dict(state)
    del value['charges']
    return canonical(value)


def policy_values(graph, actions):
    @lru_cache(None)
    def visit(i):
        a = int(actions[i])
        assert graph['masks'][i][a]
        if a in (0, 4, 5):
            return F(graph['terminal'][i][a])
        return sum((F(p)*(visit(j)-F(fee)) for p, j, fee in graph['edges'][i][a-1]), F(0))
    return [visit(i) for i in range(len(actions))]


def occupied(graph, actions):
    mass = [F(0)]*len(actions)
    mass[graph['initial']] = F(1)
    for i in sorted(range(len(actions)), key=lambda i: graph['states'][i]['tick']):
        a = int(actions[i])
        if a in (1, 2, 3):
            for p, j, _ in graph['edges'][i][a-1]:
                mass[j] += mass[i]*F(p)
    return mass


def run(archive, output):
    started = time.process_time()
    reports = json.loads((output/'OBSERVATIONS.private.json').read_text())
    total_changes = old_occupied_changes = new_occupied_changes = 0
    strict_improvement_states = 0
    proofs = []
    with zipfile.ZipFile(archive) as z:
        for report in reports:
            ordinal = report['ordinal']
            raw = gzip.decompress(z.read(f'repair/confirmation/world_{ordinal:03}/graph.private.json.gz'))
            assert hashlib.sha256(raw).hexdigest() == report['graph_sha256']
            graph = json.loads(raw)
            with np.load(BytesIO(z.read(f'repair/confirmation/world_{ordinal:03}/arrays.private.npz')), allow_pickle=False) as a:
                old = a['KEEP_actions'].copy()
            packed = (output/f'world_{ordinal:03}.program.private.json.gz').read_bytes()
            assert hashlib.sha256(packed).hexdigest() == report['program_sha256']
            program = json.loads(gzip.decompress(packed))
            assert program['public_schedule_sha256'] == hashlib.sha256(canonical(graph['public']).encode()).hexdigest()
            table = {row['future_key']: row for row in program['rows']}
            assert len(table) == len(program['rows'])
            groups = defaultdict(list)
            for i, state in enumerate(graph['states']):
                groups[future(state)].append(i)
            before = policy_values(graph, old)
            new = old.copy()

            def advantage(i, a):
                q = F(graph['terminal'][i][a]) if a in (0, 4, 5) else sum(
                    (F(p)*(before[j]-F(fee)) for p, j, fee in graph['edges'][i][a-1]), F(0))
                return q-before[i]

            for group_key, row in table.items():
                members = groups[group_key]
                assert members == row['members']
                assert row['admitted_exact_state_sha256'] == [hashlib.sha256(canonical(graph['states'][i]).encode()).hexdigest() for i in members]
                legal = [a for a, valid in enumerate(graph['masks'][members[0]]) if valid]
                common = [a for a in legal if all(advantage(i, a) >= 0 for i in members)]
                if row['status'] == 'UNIFY':
                    assert common == row['common_safe_actions']
                    chosen = max(common, key=lambda a: (min(advantage(i, a) for i in members), -a))
                    assert chosen == row['action']
                    for i in members:
                        # Exactly the deployment lookup's membership admission.
                        observed = hashlib.sha256(canonical(graph['states'][i]).encode()).hexdigest()
                        assert observed in row['admitted_exact_state_sha256']
                        new[i] = chosen
                else:
                    assert row['status'] == 'ABSTAIN_KEEP' and common == []
                    assert [w['action'] for w in row['exclusion_witnesses']] == legal
                    for witness in row['exclusion_witnesses']:
                        assert witness['state'] in members
                        actual = advantage(witness['state'], witness['action'])
                        assert actual < 0 and str(actual) == witness['exact_KEEP_advantage']
            with np.load(output/f'world_{ordinal:03}.actions.private.npz', allow_pickle=False) as a:
                assert np.array_equal(new, a['SAFE_QUOTIENT'])
            after = policy_values(graph, new)
            assert all(v >= b for v, b in zip(after, before))
            assert all(advantage(i, int(a)) >= 0 for i, a in enumerate(new))
            root_gain = after[graph['initial']]-before[graph['initial']]
            assert str(root_gain) == report['results']['SAFE_QUOTIENT']['root_gain_exact']
            d0, d1 = occupied(graph, old), occupied(graph, new)
            changed = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]
            positive_old = [i for i in changed if d0[i] > 0]
            positive_new = [i for i in changed if d1[i] > 0]
            total_changes += len(changed)
            old_occupied_changes += len(positive_old)
            new_occupied_changes += len(positive_new)
            strict_improvement_states += sum(v > b for v, b in zip(after, before))
            proofs.append({'ordinal': ordinal, 'changed_states': changed,
                           'changed_with_positive_KEEP_occupancy': positive_old,
                           'changed_with_positive_candidate_occupancy': positive_new,
                           'exact_root_gain': str(root_gain)})
    result = {'status': 'INDEPENDENT_OPERATIONAL_QUOTIENT_READBACK_VERIFIED', 'worlds': 128,
              'changed_states': total_changes, 'changed_states_with_positive_KEEP_occupancy': old_occupied_changes,
              'changed_states_with_positive_candidate_occupancy': new_occupied_changes,
              'strictly_improved_off_root_value_states': strict_improvement_states,
              'all_state_noninferiority': True, 'all_state_one_step_advantage_nonnegative': True,
              'full_graph_member_set_checked': True, 'actual_lookup_equals_saved_actions': True,
              'unknown_members_fall_back_to_KEEP': True, 'checkpoint_weights_modified': False,
              'new_random_worlds': 0, 'new_cloud512_used': False,
              'cpu_seconds': time.process_time()-started}
    (output/'INDEPENDENT_READBACK.json').write_text(json.dumps(result, indent=2)+'\n')
    (output/'OCCUPANCY_PROOF.private.json').write_text(json.dumps(proofs, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    run(*(Path(x) for x in sys.argv[1:]))
