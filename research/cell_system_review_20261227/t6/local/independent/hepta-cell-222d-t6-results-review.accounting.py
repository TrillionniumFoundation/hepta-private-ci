"""Additional saved-only aggregate/timing consistency; no numerical reevaluation."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

start_cpu,start_wall=time.process_time(),time.perf_counter()
base=Path('/tmp/hepta-cell-222d/t6-local/results')
source=Path('/tmp/hepta-cell-222d/repo/research/cell_system_review_20261227/t6')
audit_path=Path('/tmp/hepta-cell-222d-t6-results-review.json')
audit=json.loads(audit_path.read_text())
fits=json.loads((base/'FIT_RESULTS.json').read_text())
result=json.loads((base/'RESULT.json').read_text())
curves=[json.loads(line) for line in (base/'CANDIDATE_CURVES.jsonl').read_text().splitlines()]
checks=0

def check(condition,label):
    global checks
    if not condition:raise AssertionError(label)
    checks+=1

count_fields=['candidate_proposals','accepted_proposals','rejected_proposals','unused_candidate_budget','native_calls',
              'zero_actual_updates','candidate_objective_decreases','accepted_objective_decreases','certified_accepted_steps',
              'repeated_accepted_states','accepted_two_cycles']
groups=[('new_'+arm,[f for f in fits if f['domain']=='new_families' and f['arm']==arm],result['arms'][arm])
        for arm in ['fixed_normalized','monotone_backtracking']]
groups.append(('old_regressions',[f for f in fits if f['domain']=='old_T5_regression'],result['old_data_regression']['summary']))
for name,selected,summary in groups:
    for key in count_fields:check(summary[key]==sum(f[key] for f in selected),name+' '+key)
    expected={key:sum(f['logical_counts'][key] for f in selected)
              for key in selected[0]['logical_counts'] if key!='horizon'}
    check(summary['logical_counts']==expected,name+' complete logical counts')
    check(summary['stop_reasons']==dict(Counter(f['stop_reason'] for f in selected)),name+' stop reasons')
    for clock in ['cpu','wall']:
        key='training_'+clock+'_seconds_including_all_diagnostics'
        check(summary[key]==sum(f[key] for f in selected),name+' '+key)
        check(all(f[key]>=0 for f in selected),name+' nonnegative per-fit '+clock)
for row in curves:
    dot=sum(row['normalized_direction'][j]*row['reference_gradient'][j] for j in range(2))
    actual=sum(row['reference_gradient'][j]*(row['candidate_parameters_q32'][j]-row['parameters_q32'][j])/(1<<32) for j in range(2))
    check(dot==row['gradient_dot_reference'],'stored direction dot arithmetic')
    check(actual==row['reference_dot_actual_candidate'],'stored actual dot arithmetic')
new=[row for row in curves if row['domain']=='new_families']
old=[row for row in curves if row['domain']=='old_T5_regression']
same_paths=True
for seed in range(276001,276025):
    fixed=[row for row in new if row['seed']==seed and row['arm']=='fixed_normalized']
    adaptive=[row for row in new if row['seed']==seed and row['arm']=='monotone_backtracking']
    check(len(fixed)==len(adaptive),'same new-family path length')
    for a,b in zip(fixed,adaptive):
        for key in ['parameters_q32','candidate_parameters_q32','next_parameters_q32','step_q32','next_step_q32','accepted']:
            check(a[key]==b[key],'same fresh-family proposal/acceptance path')
    check(all(row['step_q32']==(1<<32)//32 for row in adaptive),'new adaptive line search never shrank')
order={name:(base/name).stat().st_mtime_ns for name in ['FIT_RESULTS.json','NATIVE_RECEIPT.json','ASSESSMENT_INPUTS.json','RESULT.json']}
check(order['FIT_RESULTS.json']<=order['NATIVE_RECEIPT.json']<=order['ASSESSMENT_INPUTS.json']<=order['RESULT.json'],
      'saved output write order agrees with frozen source')
lock=json.loads((source/'SOURCE_LOCK.json').read_text())
check(all(hashlib.sha256((source/name).read_bytes()).hexdigest()==digest for name,digest in lock['files'].items()),
      'all frozen source bytes remain unchanged after independent numerical review')
record={'status':'passed','checks':checks,'all_summaries_recomputed_from_fit_records':True,
        'all_direction_dots_recomputed_from_saved_components':True,'all_new_family_full_proposal_paths_identical':same_paths,
        'new_family_step_halvings':0,
        'old_regression_rejections':sum(not row['accepted'] for row in old),
        'old_regression_rejected_candidates_with_reported_decrease_beyond_tolerance':sum(
            not row['accepted'] and row['observed_candidate_change'] < -1e-12 for row in old),
        'saved_output_mtime_ns':order,'write_order_is_not_independent_data_custody':True,
        'frozen_sources_unchanged_at_end':True,
        'review_cost':{'cpu_seconds':time.process_time()-start_cpu,'wall_seconds':time.perf_counter()-start_wall,
                      'included_in_original_experiment_budget':False,'native_calls':0,'new_training':False},
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
audit['supplemental_accounting']=record
audit_path.write_text(json.dumps(audit,indent=2,sort_keys=True,allow_nan=False)+'\n')
print(json.dumps(record,indent=2))
print('OLD_REGRESSIONS')
for row in audit['fits']:
    if row['domain']=='old_T5_regression':print(json.dumps(row,sort_keys=True))
print('ALL_ASSESSMENTS')
for row in audit['new_assessment_outcomes']:
    arm=row['arms']['monotone_backtracking']
    print(row['seed'],arm['q32'],arm['reported_ndu'],arm['reported_gain'],row['paired_outcome'])
print('TOTALS',audit['total_proposals'],audit['total_accepted'],audit['total_rejected'],audit['total_unused'])
print('LOGICAL',json.dumps(audit['original_logical_counts'],sort_keys=True))
print('COUNTERS',json.dumps(audit['counters'],sort_keys=True))
