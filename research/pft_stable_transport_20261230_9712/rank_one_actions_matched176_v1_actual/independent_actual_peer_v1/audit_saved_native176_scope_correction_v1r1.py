"""Correct two review-only scope assumptions; never re-run archived science.

The first review remains immutable. This supplement reuses its completed
opaque-byte custody checks, replaces only the stated scope checks, and adds
cross-links between saved teacher targets and four distinct recursive chains.
"""
import hashlib
import json
from pathlib import Path
import time

ROOT = Path('/workspace/scratch/9712401570d1/native176_actual_v1')
OUT = ROOT / 'independent_actual_peer_v1'
SOURCE = ROOT / 'science_archive/source'
REPORT_PIN = (967689, 'e732a6cda300dcb596629e62e220eb18e21a7b805c235c9d3b8b61e1ee63fc70')
SCIENCE_PIN = (1111164, '39ab3451f49791e4ab073f31374b56c13f29ef2210bc6c735643c182cc690fc2')
NEW = []
INPUTS = {}
wall0, cpu0 = time.monotonic(), time.process_time()


def raw(path, pin=None):
    b = path.read_bytes()
    ident = {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
    if pin is not None and (ident['bytes'], ident['sha256']) != pin:
        raise ValueError('PIN:' + str(path))
    INPUTS[str(path)] = ident
    return b


def ck(name, ok):
    NEW.append({'id': name, 'passed': bool(ok)})


old = json.loads(raw(OUT / 'SAVED_ACTUAL_REVIEW_V1.json', REPORT_PIN))
s = json.loads(raw(ROOT / 'science_archive/native/science/MATCHED_NATIVE_RESULTS.json', SCIENCE_PIN))
source_names = ['matched_exact_metrics.py', 'gated_native_inputs.py', 'matched_native.py']
source_text = {}
for name in source_names:
    pin = old['inputs_before']['science_archive/source/' + name]
    source_text[name] = raw(SOURCE / name, (pin['bytes'], pin['sha256'])).decode('utf-8')
ck('correction.original_completed_without_exception', old['completed'] and old['errors'] == [])
expected_bad = {'free.generated:' + str(i) for i in (1, 2, 3)}
expected_bad |= {'history.edited_values_not_gate:' + str(x['call_id']) for x in s['exposed64_protection']}
ck('correction.exact_original_assumption_failures', {x['id'] for x in old['checks'] if not x['passed']} == expected_bad)
ck('correction.historical_source_full_parent_semantics',
   '"historical_edited_values_are_a_gate": bool(full_parent)' in source_text['matched_exact_metrics.py']
   and '(not full_parent or logits["full_bitwise_equal"])' in source_text['matched_exact_metrics.py'])
ck('correction.target_source_per_sequence',
   'goal = prev["target_ids"]' in source_text['gated_native_inputs.py']
   and 'prefix.append(token)' in source_text['matched_native.py'])
goals = [[2502, 4797, 0], [4797, 2502, 0], [2502, 2502, 0], [4797, 4797, 0]]
calls = {x['call_id']: x for x in s['forward_records']}
replaced = set()
for i, chain in enumerate(s['free']):
    name = 'free.generated:' + str(i)
    replaced.add(name)
    ck(name, chain['generated_ids'] == chain['target_ids'] == goals[i])
    ck('correction.chain_id:' + str(i), chain['id'] == 'target_' + str(i+1).zfill(2))
    for j, step in enumerate(chain['steps']):
        teacher = s['teacher'][3*i+j]
        ck('correction.teacher_target:' + str(i) + ':' + str(j), teacher['target'] == step['target'] == goals[i][j])
        ck('correction.teacher_prefix:' + str(i) + ':' + str(j),
           calls[teacher['call_id']]['input_ids'] == calls[step['call_id']]['input_ids'])
for h in s['historical_comparisons']:
    cid = h['call_id']
    full_parent = calls[cid]['stage'] in ('kl_protect', 'kl_new32')
    edited_id = 'history.edited_values_not_gate:' + str(cid)
    definition_id = 'history.gate_definition:' + str(cid)
    replaced.update((edited_id, definition_id))
    ck(edited_id, h['historical_edited_values_are_a_gate'] == full_parent)
    ck('correction.historical_full_parent:' + str(cid), h['historical_full_parent_reference'] == full_parent)
    ck(definition_id, h['historical_bitwise_gate'] == (
        h['hidden']['full_bitwise_equal'] and h['logits']['unexcluded_bitwise_equal']
        and (not full_parent or h['logits']['full_bitwise_equal'])))
    ck('correction.historical_drift_scope:' + str(cid), h['historical_full_logit_difference_scope'] == (
        'parent baseline' if full_parent else 'historical shared-W1 output; edited-coordinate drift is not a parent effect'))
retained = [x for x in old['checks'] if x['id'] not in replaced]
ck('correction.other_checks_all_passed', all(x['passed'] for x in retained))
for name, pin in list(INPUTS.items()):
    b = Path(name).read_bytes()
    ck('correction.input_unchanged:' + name, {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()} == pin)
all_checks = retained + NEW
result = {
    'schema': 'pft.native176.independent-saved-record-review.v1r1',
    'status': 'SAVED_RECORD_REVIEW_PASSED' if all(x['passed'] for x in all_checks) else 'SAVED_RECORD_REVIEW_FAILED',
    'completed': True, 'all_passed': all(x['passed'] for x in all_checks),
    'checks_attempted': len(all_checks), 'checks_passed': sum(x['passed'] for x in all_checks),
    'review_only_correction': {
        'original_review_retained_unchanged': True,
        'original_failed_checks': sorted(expected_bad),
        'cause': 'The reviewer incorrectly assigned target_01 to all four chains and incorrectly excluded edited historical coordinates when the reference was the full parent. Archived source and science were correct and unchanged.',
        'replaced_check_ids': sorted(replaced),
        'new_scientific_execution': False, 'NPZs_or_archives_reread_by_this_supplement': False,
    },
    'input_identities': INPUTS, 'checks': all_checks,
    'inherited_custody_report': {'path': 'SAVED_ACTUAL_REVIEW_V1.json', 'bytes': REPORT_PIN[0], 'sha256': REPORT_PIN[1]},
    'scope': old['scope'], 'call_summary': old['call_summary'],
    'scientific_summary': dict(old['scientific_summary'], four_distinct_target_chains=goals),
    'supply_summary': old['supply_summary'], 'cost_summary': old['cost_summary'],
    'construction_summary': old['construction_summary'],
    'review_cost_prefix': {'self_CPU_seconds': time.process_time()-cpu0,
                          'wall_seconds': time.monotonic()-wall0,
                          'scope': 'Metadata correction only; excludes final JSON serialization/process exit.'},
}
dest = OUT / 'SAVED_ACTUAL_REVIEW_V1R1.json'
with dest.open('x', encoding='utf-8') as f:
    json.dump(result, f, sort_keys=True, indent=2, ensure_ascii=False)
    f.write('\n')
print(json.dumps({'status': result['status'], 'checks': result['checks_attempted'],
                  'passed': result['checks_passed'], 'output': str(dest),
                  'failed': [x for x in all_checks if not x['passed']]}))
