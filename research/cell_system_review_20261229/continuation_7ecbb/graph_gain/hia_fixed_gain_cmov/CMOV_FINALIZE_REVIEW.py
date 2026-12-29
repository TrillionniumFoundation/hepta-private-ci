import argparse
import collections
import gzip
import copy
import hashlib
import json
from pathlib import Path

D = Path(__file__).resolve().parent
BASE = D.parent
parser = argparse.ArgumentParser(description='Read-only CMOV proof/measurement/cost recheck; no VM/native execution.')
parser.add_argument('--output-dir', type=Path, required=True)
args = parser.parse_args()
T = args.output_dir.resolve()
if T == D:
    parser.error('output directory must differ from the retained evidence directory')
T.mkdir(parents=True, exist_ok=True)
R = D
load = lambda p: json.loads(p.read_bytes())
sha = lambda b: hashlib.sha256(b).hexdigest()
pre = load(D/'CMOV_BINDING_PRECHECK.json')
measure_check = load(T/'CMOV_MEASUREMENTS_PRECHECK.json')
mraw = gzip.decompress((R/'measurements.json.gz').read_bytes())
craw = gzip.decompress((R/'full_cost_ledger.json.gz').read_bytes())
assert len(mraw) == 2020651 and sha(mraw) == '14055f94c62f6140a6fc69e13dd9d55cb70a15fca8165474882fe1aaac8f5250'
assert len(craw) == 1481701 and sha(craw) == '60dd630b33d979e24bcd78a6a01499c72192faea634982161a9b5816610cea86'
m,c = json.loads(mraw),json.loads(craw)
files = []
for item in pre['retained_file_identities']:
    b = (D/item['file']).read_bytes()
    assert len(b) == item['bytes'] and sha(b) == item['sha256']
    files.append(dict(item, unchanged=True))
for name, expected in pre['input_snapshot'].items():
    b=(D/name).read_bytes();assert sha(b)==expected
    files.append({'file':name,'bytes':len(b),'sha256':expected,'unchanged':True})
plan_raw=(D/'inputs/CMOV_PLAN.json').read_bytes()
plan=json.loads(plan_raw)
assert sha(plan_raw)==pre['plan_artifact']['sha256']
assert plan['core_sha256']==pre['core']['sha256']
assert plan['instruction_selection']['scalar_select']=='cmov_scalar'
assert plan['value_registers']=={}
assert sha(json.dumps(plan,sort_keys=True,separators=(',',':')).encode())==pre['normalized_plan_sha256']
evaluation=load(D/'evaluation_receipt.json')
assert evaluation==pre['evaluation_receipt']
assert evaluation['measurements']['sha256']==sha(mraw)
assert evaluation['full_cost_ledger']['sha256']==sha(craw)
assert evaluation['context']==m['context']==c['context']==pre['context']
assert evaluation['candidate_artifact']==evaluation['baseline_artifact']==m['candidate_artifact']==m['baseline_artifact']==pre['native_artifact']
assert evaluation['candidate_core_sha256']==evaluation['baseline_core_sha256']==pre['core']['sha256']
assert all(evaluation[k] is True for k in ['planned_workload_complete','report_complete','termination_confirmed'])
assert evaluation['adopted'] is False and evaluation['net_optimization_benefit_proved'] is False
objective_raw=(BASE/'hia_fixed_gain_masked_inputs/objective.json').read_bytes()
objective=json.loads(objective_raw)
required=['core_admission','behavior_equivalence','encoding_check','lowering_refinement']
assert sha(objective_raw)==m['objective']['sha256']
assert objective['required_claims']==required
assert [claim['claim'] for claim in pre['required_claims']]==required
assert all(claim['status']=='proved' for claim in pre['required_claims'])
policy_raw=(BASE/'hia_fixed_gain_masked_inputs/cost_policy.json').read_bytes()
policy=json.loads(policy_raw)
assert policy['external_costs']==c['external_costs']=={'discovery_wall_ns':None,'model_tokens':None,'model_wall_ns':None}
assert policy['external_costs_complete'] is False and c['external_costs_complete'] is False
assert policy['expected_invocations']==c['future_execution_count']=='0'
assert c['full_search_cost_complete'] is False and c['net_optimization_benefit_proved'] is False
assert c['adoption_wall_ns'] is None and c['entries_truncated'] is False
entries=c['entries'];context=c['context']['id']
scoped=[e for e in entries if e['context_id']==context]
unscoped=[e for e in entries if e['context_id'] is None]
other=[e for e in entries if e['context_id'] not in (context,None)]
assert len(entries)==6680 and len(scoped)==8 and len(unscoped)==6672 and not other
assert len({e['sequence'] for e in entries})==len(entries)
assert all(a['sequence']<b['sequence'] for a,b in zip(entries,entries[1:]))
assert all(int(e['wall_ns'])>=0 for e in entries)
assert sum(int(e['wall_ns']) for e in scoped)==int(c['context_tool_wall_ns_before_evaluation'])==81430416269
assert sum(int(e['wall_ns']) for e in unscoped)==int(c['unattributed_discovery_artifact_read_wall_ns'])==2338720249816
rejected=[e for e in scoped if e['status']=='rejected']
assert c['failed_attempts_retained'] is True
assert len(rejected)==1 and rejected[0]['details']['error']['code']=='E_HIA_CLAIM_REQUIRED'
assert rejected[0]['tool']=='hia_evaluate'
normal_wall=sum(int(m['native_runs'][a]['normal']['wall_ns']) for a in ('baseline','candidate'))
trap_wall=sum(int(t['wall_ns']) for a in ('baseline','candidate') for t in m['native_runs'][a]['traps'])
assert normal_wall+trap_wall==int(c['native_child_wall_ns'])==45935218548
assert int(c['evaluation_wall_ns_through_report'])>=normal_wall+trap_wall
manifest=load(D/'EVALUATION_ARTIFACTS.json')
retained={}
retained_bytes={}
for name, item in manifest['files'].items():
    compressed=(D/item['retained_file']).read_bytes()
    raw=gzip.decompress(compressed)
    assert len(compressed)==item['compressed_bytes'] and sha(compressed)==item['compressed_sha256']
    assert len(raw)==item['raw_bytes'] and sha(raw)==item['raw_sha256']
    retained[name]=dict(item,verified=True)
    retained_bytes[name]=raw
