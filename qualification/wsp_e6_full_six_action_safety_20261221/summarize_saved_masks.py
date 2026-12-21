"""Descriptive saved-mask counts only: no new advantages, scores, or policy."""
import ast,gzip,hashlib,json,struct,time,zipfile
from pathlib import Path
b=Path(__file__).resolve().parent;n=b.parent;start=time.process_time()
r=json.loads((b/'execution_v1/RESULT_PUBLIC.json').read_bytes())
assert r['scientific_completed'] and r['all_input_and_source_bytes_postverified']
pins={x['name']:x for x in r['artifacts']}
def read(name):
    raw=(b/'execution_v1'/name).read_bytes();p=pins[name]
    assert len(raw)==p['bytes'] and hashlib.sha256(raw).hexdigest()==p['sha256']
    return raw
before=read('FULL_ROW_SAFE_MASK_BEFORE_OLD.u8');after=read('FULL_ROW_ALLOWED_MASK_AFTER_OLD.u8');group=read('FULL_GROUP_ALLOWED_MASK.u8')
br=(n/'e6_safe_action_structure/execution_v1/ROW_KNOWN_SAFE_MASK.u8').read_bytes()
bg=(n/'e6_safe_action_structure/execution_v1/GROUP_KNOWN_SAFE_MASK.u8').read_bytes()
assert hashlib.sha256(br).hexdigest()=='9b4e488250e8175091bb79864dd98cc6cee9db2b9922113f57a31a38287e8bfe'
assert hashlib.sha256(bg).hexdigest()=='c6bbc3bfe8aa7ec04d7e5710d572f0b063d33ba7f435ce174c14592500974638'
with zipfile.ZipFile(n/'e6_shared_solver/inputs/COMPLETE_GROUP_RECORDS.private.zip') as z:
    raw=z.read('TARGET_ROWS.private.json.gz');assert hashlib.sha256(raw).hexdigest()=='4a8764b2f0e3d96b89446352ea9cef1e3251719511bf59462b8aa8f154294a72'
    rows=json.loads(gzip.decompress(raw));ids=struct.unpack('<76984I',z.read('ROW_TO_GROUP.u32le'))
with zipfile.ZipFile(n/'e6_alias_preflight/inputs/INPUTS_FROZEN.zip') as z:source=z.read('original_source/joint_task.py')
labels=[ast.literal_eval(x.value) for x in ast.parse(source).body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='ACTIONS' for t in x.targets)][0]
by_action={x:0 for x in labels};bad=set();bad_extra=0
for i,row in enumerate(rows):
    known=(1<<row['old_action']) | (0 if row['unsafe'] else 1<<row['e6_action']);added=before[i] & ~known
    for a in range(6):
        if added & (1<<a):by_action[labels[a]]+=1
    if row['unsafe']:bad.add(ids[i]);bad_extra+=bool(added)
assert len(bad)==164 and sum(by_action.values())==31259
hist={str(k):sum(group[g].bit_count()==k for g in bad) for k in range(1,7)}
result=dict(status='DESCRIPTIVE_SAVED_MASK_COUNTS_ONLY',action_labels=list(labels),action_labels_source_sha256=hashlib.sha256(source).hexdigest(),
    added_safe_state_actions_before_original_allowed_by_action=by_action,
    full_safe_legal_state_actions_before_original_allowed=sum(x.bit_count() for x in before),
    full_allowed_state_actions_after_original_allowed=sum(x.bit_count() for x in after),
    states_with_added_choices_after_original_allowed=sum(bool(x & ~y) for x,y in zip(after,br)),
    group_action_occurrences_added_after_old_and_alias_intersection=sum((x & ~y).bit_count() for x,y in zip(group,bg)),
    original227_bad_states_with_safe_third_action_before_old_filter=bad_extra,
    original164_bad_group_full_safe_cardinalities=hist,
    original164_bad_groups_with_alternatives_to_R3=sum(group[g].bit_count()>1 for g in bad),
    original_two_forced_group_masks={str(g):group[g] for g in (16919,17773)},
    new_advantage_evaluations=0,new_head_DP_solver_candidates=0,CPU_seconds=time.process_time()-start)
assert result['original_two_forced_group_masks']=={'16919':32,'17773':4}
(b/'DESCRIPTIVE_MASK_SUMMARY.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True))
