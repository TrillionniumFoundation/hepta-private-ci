"""One pinned saved-data alias audit; independent of the frozen Q147 solve."""
import argparse
from bisect import bisect_right
from fractions import Fraction as F
import json
from pathlib import Path
import resource
import sys
import time
import traceback
import numpy as np
from alias_core import exact_rows, key, mask_words, constraints, need
from fit53_saved_importer import Reader, decode_values, validate_forward, sha, LAWS
from saved_policy_defect_decomposition import encoded


def saved_fraction(value):
    return F(int(value['numerator']), int(value['denominator']))


def save(path, value):
    raw = (json.dumps(encoded(value), sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as handle:
        handle.write(raw)
    return {'path': path.name, 'bytes': len(raw), 'sha256': sha(raw)}


def load_world(reader, item, cost):
    name = item['key']
    world = reader.obj('inputs/worlds/'+name+'/WORLD.private.json.gz')
    n = len(world['states'])
    need(n == item['states'] and world['root'] == item['root'], 'indexed saved world')
    for mask in world['masks']:
        mask_words(mask)
    arrays, policies, values = {}, {}, {}
    for role, prefix in (('A3', 'output/same_platform_directA3/replay/'),
                         ('BP4', 'output/candidate_04/replay/')):
        arrays[role] = reader.arrays(prefix+name+'.npz')
        need(arrays[role]['q'].dtype == np.float64, 'saved original FP64 scores')
        policies[role] = validate_forward(world, arrays[role])
        values[role] = decode_values(reader.obj(prefix+name+'.values.private.json.gz'), n)
        cost['saved_argmax_checks'] += n
    migration = reader.arrays('output/migration/'+name+'.npz')
    current = migration['target_hidden49']
    need(current.shape == (n, 49) and current.dtype == np.float64 and np.isfinite(current).all(),
         'pinned current-platform hidden49')
    cost['saved_worlds_loaded'] += 1
    return world, arrays, policies, values, current


def perform(reader, p, cost):
    previous_raw = Path(p['prior_one_step_result']).read_bytes()
    need(sha(previous_raw) == p['prior_one_step_result_sha256'], 'target diagnostic identity')
    previous = json.loads(previous_raw)
    need(previous['world'] == 'iid_45' and previous['state'] == 23, 'fixed exposed target')
    index = reader.obj('SANITIZED_WORLD_INDEX.json')
    items = index['worlds']
    need(index['world_count'] == len(items) == 161 and index['states'] == 71433, 'fixed161 index')
    offsets, cursor = [], 0
    for item in items:
        need(item['offset'] == cursor and 0 < item['states'] <= 4096, 'contiguous bounded index')
        offsets.append(cursor)
        cursor += item['states']
    need(cursor == 71433 and len({i['key'] for i in items}) == 161, 'complete unique worlds')
    target_item = next(i for i in items if i['key'] == 'iid_45')
    need(target_item['states'] == 206 and target_item['stratum'] == 'new128', 'known exposed target world')
    target_global = target_item['offset'] + 23
    raw = reader.raw('inputs/FIXED_HIDDEN49.private.npz')
    need(sha(raw) == p['fixed_hidden49_sha256'], 'fixed hidden49 identity')
    import io
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        hidden = z['hidden49'].copy()
    del raw
    need(hidden.shape == (71433, 49) and np.all(hidden[:, -1] == 1), 'all frozen augmented rows')
    same_hidden = exact_rows(hidden, hidden[target_global])
    need(target_global in same_hidden and len(same_hidden) <= p['limits']['max_matching_hidden_rows'],
         'bounded complete alias enumeration')
    cost['fixed_hidden_rows_scanned'] = len(hidden)
    cost['fixed_hidden_word_comparisons'] = hidden.size
    target_data = load_world(reader, target_item, cost)
    target_world, target_arrays, target_policies, target_values, target_current = target_data
    target_mask = target_world['masks'][23]
    need(target_world['states'][23]['tick'] == 3 and target_policies['A3'][23] == 1
         and target_policies['BP4'][23] == 2, 'fixed WAIT/READ target')
    for law in LAWS:
        need(target_values['A3'][law][23] == saved_fraction(previous['laws'][law]['left_suffix_left_action'])
             and target_values['BP4'][law][23] == saved_fraction(previous['laws'][law]['right_suffix_right_action']),
             'same saved target values as the completed one-step diagnostic')
    target_key = key(hidden[target_global], target_mask)
    target_current_key = key(target_current[23], target_mask)
    by_world = {}
    for g in same_hidden:
        wi = bisect_right(offsets, g)-1
        by_world.setdefault(wi, []).append(g)
    aliases, other_masks = [], []
    for wi, ids in sorted(by_world.items()):
        need(time.monotonic() < p['_deadline'], 'bounded audit wall')
        item = items[wi]
        world, scores, policies, values, current = (target_data if item['key'] == 'iid_45'
                                                    else load_world(reader, item, cost))
        for g in ids:
            local = g-item['offset']
            if mask_words(world['masks'][local]) != mask_words(target_mask):
                other_masks.append({'world': item['key'], 'state': local, 'global_state': g,
                                    'legal_mask': world['masks'][local]})
                continue
            need(key(hidden[g], world['masks'][local]) == target_key, 'full source alias identity')
            row = {'world': item['key'], 'stratum': item['stratum'], 'state': local,
                   'tick': world['states'][local]['tick'], 'global_state': g,
                   'is_target': g == target_global,
                   'current_platform_hidden_mask_key': key(current[local], target_mask),
                   'current_platform_also_aliases_target': key(current[local], target_mask) == target_current_key,
                   'saved_actions': {role: policies[role][local] for role in ('A3', 'BP4')},
                   'saved_q_hex': {role: [float(v).hex() for v in scores[role]['q'][local]] for role in ('A3', 'BP4')},
                   'saved_value': {law: {role: values[role][law][local] for role in ('A3', 'BP4')} for law in LAWS},
                   'BP4_minus_A3_value': {law: values['BP4'][law][local]-values['A3'][law][local] for law in LAWS}}
            aliases.append(row)
            cost['current_hidden_alias_rows_compared'] += 1
    need(any(a['is_target'] for a in aliases), 'target retained in final group')
    payload = reader.obj('output/candidate_04/STATE_CONSTRAINTS.private.json.gz')
    requirement = constraints(payload, hidden, target_key, [r['global_state'] for r in aliases])
    requirement['target_in_selected_state_ids'] = target_global in payload['ids']
    cost['original_constraint_comparisons_audited'] = requirement['original_score_comparisons']
    actual_aliases = [a['global_state'] for a in aliases if a['current_platform_also_aliases_target']]
    return {'status': 'COMPLETE_SAVED_EXACT_ALIAS_AUDIT', 'target': {'world': 'iid_45', 'state': 23,
                'global_state': target_global, 'legal_mask': target_mask, 'source_hidden_mask_key': target_key,
                'current_platform_hidden_mask_key': target_current_key},
            'source_hidden_only_matches': len(same_hidden), 'source_hidden_and_mask_aliases': len(aliases),
            'source_hidden_only_other_masks': other_masks, 'aliases': aliases,
            'current_platform_alias_ids_within_source_group': actual_aliases,
            'fixed_BP4_requirements': requirement,
            'target_only_action_change_ruled_out_by_source_aliases': len(aliases) > 1,
            'target_only_action_change_ruled_out_by_preserved_current_aliases': len(actual_aliases) > 1,
            'limits_of_conclusion': ['Equal hidden and legal mask force the same shared-head scores and tie-resolved action.',
              'A singleton does not prove an isolated Q147 edit exists; non-alias linear inequalities may still conflict.',
              'A non-singleton requires other alias actions to change too, but does not prove root-floor infeasibility.',
              'Current-platform equality is checked only within the complete source-H49 alias group.',
              'No constraint, checkpoint, policy, or frozen Q147 protocol is modified.']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, 'frozen alias protocol')
    p = json.loads(raw)
    need(p['schema'] == 'hepta.iid45.saved-exact-alias.v2', 'alias schema')
    for name, pin in p['source_pins'].items():
        b = (Path(__file__).resolve().parent/name).read_bytes()
        need((len(b), sha(b)) == (pin['bytes'], pin['sha256']), 'source identity')
    out = Path(p['output_root']);out.mkdir(parents=True, exist_ok=False)
    save(out/'CLAIM.json', {'protocol_sha256': args.protocol_sha256, 'new_Actor': 0})
    started, cpu = time.monotonic(), time.process_time()
    p['_deadline'] = started + p['limits']['wall_seconds']
    cost = dict(new_Actor=0, new_head_forward=0, new_policy_value_DP=0, new_optimizer=0,
                new_solver=0, new_worlds=0, entropy=0, saved_worlds_loaded=0,
                saved_argmax_checks=0, current_hidden_alias_rows_compared=0)
    reader = None
    try:
        reader = Reader(p['input_root'], p['input_manifest'], p['input_manifest_sha256'])
        result = perform(reader, p, cost);code = 0
    except BaseException as exc:
        result = {'status': 'FAILED_PRESERVED', 'error': repr(exc), 'traceback': traceback.format_exc()};code = 1
    result.update(counts=cost, protocol_sha256=args.protocol_sha256,
                  wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu,
                  maxrss_linux_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  scope='Exposed design161 representation diagnostic; independent of frozen Q147 solve and heldout128')
    pins = [save(out/'RESULT.json', result), save(out/'READ_LEDGER.json', {'files': [] if reader is None else reader.ledger})]
    save(out/'OUTPUT_MANIFEST.json', {'files': pins})
    print(json.dumps({'status': result['status'], 'counts': cost, 'result_sha256': pins[0]['sha256']}, sort_keys=True), flush=True)
    return code


if __name__ == '__main__':
    sys.exit(main())