for page_name, raw_name, expected_pages in [('measurements_read_pages.json','measurements.json',31),('cost_read_pages.json','full_cost_ledger.json',23)]:
    page_record=json.loads(retained_bytes[page_name])
    pages=page_record['pages']
    assert len(pages)==expected_pages and page_record['raw_content_reassembled_without_numeric_reserialization'] is True
    assert page_record['artifact']['sha256']==sha(retained_bytes[raw_name])
    contents=[]
    request_ids=set()
    cursors=set()
    for index,page in enumerate(pages):
        response=page['response'];result=response['result']
        assert page['complete'] is True and response['status']=='completed'
        assert result['encoding']=='utf8' and result['artifact']==page_record['artifact']
        assert response['request_id'] not in request_ids;request_ids.add(response['request_id'])
        if index+1<len(pages):
            assert result['next_cursor'] is not None and result['next_cursor'] not in cursors
            cursors.add(result['next_cursor'])
        else:
            assert result['next_cursor'] is None
        contents.append(result['content'])
    assert ''.join(contents).encode('utf-8')==retained_bytes[raw_name]
    retained[page_name]['verified_pages']=len(pages)
    retained[page_name]['verbatim_content_reassembly_matched']=True

cost={
    'raw':{'path':str(R/'full_cost_ledger.json.gz'),'bytes':len(craw),'sha256':sha(craw)},
    'scope':c['scope'],'selected_entries':len(entries),'entries_truncated':c['entries_truncated'],
    'entry_sequence_range':[entries[0]['sequence'],entries[-1]['sequence']],
    'sequence_ids_unique_and_increasing':True,'sequence_ids_contiguous':False,
    'context_entries':len(scoped),'context_tool_wall_ns_before_evaluation':c['context_tool_wall_ns_before_evaluation'],
    'context_records':scoped,
    'unscoped_entries':len(unscoped),'unscoped_tool_counts':dict(collections.Counter(e['tool'] for e in unscoped)),
    'unscoped_status_counts':dict(collections.Counter(e['status'] for e in unscoped)),
    'unattributed_discovery_artifact_read_wall_ns':c['unattributed_discovery_artifact_read_wall_ns'],
    'other_context_entries_in_this_selected_report':len(other),
    'evaluation_wall_ns_through_report':c['evaluation_wall_ns_through_report'],
    'native_child_wall_ns':c['native_child_wall_ns'],
    'native_normal_child_wall_ns_sum':str(normal_wall),'native_abort_child_wall_ns_sum':str(trap_wall),
    'native_child_wall_matches_measurement_subprocess_sum':True,
    'external_cost_source':c['external_cost_source'],'external_costs':c['external_costs'],
    'external_costs_complete':False,'full_search_cost_complete':False,
    'failed_attempts_retained_in_reported_scope':True,'same_context_rejected_evaluation_count':1,
    'adoption_wall_ns':None,'future_execution_count':c['future_execution_count'],
    'net_optimization_benefit_proved':False,
    'interpretation':[
      'The 6672 unscoped entries are an unattributed observed prefix and cannot all be charged uniquely to this candidate or this research run.',
      'The current evaluation-through-report cost is separate from the eight earlier context-tagged requests. Native child wall time is nested inside evaluation wall time and must not be added a second time.',
      'The selected sequence IDs have gaps. entries_truncated=false describes this retained selected report, not a complete contiguous global tool history.',
      'The failed old masked evaluation and its preceding timeout request are retained in this context; this is not a complete cost reconstruction of every earlier candidate in other contexts.',
      'Unknown caller/model/discovery costs remain null. No future invocation or adopted optimization is demonstrated.'
    ]}
