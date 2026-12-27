"""One frozen saved-TRAIN target diagnostic. No candidate, fit, or propagation."""
from collections import Counter
from fractions import Fraction as F
import gzip
import json
from pathlib import Path
import geometry
import cache_reader
import scalar_decoder


def run(np, guard, raw, protocol, artifacts, counts, input_before):
    index = json.loads(raw['reference/ORIGINAL_INPUT_INDEX.private.json'])
    manifest = json.loads(raw['reference/ANTICHAIN_MANIFEST.private.json'])['files']
    old = json.loads(raw['reference/ANTICHAIN_RESULT.json'])
    action_scope = json.loads(raw['reference/ACTION_SCOPE_COMPACT.json'])
    guard.require(old['passed'] is True and old['baseline_worlds_completed'] == old['diagnostic_worlds_completed'] == 128,
                  'ORIGINAL_COMPLETE_ANTICHAIN')
    guard.require(index['world_ids'] == [f'{i:04d}' for i in range(128)]
                  and index['direct_train_root'] == protocol['original_train_root'], 'EXACT_OLD_TRAIN_ROOT')
    guard.require(action_scope['source_result'] == guard.pin(raw['reference/ANTICHAIN_RESULT.json'])
                  and action_scope['all_7_saved_plan_vector_sums_verified'] is True, 'ORIGINAL_TARGET_DIAGNOSIS')
    root = Path(protocol['original_train_root'])
    saved = Path(protocol['antichain_result_root'])
    capsule, argmax, extraction = scalar_decoder.original_scalar_capsule(np, raw['reference/joint_deploy.py'], raw['reference/graph.py'], counts)
    artifacts.put_json('SCALAR_SOURCE_EXTRACTION.json', extraction)
    ticks = [{'tick': t, 'positive_rows': 0, 'changed_rows': 0, 'Q_targets': 0,
              'Q_parent_terminal_targets': 0, 'terminal_parent_switch_targets': 0,
              'terminal_winner_matches': 0, 'terminal_winner_mismatches': 0,
              'Q_halfspaces': 0, 'strict_halfspaces': 0, 'positive_radius_infima': 0,
              'per_edge_max_infimum_norm2': F(), 'per_edge_max_relation': '>='} for t in range(7)]
    alias_inputs, terminal_rows, q_rows = [], [], []
    selected_total, positive_total = 0, 0
    def read_input(path, identity):
        if path.suffix == '.npz':
            counts['train_npz_read_attempts_before'] += 1
        payload = guard.checked_file(path, identity, 16 << 20)
        if path.suffix == '.npz':
            counts['train_npz_file_reads_before'] += 1
        input_before[str(path)] = identity
        counts['input_reads_before'] += 1
        counts['input_bytes_before'] += len(payload)
        return payload
    for number in range(128):
        world = f'{number:04d}'
        choice_name = 'local_choices/' + world + '.jsonl.gz'
        choice_bytes = read_input(saved / choice_name, manifest[choice_name])
        expanded = gzip.decompress(choice_bytes)
        guard.require(len(expanded) <= 16 << 20, 'CHOICE_EXPANSION_CAP')
        records = [json.loads(line) for line in expanded.splitlines()]
        guard.require(records[0]['world'] == world and len(records) <= 1387, 'SAVED_POSITIVE_CHOICES')
        by_physical = {}
        previous = -1
        for row in records[1:]:
            i, k, tick = row['physical_id'], row['augmented_id'], row['tick']
            guard.require(type(i) is int and 0 <= i < 5461 and type(k) is int and previous < k < 32768
                          and type(tick) is int and 0 <= tick <= 6, 'POSITIVE_ROW_IDENTITIES')
            previous = k
            guard.require(type(row['reach']) is str and 0 < F(row['reach']) <= 1
                          and str(F(row['reach'])) == row['reach'], 'POSITIVE_ORIGINAL_OCCUPANCY')
            legal = [a['action'] for a in row['alternatives']]
            geometry.legal_actions(legal)
            parent, selected = row['parent_action'], row['selected_action']
            guard.require(type(parent) is int and type(selected) is int and parent in legal and selected in legal,
                          'SAVED_PARENT_AND_TARGET')
            if selected != parent:
                matches = [a for a in row['alternatives'] if a['action'] == selected]
                guard.require(len(matches) == 1 and matches[0]['locally_safe'] is True and F(matches[0]['J_lower']) > 0,
                              'UNCHANGED_PRESELECTED_TARGET')
            item = {'row': row, 'legal': legal}
            by_physical.setdefault(i, []).append(item)
            ticks[tick]['positive_rows'] += 1; positive_total += 1
        npz_name = 'phases/train/worlds/' + world + '.npz'
        npz_raw = read_input(root / ('worlds/' + world + '.npz'), index['train_members'][npz_name])
        cache = cache_reader.selected_rows(npz_raw, sorted(by_physical), counts)
        bank = []
        for i, items in sorted(by_physical.items()):
            first = items[0]
            guard.require(all(item['legal'] == first['legal']
                              and item['row']['parent_action'] == first['row']['parent_action']
                              and item['row']['tick'] == first['row']['tick'] for item in items),
                          'SAME_PHYSICAL_CACHED_CONTRACT')
            parent_raw, hidden_raw = cache[i]['parent4'], cache[i]['hidden49']
            _h, hkeys = geometry.hidden(hidden_raw)
            decoded = scalar_decoder.decode_saved(np, capsule, argmax, parent_raw, first['legal'], counts)
            guard.require(decoded['original_action'] == first['row']['parent_action'],
                          'SCALAR_REPLAY_ORIGINAL_CACHED_ACTION')
            feature_ref = world + ':physical:' + str(i)
            bank.append({'feature_ref': feature_ref, 'physical_id': i, 'hidden49_f64le_hex': hidden_raw.hex(),
                'parent4_f64le_hex': parent_raw.hex(), 'base_scores6_f64le_hex': decoded['scores_raw'].hex(),
                'belief_f64le_hex': decoded['belief_raw'].hex(), 'legal': first['legal'],
                'original_action': decoded['original_action'], 'terminal_winner': decoded['terminal_winner'],
                'hidden_byte_sha256': hkeys['byte_sha256'], 'hidden_exact_value_sha256': hkeys['exact_value_sha256']})
            for item in items:
                row, legal = item['row'], item['legal']
                target, parent, tick = row['selected_action'], row['parent_action'], row['tick']
                if target == parent:
                    continue
                selected_total += 1; ticks[tick]['changed_rows'] += 1
                row_ref = world + ':augmented:' + str(row['augmented_id'])
                common = {'row_ref': row_ref, 'feature_ref': feature_ref, 'world': world,
                    'physical_id': i, 'augmented_id': row['augmented_id'], 'tick': tick,
                    'reach': row['reach'], 'fee': row['fee'], 'parent': parent, 'target': target,
                    'legal': legal, 'base_scores6_f64le_hex': decoded['scores_raw'].hex(), 'decision': None}
                alias_inputs.append({'row_ref': row_ref, 'tick': tick, 'target': target,
                    'hidden_raw': hidden_raw, 'scores_raw': decoded['scores_raw'], 'legal': legal})
                if target in (0, 4, 5):
                    kind = 'Q_parent_terminal_targets' if parent in (1, 2, 3) else 'terminal_parent_switch_targets'
                    ticks[tick][kind] += 1
                    matches = target == decoded['terminal_winner']
                    ticks[tick]['terminal_winner_matches' if matches else 'terminal_winner_mismatches'] += 1
                    if parent in (0, 4, 5):
                        guard.require(not matches, 'KNOWN_TERMINAL_SWITCH_OBSTRUCTION')
                    terminal_rows.append({**common, 'terminal_winner': decoded['terminal_winner'],
                        'target_matches_fixed_terminal_winner': matches,
                        'Q_only_impossible_by_fixed_terminal_order': not matches,
                        'necessary_condition_only_if_matches': True})
                else:
                    constraints = geometry.target_halfspaces(hidden_raw, decoded['scores_raw'], legal, target, feature_ref)
                    counts['ideal_Q_target_requests'] += 1; ticks[tick]['Q_targets'] += 1
                    for edge in constraints['edges']:
                        counts['ideal_target_halfspaces'] += 1; ticks[tick]['Q_halfspaces'] += 1
                        ticks[tick]['strict_halfspaces'] += int(edge['strict'])
                        bound = edge['necessary_radius']
                        guard.require(bound['fixed_infeasible'] is False, 'NONZERO_Q_NORMAL')
                        value = bound['infimum_norm2']; relation = bound['required_radius_relation']
                        ticks[tick]['positive_radius_infima'] += int(value > 0)
                        current = ticks[tick]['per_edge_max_infimum_norm2']
                        if value > current or (value == current and relation == '>'):
                            ticks[tick]['per_edge_max_infimum_norm2'] = value
                            ticks[tick]['per_edge_max_relation'] = relation
                    q_rows.append({**common, **constraints})
        artifacts.gzip_lines('private_feature_bank/' + world + '.jsonl.gz', iter(bank))
        counts['worlds_completed'] += 1
        artifacts.progress({'world': world, 'positive_rows_so_far': positive_total,
                            'changed_rows_so_far': selected_total, 'counts': counts})
    guard.require(positive_total == 1386 and selected_total == 377 and counts['worlds_completed'] == 128,
                  'FROZEN_SAVED_SUPPORT_COUNTS')
    guard.require(sum(t['Q_targets'] for t in ticks) == 91
                  and sum(t['Q_parent_terminal_targets'] for t in ticks) == 279
                  and sum(t['terminal_parent_switch_targets'] for t in ticks) == 7,
                  'FROZEN_TARGET_CATEGORIES')
    for actual, old_tick in zip(ticks, action_scope['ticks']):
        guard.require(actual['tick'] == old_tick['tick'] and actual['changed_rows'] == old_tick['changed_rows']
                      and actual['positive_rows'] == old_tick['positive_original_rows']
                      and actual['Q_targets'] == sum(old_tick['category_counts'].get(name, 0)
                          for name in ('READ_target', 'WAIT_target', 'REPAIR_target'))
                      and actual['Q_parent_terminal_targets'] == old_tick['category_counts'].get(
                          'terminal_from_Q_parent_needs_fixed_decoder_rank', 0)
                      and actual['terminal_parent_switch_targets'] == old_tick['fixed_terminal_switch_rows'],
                      'UNCHANGED_ALL_SEVEN_TARGET_TABLES')
    aliases = geometry.alias_groups(alias_inputs)
    artifacts.put_json('TERMINAL_TARGETS.private.json', terminal_rows)
    artifacts.put_json('Q_TARGET_HALFSPACES.private.json', q_rows)
    artifacts.put_json('HIDDEN_ALIAS_GROUPS.private.json', aliases)
    return {'ticks': ticks, 'positive_rows': positive_total, 'changed_rows': selected_total,
        'terminal_target_rows': len(terminal_rows), 'Q_target_rows': len(q_rows),
        'same_tick_exact_hidden_alias_groups': len(aliases),
        'identical_anchor_mask_conflict_groups': sum(len(g['identical_anchor_mask_conflicts']) for g in aliases),
        'target_only_necessary_conditions': True, 'baseline_protection_constraints_constructed': False,
        'newly_reached_support_checked': False, 'shared147_solution_verified': False,
        'machine_head_verified': False, 'radius_chosen': None, 'decision': None, 'production_eligible': False}
