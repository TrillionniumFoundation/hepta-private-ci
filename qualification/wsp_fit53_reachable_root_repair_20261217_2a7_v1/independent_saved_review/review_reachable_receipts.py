"""Frozen full scope, six endpoints and workload accounting; no new science."""
from pathlib import Path
import gzip,hashlib,json
R=Path('/tmp/hepta-reachable-root-repair-2a7-v1');D=Path('/tmp/hepta-literature-postcutoff-20261217')
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def main():
    m=R/'SCIENTIFIC_OUTPUT_MANIFEST.json'
    assert sha(m.read_bytes())=='83e7f21bf9c537045e6bba9e9c3fe65b25ed3bd9bb2ea049dfaaebe19712690b'
    rows=read(m)['files']
    for row in rows:
        raw=(R/row['path']).read_bytes();assert (len(raw),sha(raw))==(row['bytes'],row['sha256'])
    result=read(R/'output/RESULT.json');cost=result['cost']
    a=read(D/'reachable_saved_review_A/REVIEW.json');b=read(D/'reachable_saved_review_B/REVIEW.json');same=[]
    for k in range(1,4):
        p=R/f'output/root_selected/candidate_{k:02d}/CANDIDATE_FROZEN.safetensors'
        q=R/f'output/saved_gate/candidate_{k:02d}/CANDIDATE_FROZEN.safetensors'
        assert p.read_bytes()==q.read_bytes();same.append({'round':k,'sha256':sha(p.read_bytes())})
    for x in (a,b):assert [c['root_floor_pass'] for c in x['candidates']]==[False,False,True]
    assert cost['baseline_actor_calls']==71433 and cost['candidate_actor_calls']==6*71433
    assert cost['direct_representation_calls']==71433 and cost['solver_calls']==cost['candidate_F32_roundings']==6
    assert cost['fresh_value_passes']==6*161*2 and cost['fresh_value_updates']==6*71433*2
    assert cost['baseline_residual_rows']==57981*3*2+13452*2*2
    assert cost['actual_margin_checks']==a['cost']['actual_margin_checks']+b['cost']['actual_margin_checks']
    assert cost['safe_action_law_checks']==a['cost']['selected_safe_action_law_checks']+b['cost']['selected_safe_action_law_checks']
    assert cost['reachability_passes']==a['cost']['saved_boolean_reach_passes']+b['cost']['saved_boolean_reach_passes']
    count=a['cost']['teacher_current_action_law_checks']+b['cost']['teacher_current_action_law_checks']
    for arm in ('root_selected','saved_gate'):
        pre=json.loads(gzip.decompress((R/f'output/{arm}/candidate_01/PRECEDING_CANDIDATE_REACH.private.json.gz').read_bytes()))
        count+=2*sum(len(x['union']) for x in pre['reachable'])
    assert count==cost['teacher_current_action_law_checks']
    assert result['all_input_and_source_pins_unchanged'] and result['status']=='completed'
    totals={k:a['cost'].get(k,0)+b['cost'].get(k,0) for k in a['cost']}
    final=a['candidates'][-1]
    output={'status':'PASS_SAVED_RECEIPTS_AND_COUNTS','manifest_sha256':sha(m.read_bytes()),
        'payload_files_verified':len(rows),'payload_bytes_verified':sum(x['bytes'] for x in rows),
        'final_result_sha256':sha((R/'output/RESULT.json').read_bytes()),'all_three_F32_endpoint_pairs_identical':same,
        'original_science_cost':cost,'independent_audit_counts':totals,
        'total_original_Actor_calls':cost['baseline_actor_calls']+cost['candidate_actor_calls'],
        'final_head_norm_from_initial_robust':final['certificate']['rounded']['head_norm_from_initial_robust'],
        'final_full_norm_from_original_parent':final['full_network_norm_from_original_parent'],
        'final_minimum_actual_margin':final['actual_margin'],
        'final_nonroot_regressions_vs_parent':{st:{l:d['states_below_parent'] for l,d in ls.items()} for st,ls in final['strata'].items()},
        'new_Actor':0,'new_solver':0,'new_policy_DP':0,'new_worlds_or_entropy':0,
        'audit_source_sha256':sha(Path(__file__).read_bytes())}
    (D/'REACHABLE_SAVED_RECEIPT_REVIEW.json').write_text(json.dumps(output,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in output.items() if k not in ('original_science_cost','all_three_F32_endpoint_pairs_identical')},sort_keys=True))
if __name__=='__main__':main()
