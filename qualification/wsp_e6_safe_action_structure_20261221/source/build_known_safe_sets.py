"""Conservative R3/e6 safe-action sets from already verified sign metadata."""
import gzip,hashlib,json,time
from pathlib import Path
import sys
import target_rows

p=Path(sys.argv[1]).resolve();raw_protocol=p.read_bytes();protocol=json.loads(raw_protocol)
for name,pin in protocol['source_pins'].items():
    raw=(Path(__file__).parent/name).read_bytes()
    assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
for pin in protocol['input_pins'].values():
    raw=Path(pin['path']).read_bytes()
    assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
out=Path(protocol['output']);out.mkdir()
(out/'CLAIM.json').write_text(json.dumps({'scientific_key':protocol['scientific_key'],
    'protocol_sha256':hashlib.sha256(raw_protocol).hexdigest(),'automatic_retry':False})+'\n')
started=time.process_time();wall=time.monotonic()
records=target_rows.load_group_records(Path(protocol['input_pins']['groups']['path']),protocol['input_pins']['groups'])
counts={'raw_rows':0,'groups':0,'new_action_advantage_values':0,'new_head_calls':0,
        'new_Actor_calls':0,'new_DP_calls':0,'new_solver_calls':0,'new_candidates':0}
row_masks=[];unclassified=[];rows=records['rows'];row_report=[]
for index,row in enumerate(rows):
    old,new=row['old_action'],row['e6_action']
    legal=sum((1<<a) for a,flag in enumerate(row['legal_mask']) if flag)
    known=(1<<old) | (0 if row['unsafe'] else (1<<new))
    required=sum((1<<a) for a in row['required_allowed'])
    safe=known & legal & required
    assert safe & (1<<row['target'])
    row_masks.append(safe);unclassified.append(legal & ~((1<<old)|(1<<new)))
    counts['raw_rows']+=1
group_masks=[];free_groups=[];forced_old=[];blocked_R3=[];extra_rows=[]
for gid,g in enumerate(records['groups']):
    mask=63
    for index in g['rows']:mask &= row_masks[index]
    assert mask and mask & (1<<g['target'])
    allowed=[a for a in range(6) if mask & (1<<a)]
    assert len(allowed)<=2
    bad=any(rows[i]['unsafe'] for i in g['rows'])
    assert all(rows[i]['unsafe']==bad for i in g['rows'])
    if bad:
        assert allowed==[g['old']];forced_old.append(gid)
    if g['old']!=g['e6'] and not bad and mask & (1<<g['old']):
        assert mask & (1<<g['e6']);free_groups.append(gid);extra_rows.extend(g['rows'])
    if not mask & (1<<g['old']):blocked_R3.append(gid)
    group_masks.append(mask);counts['groups']+=1
for name,values in [('ROW_KNOWN_SAFE_MASK.u8',row_masks),('ROW_OTHER_ACTIONS_UNCLASSIFIED.u8',unclassified),('GROUP_KNOWN_SAFE_MASK.u8',group_masks)]:
    (out/name).write_bytes(bytes(values))
details={'free_extra_reversion_groups':free_groups,'free_extra_reversion_rows':extra_rows,
         'required_227_reversion_groups':forced_old,'original_contract_blocks_R3_groups':blocked_R3}
(out/'GROUP_DETAILS.private.json.gz').write_bytes(gzip.compress((json.dumps(details,sort_keys=True)+'\n').encode(),mtime=0))
result={'status':'KNOWN_BINARY_SAFE_SET_STRUCTURE_COMPLETE','scientific_completed':True,
        'scientific_key':protocol['scientific_key'],'counts':counts,
        'full_six_action_advantages_available_in_this_input':False,
        'safety_source':'existing exact old-policy residual zero and e6-vs-R3 advantage union signs; no new advantages evaluated',
        'old_all_46686_numeric_protection_kept_as_separate_unchanged_gate':True,
        'full_old_numeric_gate_for_q0_checked':False,'old_abstract_required_allowed_applied':True,
        'nonempty_groups':sum(bool(m) for m in group_masks),
        'one_allowed_action_groups':sum(m.bit_count()==1 for m in group_masks),
        'two_allowed_action_groups':sum(m.bit_count()==2 for m in group_masks),
        'required_bad_reversion_groups':len(forced_old),'required_bad_reversion_rows':sum(rows[i]['unsafe'] for i in range(len(rows))),
        'additional_safely_revertible_groups':len(free_groups),'additional_safely_revertible_rows':len(extra_rows),
        'additional_safely_revertible_old49_rows':sum(rows[i]['original49'] for i in extra_rows),
        'R3_blocked_by_original_abstract_contract_groups':len(blocked_R3),
        'R3_blocked_by_original_abstract_contract_rows':sum(len(records['groups'][g]['rows']) for g in blocked_R3),
        'legal_but_unclassified_action_occurrences':sum(m.bit_count() for m in unclassified),
        'policy_selection_or_parameter_feasibility_claimed':False,'Fresh6_read':False,'blind_data_read':False,
        'cpu_seconds':time.process_time()-started,'wall_seconds':time.monotonic()-wall}
artifacts=[]
for f in sorted(out.iterdir()):
    b=f.read_bytes();artifacts.append({'name':f.name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
result['artifacts']=artifacts
(out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(json.dumps(result,sort_keys=True))