proof=copy.deepcopy(pre)
for key in ['pending','evaluation_receipt','review_status']:
    proof.pop(key,None)
measure=copy.deepcopy(measure_check)
measure.pop('case_review')
measure['status']='all_512_cases_and_both_arms_verified'
result={'schema':'hepta.cmov-independent-review.v1',
    'status':'passed_for_frozen_scalar_core_native_refinement_and_complete_workload',
    'review_scope':'Independent read-only binding/proof, complete frozen measurement and complete retained cost-ledger review. This is not an execution rerun or production-system qualification.',
    'reviewer_new_native_executions':0,'reviewer_new_vm_executions':0,'reviewer_git_operations':0,
    'proof_files_revalidated_unchanged':files,
    'proof_and_binding':proof,'measurements':measure,'cost_ledger':cost,
    'retained_gzip_verification':retained,
    'objective':objective,'cost_policy':policy,
    'evaluation_receipt':evaluation,
    'raw_evaluation_artifacts_exactly_bound_to_receipt':True,
    'all_four_original_required_claims_retained_and_proved':True,
    'machine_plan_preservation_substituted_for_independent_refinement':False,
    'pending_required_artifacts':[],
    'remaining_boundaries':[
      'One unsigned scalar acyclic six-word fixed-gain ABI under the declared caller/loader and independent-model assumptions.',
      'Core behavior_equivalence is canonical identity; plan preservation is relative to canonical lowering; final native lowering_refinement is the separate independent check.',
      'Measurements exercise 512 unique inputs twice, once per self-baseline arm; they do not constitute 1024 different inputs or another universal proof.',
      'Native abort observations preserve return-versus-abort behavior; individual HIA trap codes are not preserved by the native ABI.',
      'artifact_bytes baseline=candidate=13728, outcome unchanged, adopted=false, net optimization benefit not proved.',
      'No production TemporalV2 borrowed-buffer qualification, seven-role production gain, complete graph native execution, learner improvement, routing adoption or RSI benefit is established.'
    ],
    'reproduction_audit_sources':{p.name:{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in [D/'CMOV_MEASUREMENTS_REVIEW.py',D/'CMOV_FINALIZE_REVIEW.py']}}
(T/'CMOV_REVIEW.recomputed.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
frozen_bytes=(D/'CMOV_REVIEW.json').read_bytes()
assert sha(frozen_bytes)=='31f80df4c1a533444c7e674fbaea42b691920a86564aad1f14a0a011dbe51b4c'
frozen=json.loads(frozen_bytes)
def substantive(value):
    value=copy.deepcopy(value)
    value['measurements']['raw'].pop('path')
    value['measurements']['frozen_workload'].pop('path')
    value['cost_ledger']['raw'].pop('path')
    value.pop('reproduction_audit_sources')
    value.pop('retained_gzip_verification',None)
    return value
assert substantive(frozen)==substantive(result)
portable={'schema':'hepta.cmov-portable-recheck.v1','status':'substantive_fields_identical',
    'frozen_review_sha256':sha(frozen_bytes),'recomputed_review_sha256':sha((T/'CMOV_REVIEW.recomputed.json').read_bytes()),
    'comparison_exclusions':['measurements.raw.path','measurements.frozen_workload.path','cost_ledger.raw.path','reproduction_audit_sources','retained_gzip_verification'],
    'exclusion_reason':'Only historical versus current I/O locations, hashes of portable I/O adapters, and the newly explicit gzip/page-byte checks differ.',
    'retained_gzip_verification':retained,'native_executions':0,'vm_executions':0}
(T/'PORTABLE_RECHECK.json').write_text(json.dumps(portable,indent=2)+'\n')

print(json.dumps({'path':str(T/'CMOV_REVIEW.recomputed.json'),'bytes':(T/'CMOV_REVIEW.recomputed.json').stat().st_size,'sha256':sha((T/'CMOV_REVIEW.recomputed.json').read_bytes()),'review_status':result['status'],'pending':[]}))
