"""After-only exact checks of the completed runs. No model or solver imports."""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'root_wsp_v94_continuation/b49_boundary_repair'
PRODUCER = HERE / 'producer_frozen_v2/actual_producer_v2'
sha = lambda raw: hashlib.sha256(raw).hexdigest()


def checked(path, identity):
    raw = path.read_bytes()
    assert len(raw) == identity['bytes'] and sha(raw) == identity['sha256']
    return raw


a_raw = checked(HERE/'actual_v1/RESULT.json', {'bytes':6864,'sha256':'af47ff4ac7e17634d2174a19cfd6b5954e16224589430a63856f7f77d4482424'})
b_raw = checked(PRODUCER/'RESULT.json', {'bytes':4806,'sha256':'908d2d98814c8dc353140ade1e87e9fa67612d331ca08d62ef6425b502b5b3a7'})
system_raw = checked(OLD/'inputs/LINEAR_SYSTEM.private.json', {'bytes':685126,'sha256':'cd16caee7a92708aedcaad8a8ee236fa2576ecfaa3627062dabcecb230e5d73a'})
a, b, system = map(json.loads, (a_raw, b_raw, system_raw))
rows, actions, scores = {}, {}, {}
for role in ('parent', 'naive', 'robust'):
    data = {name:checked(PRODUCER/ident['name'],ident) for name,ident in b['refs'][role].items()}
    rows[role], actions[role], scores[role] = json.loads(data['rows']), data['actions'], data['Q6']
    assert len(rows[role]) == len(actions[role]) == 1236 and len(scores[role]) == 59328
    assert all(row['support_row']==i and row['actual_action']==actions[role][i] for i,row in enumerate(rows[role]))
    if role != 'parent':
        assert [r['teacher'] for r in rows[role]] == [r['teacher'] for r in rows['parent']]
        assert all(scores[role][48*i:48*i+32]==scores['parent'][48*i:48*i+32] for i in range(1236))
        assert [i for i,r in enumerate(rows[role]) if r['actual_action']!=r['teacher']] == b['stats'][role]['mismatches']
failed = json.loads(checked(HERE/'actual_v1/NAIVE_FAILED_ROWS.private.json', a['naive']['failed_rows']))
mapping = []
for row in failed:
    match = [d for d in system['descriptions'] if d['first_inequality']<=row['row']<d['first_inequality']+d['inequalities']]
    assert len(match)==1
    d=match[0]
    mapping.append({'constraint_row':row['row'],'support_row':d['support_row'],'teacher':d['teacher'],'constraint_kind':d['kind']})
assert sorted(x['support_row'] for x in mapping)==b['stats']['naive']['mismatches']
old_actions = (OLD/'producer_frozen_v1/actual_producer_v1/candidate_ACTIONS.u8').read_bytes()
assert actions['robust']==old_actions
bad_parent={i for i,r in enumerate(rows['parent']) if r['actual_action']!=r['teacher']}
bad_naive=set(b['stats']['naive']['mismatches'])
assert len(bad_parent)==24 and len(bad_naive)==11
report={'schema':'root-b49-storage32-preserved-output-audit-v1','A_RESULT_sha256':sha(a_raw),'B_RESULT_sha256':sha(b_raw),
    'all9_producer_referenced_outputs_complete_SHA_checked':True,'all3_actions_and_rows_agree':True,
    'both_candidates_Q0_to_Q3_all_bytes_match_parent':True,'exact_constraint_failures_map_to_actual11_bad_actions':mapping,
    'parent_teacher_errors':24,'naive_teacher_errors':11,'naive_introduced_errors_on_parent_correct':len(bad_naive-bad_parent),
    'naive_retained_errors_on_parent_wrong':len(bad_naive&bad_parent),'naive_corrected_parent_errors':len(bad_parent-bad_naive),
    'robust_teacher_errors':0,'robust_all1236_actions_equal_V94_F64_accepted':True,'old_F64_actions_sha256':sha(old_actions),
    'new_model_solver_PMF_world_calls':0,'new_root_quality_distribution_calculation':False}
raw=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
with (HERE/'PRESERVED_OUTPUT_AUDIT.json').open('xb') as stream:stream.write(raw)
print(json.dumps({'completed':True,'bytes':len(raw),'sha256':sha(raw),'new_science_calls':0},sort_keys=True))
