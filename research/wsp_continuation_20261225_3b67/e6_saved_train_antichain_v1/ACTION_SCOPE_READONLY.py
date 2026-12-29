"""Aggregate saved TRAIN choices; no new graph, PMF, model, fit, or NPZ read."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import os
import resource
import signal
import sys
import time

P = Path('<RESEARCH_ROOT>/e6_saved_train_antichain_v1/prepared_v1')
NAMES = ('STOP', 'WAIT', 'READ', 'REPAIR', 'SUBMIT_0', 'SUBMIT_1')
TERMINAL = {0, 4, 5}
RESULT_PIN = {'bytes': 2413, 'sha256': 'c951905c8b7f55a106b416c0c0925b6c04d0d0eb789e6824851a011449fb4491'}
REPORT_PIN = {'bytes': 314991, 'sha256': '337093011fa432707dac5e7e67546bb1b88470deb06f81ff3abbb8637eaec7b9'}
MANIFEST_PIN = {'bytes': 60965, 'sha256': 'd5d318ed8a31f1e74b00ce834d8acd1e1fd402d34c090d7647d4b2ad2fdad583'}
INPUT_INDEX_PIN = {'bytes': 61500, 'sha256': 'ec378a9a8539fe541a4ef43784ed6446a093f997f981a9f7f4e9f60666af6f5b'}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def load(path, expected, before):
    assert path.resolve(strict=True) == path and path.is_file() and not path.is_symlink()
    assert path.stat().st_nlink == 1 and path.stat().st_size <= 32 << 20
    raw = path.read_bytes()
    assert pin(raw) == expected
    before[str(path)] = expected
    return raw


def rational(text):
    assert type(text) is str
    value = F(text)
    assert str(value) == text
    return value


def zeros():
    return {key: F() for key in ('mean', 'calls', 'hinge', 'J_lower', 'reach')}


def encoded(value):
    if type(value) is F:
        return str(value)
    if isinstance(value, dict):
        return {str(k): encoded(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encoded(v) for v in value]
    return value


def main():
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 18))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20,) * 2)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('READ_ONLY_LIMIT')))
    signal.alarm(25)
    sys.set_int_max_str_digits(100000)
    start, cpu = time.monotonic(), time.process_time()
    before = {}
    result = json.loads(load(P / 'train_q1/RESULT.json', RESULT_PIN, before))
    report = json.loads(load(P / 'train_q1/POOLED_REPORT.json', REPORT_PIN, before))
    manifest = json.loads(load(P / 'train_q1/MANIFEST.json', MANIFEST_PIN, before))['files']
    inputs = json.loads(load(P / 'INPUTS_ROG.private.json', INPUT_INDEX_PIN, before))
    assert result['passed'] is True and result['baseline_worlds_completed'] == result['diagnostic_worlds_completed'] == 128
    ticks = [{'tick': t, 'positive_original_rows': 0, 'changed_rows': 0, 'worlds_with_changes': 0,
              'target_counts': Counter(), 'transition_counts': Counter(),
              'category_counts': Counter(), 'category_vectors': defaultdict(zeros),
              'positive_alias_conflict_groups': 0, 'full_table_alias_conflict_groups': 0,
              'fixed_terminal_switch_rows': 0} for t in range(7)]
    witnesses, terminal_witnesses = [], []
    fee_files = 0
    for number in range(128):
        world = f'{number:04d}'
        fee_name = 'phases/train/worlds/' + world + '.fees.json'
        fee_path = Path(inputs['direct_train_root']) / fee_name.removeprefix('phases/train/')
        fees = json.loads(load(fee_path, inputs['train_members'][fee_name], before)); fee_files += 1
        groups = defaultdict(list)
        for k, row in enumerate(fees):
            assert type(row) is list and len(row) == 2 and type(row[0]) is int
            rational(row[1]); groups[row[0]].append((k, row[1]))
        choice_name, plan_name = 'local_choices/' + world + '.jsonl.gz', 'plans/' + world + '.jsonl.gz'
        raw = gzip.decompress(load(P / 'train_q1' / choice_name, manifest[choice_name], before))
        assert len(raw) <= 128 << 20
        choices = [json.loads(line) for line in raw.splitlines()]
        assert choices[0]['world'] == world
        plan_raw = gzip.decompress(load(P / 'train_q1' / plan_name, manifest[plan_name], before))
        plans = [json.loads(line) for line in plan_raw.splitlines()]
        assert len(plans) == 7
        by_physical = defaultdict(list)
        world_changes, world_vectors = [0] * 7, [zeros() for _ in range(7)]
        previous = -1
        for row in choices[1:]:
            k, i, tick = row['augmented_id'], row['physical_id'], row['tick']
            parent, selected = row['parent_action'], row['selected_action']
            assert type(k) is int and previous < k < len(fees); previous = k
            assert fees[k] == [i, row['fee']] and type(tick) is int and 0 <= tick <= 6
            assert type(parent) is int and type(selected) is int and 0 <= parent <= 5 and 0 <= selected <= 5
            reach = rational(row['reach']); assert 0 < reach <= 1
            by_physical[i].append(row)
            ticks[tick]['positive_original_rows'] += 1
            if selected == parent:
                continue
            alternatives = [a for a in row['alternatives'] if a['action'] == selected]
            assert len(alternatives) == 1 and alternatives[0]['locally_safe'] is True
            alt = alternatives[0]
            vector = {name: rational(alt[name]) for name in ('mean', 'calls', 'hinge', 'J_lower')}
            assert vector['mean'] >= 0 and vector['calls'] <= 0 and vector['hinge'] <= 0 and vector['J_lower'] > 0
            assert vector['J_lower'] == vector['mean'] - 5 * vector['hinge'] - vector['calls'] / 100
            if selected not in TERMINAL:
                category = NAMES[selected] + '_target'
            elif parent in TERMINAL:
                category = 'fixed_terminal_switch_impossible_for_Q_only'
                ticks[tick]['fixed_terminal_switch_rows'] += 1
                terminal_witnesses.append({'world': world, 'physical_id': i, 'augmented_id': k,
                    'tick': tick, 'fee': row['fee'], 'reach': row['reach'], 'parent': parent, 'selected': selected})
            else:
                category = 'terminal_from_Q_parent_needs_fixed_decoder_rank'
            ticks[tick]['changed_rows'] += 1; world_changes[tick] += 1
            ticks[tick]['target_counts'][NAMES[selected]] += 1
            ticks[tick]['transition_counts'][NAMES[parent] + ' -> ' + NAMES[selected]] += 1
            ticks[tick]['category_counts'][category] += 1
            for name, value in vector.items():
                weighted = reach * value
                world_vectors[tick][name] += weighted
                ticks[tick]['category_vectors'][category][name] += weighted / 128
            world_vectors[tick]['reach'] += reach
            ticks[tick]['category_vectors'][category]['reach'] += reach / 128
        for tick, plan in enumerate(plans):
            assert plan['world'] == world and plan['tick'] == tick and plan['changed_nodes'] == world_changes[tick]
            assert plan['joint_replacement_exact'] is True and plan['vector_replacement_exact'] is True
            ticks[tick]['worlds_with_changes'] += int(world_changes[tick] > 0)
            assert world_vectors[tick]['reach'] == rational(plan['changed_reach_sum'])
            assert world_vectors[tick]['J_lower'] == rational(plan['J_lower_at_pooled_eta'])
            for name in ('mean', 'calls', 'hinge'):
                assert world_vectors[tick][name] == rational(plan['vector_change'][name])
        for i, rows in by_physical.items():
            assert len({row['parent_action'] for row in rows}) == len({row['tick'] for row in rows}) == 1
            tick, parent = rows[0]['tick'], rows[0]['parent_action']
            positive_actions = {row['selected_action'] for row in rows}
            assert len({row['augmented_id'] for row in rows}) == len(rows)
            assert all(k in {j for j, _fee in groups[i]} for k in [row['augmented_id'] for row in rows])
            full_actions = positive_actions | ({parent} if len(groups[i]) > len(rows) else set())
            pos_conflict, full_conflict = len(positive_actions) > 1, len(full_actions) > 1
            ticks[tick]['positive_alias_conflict_groups'] += int(pos_conflict)
            ticks[tick]['full_table_alias_conflict_groups'] += int(full_conflict)
            if full_conflict:
                by_id = {row['augmented_id']: row for row in rows}
                witnesses.append({'world': world, 'physical_id': i, 'tick': tick,
                    'positive_original_conflict': pos_conflict, 'complete_formal_table_conflict': full_conflict,
                    'aliases': [{'augmented_id': k, 'fee': fee, 'original_reach': by_id[k]['reach'] if k in by_id else '0',
                                 'desired_action': by_id[k]['selected_action'] if k in by_id else parent}
                                for k, fee in groups[i]]})
    assert sum(t['positive_original_rows'] for t in ticks) == result['counts']['exact']['baseline_positive_decisions']
    for tick, row in enumerate(report['plans']):
        assert row['tick'] == tick
        for name in ('mean', 'calls', 'hinge'):
            assert sum((v[name] for v in ticks[tick]['category_vectors'].values()), F()) == rational(row['vector_change'][name])
        assert sum((v['J_lower'] for v in ticks[tick]['category_vectors'].values()), F()) == rational(row['J_lower'])
    for path, identity in before.items():
        assert pin(Path(path).read_bytes()) == identity
    output = P.parent / 'read_only_action_scope_v1'; output.mkdir(mode=0o700, exist_ok=False)
    exact = {'schema': 'hepta.e6-antichain.action-scope.v1', 'source_result': RESULT_PIN, 'source_report': REPORT_PIN,
        'ticks': ticks, 'alias_witnesses': witnesses, 'fixed_terminal_switch_witnesses': terminal_witnesses,
        'input_files_checked_before_after': len(before), 'input_file_read_operations': 2 * len(before),
        'distinct_original_fee_files_read': fee_files, 'original_fee_file_read_operations': 2 * fee_files,
        'all_7_saved_plan_vector_sums_verified': True, 'decision': None, 'production_eligible': False,
        'new_PMFS_forward_fit_model_Core_native_TEST_NPZ_hidden_reads': 0,
        'scope': {'positive_alias_conflict': 'Different desired actions at the same frozen physical state on positive original occupancy are incompatible with a deterministic head using only that state.',
                  'full_table_alias_conflict': 'Includes zero-original-occupancy aliases required to remain baseline in the complete formal table; those same-tick zero aliases remain unreachable for the saved plan. Such a conflict alone does not disprove equivalence of the reachable root PMF.',
                  'terminal_obstruction': 'Conditioned on the unchanged finite decoder/mask and original cached deterministic argmax, switching from one originally chosen terminal to another terminal is impossible by changing only continuation-Q weights. Other terminal targets require the frozen terminal score ordering, which was not read or evaluated here.',
                  'not_proven': 'No 147-parameter realization, hidden-row separation, machine margin, new subset policy, or holdout quality is established.'}}
    display = {k: v for k, v in exact.items() if k not in ('ticks', 'alias_witnesses', 'fixed_terminal_switch_witnesses')}
    display['ticks'] = [{k: v for k, v in t.items() if k != 'category_vectors'} | {
        'category_vectors_display': {category: {k: float(v) for k, v in vector.items()}
                                     for category, vector in t['category_vectors'].items()}} for t in ticks]
    display['alias_witness_groups'] = len(witnesses)
    display['fixed_terminal_switch_witness_rows'] = len(terminal_witnesses)
    display['cpu_before_write_seconds'] = time.process_time() - cpu
    display['wall_before_write_seconds'] = time.monotonic() - start
    display['maxrss_KiB_linux'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    identities = {}
    for name, data in [('RESULT_EXACT.json', exact), ('COMPACT_RESULT.json', display), ('INPUT_IDENTITIES.json', before)]:
        raw = (json.dumps(encoded(data), sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
        assert len(raw) <= 8 << 20
        with (output / name).open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        identities[name] = pin(raw)
    print(json.dumps({'passed': True, 'outputs': identities, 'new_PMFS_forward_fit_model_Core_native_TEST_NPZ_hidden_reads': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
