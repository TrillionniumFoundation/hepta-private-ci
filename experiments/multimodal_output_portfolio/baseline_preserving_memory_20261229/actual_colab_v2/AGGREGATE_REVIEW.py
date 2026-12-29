import collections,hashlib,json,sys
from pathlib import Path
root=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/baseline_preserving_functional_colab_v2')
with (root/'AGGREGATE_REVIEW.py').open('x') as f:f.write(json.load(sys.stdin)['source'])
p=root/'public_review/results/QUALIFICATION.json'
report=json.loads(p.read_text());receipt=json.loads((root/'public_review/RUN_RECEIPT.json').read_text())
groups={name:[r for r in report['cases'] if r['group']==name] for name in report['group_records']}
checks={};counters=collections.Counter()
def identity(p):
 data=p.read_bytes();return dict(path=str(p),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def verify_ledger(row,events):
 ledger=row['ledger'];assert events
 remaining=events[0]['budget_before']
 for event in events:
  assert event['budget_before']==remaining
  assert all(type(event[k]) is int for k in ('inputs','budget_before','charged','remaining','base_reserve','position_after'))
  assert event['inputs']>0 and event['charged']>=4*event['inputs']
  assert event['remaining']==remaining-event['charged'] and event['remaining']>=event['base_reserve']>=0
  remaining=event['remaining']
 assert ledger['remaining']==remaining
 assert remaining==events[0]['budget_before']-4*ledger['base_tokens']-2*ledger['memory_attempt_tokens']-3*ledger['memory_init_attempts']
 assert ledger['base_completed_tokens']<=ledger['base_tokens']
 counters['ledger_events_checked']+=len(events)
for row in groups['short']:
 assert row['original_result_object_preserved'] and row['memory_constructions']==row['memory_forwards']==0
 assert row['baseline_calls']==row['baseline_token_inputs']==len(row['tokens'])
 assert all(s['logit_error']==s['cache_error']==0 for s in row['steps'])
 verify_ledger(row,[s['event'] for s in row['steps']]);counters['short_stream_steps']+=len(row['steps'])
checks['short_exact_base_and_no_optional']=True
for row in groups['generation']:
 direct,wrapped=row['direct'],row['wrapped']
 assert direct['tokens']==wrapped['tokens'] and direct['rng_sha256']==wrapped['rng_sha256']
 assert len(direct['trace'])==len(wrapped['trace'])==16
 for a,b in zip(direct['trace'],wrapped['trace']):
  assert all(a[k]==b[k] for k in ('step','input_count','token','logits_sha256','cache_sha256'))
  assert a['returned_original_object'] and b['returned_original_object']
 assert [a['input_count'] for a in wrapped['trace']]==[len(row['prompt'])]+[1]*15
 assert wrapped['baseline_token_inputs']==direct['baseline_token_inputs']==len(row['prompt'])+15
 assert wrapped['baseline_calls']==direct['baseline_calls']==16
 assert wrapped['memory_constructions']==wrapped['memory_forwards']==0
 verify_ledger(wrapped,[a['event'] for a in wrapped['trace']]);counters['generated_steps']+=16
checks['actual_cached_generation_identical']=True
for row in groups['switch']:
 assert row['optional_parameters']==10624 and row['controller_parameters']==0 and row['combined_model_parameters']==35712
 assert row['memory_sees_inactive_tokens'] is False and row['optional_parameters_frozen']
 positions=[i for i,a in enumerate(row['actions']) if a=='MEMORY']
 assert row['memory_consumed_positions']==positions and row['memory_token_inputs']==row['memory_calls']==len(positions)
 assert row['baseline_calls']==row['baseline_token_inputs']==len(row['tokens'])==12
 assert row['max_active_logit_change']>1e-8
 for s in row['trace']:
  assert s['logit_error']==s['fast_cache_error']==s['memory_cache_error']==0
  assert s['cache_storage_disjoint'] and s['base_skipped_optional_cache_unchanged'] and s['global_rng_unchanged']
 verify_ledger(row,[s['event'] for s in row['trace']]);counters['switch_steps']+=len(row['trace'])
checks['actual_memory_branch_manual_reference_identical']=True
assert collections.Counter(r['kind'] for r in groups['fault'])==dict(budget=3,exception=3,nan=3,forward_exception=3)
for row in groups['fault']:
 assert all(s['logit_error']==s['cache_error']==0 and s['original_object'] for s in row['trace'])
 verify_ledger(row,[s['event'] for s in row['trace']])
 if row['kind']=='budget':assert row['guard_rejected_before_call'] and row['memory_constructions_attempted']==row['memory_forward_attempts']==0
 else:assert row['optional_retry_rejected_before_call']
 if row['kind']=='exception':assert row['ledger']['remaining']==2 and row['memory_constructions_attempted']==1 and row['memory_forward_attempts']==0
checks['optional_failure_cost_and_explicit_fallback']=True
for row in groups['baseline_failure']:
 assert row['actual_baseline_forwards']==row['baseline_attempts']==2
 assert row['ledger']==dict(future_inputs=1,remaining=9,consumed_inputs=2,base_tokens=2,base_completed_tokens=1,memory_attempt_tokens=0,memory_completed_tokens=0,memory_init_attempts=0,terminated=True)
 assert row['cache_invalidated'] and row['fallback_returned'] is False and row['memory_constructions']==row['memory_forwards']==0
 assert len(row['retries'])==2 and all(r['rejected'] and r['ledger_unchanged'] and r['calls_unchanged'] for r in row['retries'])
 verify_ledger(row,[row['first_event'],row['failure_event']]);counters['poisoned_retry_rejections']+=2
checks['baseline_failure_debit_and_no_free_retry']=True
assert len(groups['admission'])==1 and len(groups['admission'][0]['cases'])==7 and all(r['passed'] for r in groups['admission'][0]['cases'])
checks['seven_admission_cases_present']=True
summary=dict(schema='hepta.baseline-preserving-actual-summary.v2',all_passed=True,source_freeze_sha256=report['source_freeze_sha256'],provider='colab',account='sunfo',request_id='ndu-portfolio-ca8ebade3ce1-base-20261229-v2',scientific_seconds=report['elapsed_seconds'],transport_seconds=receipt['elapsed_seconds'],child_peak_rss_kib=receipt['child_peak_rss_kib'],actual_limits=receipt['actual_resource_limits'],python=receipt['python'],torch=report['torch'],training_steps=0,optimizer_steps=0,natural_quality_evaluated=False,ndu_solver_used=False,group_records=report['group_records'],records=len(report['cases']),individual_cases=52,independent_checks=checks,counters=dict(counters),max_one_shot_vs_stream_logit_error=max(r['one_shot_vs_stream_logit_error'] for r in groups['short']),max_one_shot_vs_stream_cache_error=max(r['one_shot_vs_stream_cache_error'] for r in groups['short']),one_shot_vs_stream_tolerance=2e-5,min_active_memory_logit_change=min(r['max_active_logit_change'] for r in groups['switch']),max_active_memory_logit_change=max(r['max_active_logit_change'] for r in groups['switch']),baseline_parameters=25088,optional_parameters=10624,total_parameters_when_optional_instantiated=35712,fast_cache_tensor_bytes=512,optional_cache_tensor_bytes=256,cost_units=dict(base_per_input=4,optional_per_attempted_input=2,optional_construction_attempt=3),baseline_failure_each_seed=dict(actual_base_calls=2,accepted_base_outputs=1,remaining=9,terminated=True,retry_additional_calls=0),optional_constructor_failure_idle=2,weights_unchanged=all(r['weights_unchanged'] for r in report['baselines']),seeds=[r['seed'] for r in report['baselines']],raw_evidence=[identity(p),identity(root/'public_review/RUN_RECEIPT.json'),identity(root/'ARTIFACT_REVIEW.json'),identity(root/'collected_private/baseline_preserving_functional_results.zip'),identity(root/'collect.stdout')],limitations=['Functional preservation at the declared API/profile only; no natural-quality gain or learned optimal controller was evaluated.','Logical cost units are not hardware FLOPs or wall-clock time.','Optional memory observes selected active positions only; it is not claimed to summarize all inactive history.','One-shot parallel scan differs from cached streaming at floating-point scale; BASE and direct original calls use identical chunking and are exactly matched.'])
with (root/'RESULT_SUMMARY.json').open('x') as f:json.dump(summary,f,indent=2,allow_nan=False);f.write('\n')
print(json.dumps(dict(summary=identity(root/'RESULT_SUMMARY.json'),checks=checks,counters=dict(counters))),flush=True)
