"""After-only complete bytes/stream and saved-label check; no graph/value replay."""
from pathlib import Path
import collections
import hashlib
import json
import struct
import time
import zipfile

R = Path('/tmp/wsp601614-all177-original-root-reachability-execution-20261221-v1')
S = R / 'work/scientific'
C = Path('/tmp/wsp601614-rootreach177-afteronly-closeout-v62')
START = time.process_time_ns()

def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def read(p):
    return json.loads(p.read_bytes())

def check(p, d):
    b = p.read_bytes();assert pin(b) == {k: d[k] for k in ('bytes', 'sha256')}, str(p)
    return b

def save(n, o):
    b = (json.dumps(o, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (C / n).open('xb') as f:
        f.write(b)
    return {'name': n, **pin(b)}

p = read(R / 'PROCESS_RECEIPT.json');v = read(S / 'RESULT.json');e = read(S / 'ENTRY_RESULT.json')
i = read(S / 'OUTPUT_INDEX.json');m = read(R / 'OUTPUT_MANIFEST.json')
assert p['overall_passed'] and p['collection_complete'] and p['scientific_completed']
assert p['child_returncode'] == 0 and p['child_launch_attempts'] == 1
assert not p['errors'] and not p['timeout'] and not p['unknown_launch_outcome']
assert v['scientific_completed'] and not v['errors'] and not v['denied_events'] and not v['output_poisoned']
assert e['scientific_completed'] and not e['errors'] and not e['runtime_denials']
check(S / 'RESULT.json', e['result']);check(S / 'OUTPUT_INDEX.json', v['output_index'])
assert not i['poisoned'] and all(x['complete'] and x['fsync_completed'] for x in i['files'])
assert sum(x['bytes'] for x in i['files']) == i['physical_prefix_bytes']
for x in i['files']:
    check(S / x['name'], x)
assert {x.name for x in S.iterdir() if x.is_file()} == {x['name'] for x in i['files']} | {
    'RESULT.json', 'ENTRY_RESULT.json', 'OUTPUT_INDEX.json'}
assert sum(x.stat().st_size for x in (R / 'work').rglob('*') if x.is_file()) == p['raw_output_bytes']
for x in p['retained_outputs']:
    check(R / 'work' / x['relative_path'], x)
names = {x['name'] for x in m['files']}
assert len(names) == len(m['files'])
assert {str(x.relative_to(R)) for x in R.rglob('*') if x.is_file()} == names | {
    'PROCESS_RECEIPT.json', 'OUTPUT_MANIFEST.json', 'OUTPUTS.zip'}
check(R / 'OUTPUTS.zip', p['output_archive'])
with zipfile.ZipFile(R / 'OUTPUTS.zip') as z:
    assert len(z.namelist()) == len(set(z.namelist())) == len(names) + 1
    assert set(z.namelist()) == names | {'OUTPUT_MANIFEST.json'}
    for x in m['files']:
        assert z.read(x['name']) == check(R / x['name'], x)
    assert z.read('OUTPUT_MANIFEST.json') == (R / 'OUTPUT_MANIFEST.json').read_bytes()
    archive_members = len(z.namelist())

totals = {law: {mode: collections.Counter() for mode in ('r3', 'e6', 'union')}
          for law in ('independent', 'learned')}
selected = {law: {mode: [] for mode in ('r3', 'e6', 'union')}
            for law in ('independent', 'learned')}
conflicts = [];all_cases = [];body_bytes = 0;witness_nodes = 0;operations = collections.Counter()
for ordinal, case in enumerate(v['cases']):
    assert ordinal == case['ordinal']
    w = read(S / case['summary_file']['name']);check(S / case['summary_file']['name'], case['summary_file'])
    n = case['states'];assert w['root'] == 0 and w['states'] == n and w['case_id'] == case['case_id']
    blob = check(S / w['streams']['name'], w['streams']);assert len(blob) == 36 * n
    body_bytes += len(blob)
    old = read(R / 'frozen/lazy_data' / ('WORLD_%03d_SUMMARY.json' % ordinal));rows = []
    for part in old['pages']['parts']:
        b = check(R / 'frozen/lazy_data' / part['name'], part)
        for line in b.splitlines():
            row = json.loads(line);assert row[0] == len(rows);rows.append(row)
    assert len(rows) == n
    tag = '%03d_%s' % (ordinal, case['case_id'])
    a0 = (R / 'frozen/data/r3/cases' / tag / 'reference_r3_ACTIONS.u8').read_bytes()
    a1 = (R / 'frozen/data/e6/cases' / tag / 'candidate_ACTIONS.u8').read_bytes()
    assert len(a0) == len(a1) == n and all(r[1:3] == [a0[j], a1[j]] for j, r in enumerate(rows))
    offset = 0;marks = {};world_counts = {}
    for li, law in enumerate(('independent', 'learned')):
        marks[law] = {};world_counts[law] = {}
        for mode in ('r3', 'e6', 'union'):
            fields = {}
            for field, width, dtype in [('reachable_u8', 1, 'u8'),
                    ('discovery_parent_i32le', 4, '<i4'), ('discovery_action_u8', 1, 'u8')]:
                desc = w['layout'][len(fields) + (0 if law == 'independent' else 9)
                                   + {'r3': 0, 'e6': 3, 'union': 6}[mode]]
                assert desc == {'law': law, 'mode': mode, 'field': field, 'dtype': dtype,
                                'offset': offset, 'bytes': width * n, 'count': n}
                fields[field] = blob[offset:offset + width * n];offset += width * n
            mark = fields['reachable_u8'];par = struct.unpack('<%di' % n, fields['discovery_parent_i32le'])
            act = fields['discovery_action_u8'];assert all(x in (0, 1) for x in mark)
            assert mark[0] == 1 and par[0] == -1 and act[0] == 255
            for j in range(1, n):
                if not mark[j]:
                    assert par[j] == -2 and act[j] == 255
                else:
                    assert 0 <= par[j] < j and mark[par[j]] and act[j] in (1, 2, 3)
                    allowed = [a0[par[j]]] if mode == 'r3' else [a1[par[j]]] if mode == 'e6' else [a0[par[j]], a1[par[j]]]
                    assert act[j] in allowed
            witness_nodes += sum(mark)
            st = {'reachable': sum(mark),
                  'negative_saved_delta_reachable': sum(bool(mark[j]) and rows[j][3 + li] < 0 for j in range(n)),
                  'original_action_difference_reachable': sum(bool(mark[j]) and a0[j] != a1[j] for j in range(n)),
                  'lazy_restoration_reachable': sum(bool(mark[j]) and rows[j][6] == 3 for j in range(n)),
                  'lazy_conflict_reachable': sum(bool(mark[j]) and rows[j][6] == 4 for j in range(n))}
            assert st == w['statistics'][law][mode] == case['statistics'][law][mode]
            marks[law][mode] = mark;world_counts[law][mode] = st;totals[law][mode].update(st)
            for j, row in enumerate(rows):
                if mark[j] and row[6] == 3:
                    selected[law][mode].append({'ordinal': ordinal, 'case_id': case['case_id'], 'state': j,
                                               'R3_action': a0[j], 'e6_action': a1[j], 'saved_delta_signs': row[3:5]})
        assert all((not marks[law]['r3'][j] or marks[law]['union'][j])
                   and (not marks[law]['e6'][j] or marks[law]['union'][j]) for j in range(n))
        extra = sum(bool(marks[law]['union'][j]) and not marks[law]['r3'][j]
                    and not marks[law]['e6'][j] for j in range(n))
        assert extra == w['joint_closure_extra_states'][law] == case['joint_closure_extra_states'][law]
    assert offset == len(blob) and len(w['layout']) == 18
    for j, row in enumerate(rows):
        if row[6] == 4:
            conflicts.append({'ordinal': ordinal, 'case_id': case['case_id'], 'state': j,
                'saved_row': row, 'marks': {law: {mode: int(marks[law][mode][j]) for mode in marks[law]}
                                          for law in marks}})
    operations.update(w['counts'])
    all_cases.append({'ordinal': ordinal, 'case_id': case['case_id'], 'states': n, 'statistics': world_counts,
                      'joint_closure_extra_states': w['joint_closure_extra_states']})
assert len(all_cases) == 177 and sum(x['states'] for x in all_cases) == 76984
assert body_bytes == 2771424 == v['counts']['reachability_body_bytes']
for k, number in operations.items():
    assert number == v['counts'][k], k
assert v['counts']['graph_call_intents'] == v['counts']['graph_calls'] == 177
assert all(v[k] == 0 for k in ['saved_value_Fraction_parses', 'new_Gamma_rows',
    'new_probability_normalizations', 'new_Actor_calls', 'new_parent_or_selected_policy_DP_passes',
    'new_solver_training_or_parameter_candidates', 'new_native_head_calls'])
artifacts = [save('ALL177_SAVED_STREAM_STATISTICS.json', {'cases': all_cases, 'totals': totals}),
             save('REACHABLE_RESTORATION_IDENTITIES.json', selected),
             save('THREE_CONFLICT_REACHABILITY.json', {'conflicts': conflicts})]
cost = {k: v[k] for k in ['counts', 'counter_scope', 'worker_cpu_ns_before_final_JSON',
        'worker_process_cpu_total_ns_before_final_JSON', 'worker_wall_ns_before_final_JSON',
        'floating_environment_metadata_calls']}
cost['parent'] = {k: p[k] for k in ['child_wait4', 'parent_initial_rusage', 'parent_final_rusage',
    'parent_cpu_increment_ns', 'parent_cpu_increment_ns_after_archive', 'parent_process_cpu_ns',
    'parent_wall_ns', 'parent_wall_ns_after_archive', 'physical_venue']}
artifacts.append(save('ORIGINAL_COST_AND_COUNTS.json', cost))
review = {'schema': 'after-only-full-byte-stream-review-v1', 'passed': True,
    'archive_members_verified': archive_members, 'manifest_files_verified': len(m['files']),
    'retained_work_files_verified': len(p['retained_outputs']), 'scientific_index_files_verified': len(i['files']),
    'worlds': 177, 'state_rows': 76984, 'mode_state_mark_and_parent_words': 461904,
    'reachability_body_bytes': body_bytes, 'reached_witness_nodes_including_roots': witness_nodes,
    'totals': totals, 'union_reachable_restorations': {k: selected[k]['union'] for k in selected},
    'conflicts': conflicts, 'archive': p['output_archive'], 'process': pin((R / 'PROCESS_RECEIPT.json').read_bytes()),
    'result': e['result'], 'artifacts': artifacts, 'after_only_cpu_ns': time.process_time_ns() - START,
    'new_graph_traversals_or_edge_reads': 0, 'new_Fraction_Gamma_Actor_value_DP_native_training': 0,
    'scope': 'authenticate whole bytes, decode saved streams and labels, recount their metadata; does not reconstruct edges or rerun graph or value algorithms',
    'original_execution_directory_unchanged': True}
r = save('BYTE_AND_STREAM_REVIEW.json', review)
print(json.dumps({'review': r, 'archive_members': archive_members, 'totals': totals,
    'union_restorations': review['union_reachable_restorations'], 'conflicts': conflicts,
    'after_only_cpu_ns': review['after_only_cpu_ns']}, ensure_ascii=False))
