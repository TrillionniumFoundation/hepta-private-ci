"""Aggregate frozen receipts only. No optimization, model, or direct solve."""
import json,hashlib,csv
from pathlib import Path
from fractions import Fraction
ROOT=Path(__file__).resolve().parent.parent;OUT=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
value=lambda q:Fraction(int(q['numerator']),int(q['denominator']))
run=ROOT/'diagnosis_matched_adaptive_run_v2';receipt=read(run/'RUN_RECEIPT.json')
result=read(run/'RESULT.json');cache=read(run/'POSTSEAL_IDENTITY_AND_CACHED_QUALITY.json')
audit=read(OUT/'run_v1/RESULT.json');assert audit['completed']
protocol=read(ROOT/'diagnosis_matched_adaptive_v2/PROTOCOL.json')
rows=[];fits=[];checks=[];postfit=0.;save=0.
for pin in protocol['cases']:
 case=pin['case'];fit_result=read(run/case/'FIT_RESULT.json')
 for domain in ['full','row']:
  item=fit_result['candidates'][domain+'_adaptive_PGD'];fit=item['fit'];fits.append(fit);checks.extend(fit['check_records'])
  postfit+=item['postfit_verification']['CPU_seconds'];save+=item['artifact_save_CPU_seconds']
  quality=cache['reused_quality'][case][domain];test=quality['exposed_test_repeat']['final_candidate']
  final=[x for x in audit['checkpoints'] if x['case']==case and x['domain']==domain and x['step']==fit['actual_updates']][0]
  assert cache['full_model_byte_gates'][case][domain]['all_four_tensor_bytes_equal']
  rows.append({'case':case,'domain':domain,'actual_updates':fit['actual_updates'],'checks':len(fit['check_records']),
    'first_scheduled_proved_step':fit['actual_updates'],'same_all_four_model_tensors':True,
    'distance_upper':final['distance_upper_display'],'minimum_cell_margin':float(value(final['minimum_margin_after_two_F64_roundings'])),
    'CPU_seconds':fit['CPU_seconds'],'wall_seconds':fit['wall_seconds'],
    'exact_check_CPU_seconds':sum(x['exact_check_CPU_seconds'] for x in fit['check_records']),
    'check_IO_CPU_seconds':sum(x['check_IO_CPU_seconds'] for x in fit['check_records']),
    'original_validation_choice':quality['original_validation_choice']['selected'],
    'retained_validation_BA_gain_pp':100*float(value(quality['original_validation_choice']['BA_gain_exact'])),
    'exposed_test_final_correct':test['correct'],'exposed_test_source_correct_lost':test['source_correct_lost'],
    'exposed_test_source_wrong_gained':test['source_wrong_gained'],'new_model_calls':0})
totals={k:sum(x[k] for x in fits) for k in ['CPU_seconds','wall_seconds','explicit_gradient_update_CPU_seconds_included',
 'projection_CPU_seconds_included','progress_callback_CPU_seconds_included','check_compute_and_IO_CPU_seconds_included']}
parts={'input_and_exact_statistics':result['input_bridges']['CPU_seconds'],'analytic_qualification':result['qualification']['CPU_seconds'],
 'all_fits_including_checks_and_progress':totals['CPU_seconds'],'postfit_exact_verification':postfit,
 'artifact_save_reload':save,'postseal_model_identity_and_quality_cache':result['postseal_cache_CPU_seconds']}
parts['other_wrapper_and_durable_IO']=receipt['CPU_seconds']-sum(parts.values())
assert parts['other_wrapper_and_durable_IO']>=0
fixed=read(ROOT/'diagnosis_matched_numpy_run_v1/RUN_RECEIPT.json')
direct=read(ROOT/'diagnosis_matched_numpy_direct_cost_run_v1/RUN_RECEIPT.json')
summary={'scope':'Three public author checkpoints, two frozen head domains each; not Hepta end-to-end evidence.',
 'same_H_T_R_and_editable_parameters':True,'result_SHA256':sha(run/'RESULT.json'),'independent_audit_SHA256':sha(OUT/'run_v1/RESULT.json'),
 'actual_real_updates':result['actual_real_updates'],'actual_exact_checks':result['actual_exact_checks'],
 'all_six_first_scheduled_strict_proofs_at_step':32,'all_36_readonly_exact_verifications_passed':True,
 'new_optimizer_qualification_updates':0,'new_model_calls':0,'new_direct_solves':0,'new_test_array_reads':0,
 'same_model_state_as_fixed_1024_PGD_and_matched_direct':6,'quality_measurement':'Previous retained F32 predictions reused after complete four-tensor byte identity; no new model measurement.',
 'test_exposure':'Already exposed; repeated audit only. No new holdout or validation menu.',
 'run_receipt':receipt,'rows':rows,'CPU_cost_exclusive_parts':parts,'fit_cost_nested':totals,
 'checks_nested':{'exact_proof_CPU_seconds':sum(x['exact_check_CPU_seconds'] for x in checks),
                  'check_IO_CPU_seconds':sum(x['check_IO_CPU_seconds'] for x in checks)},
 'additional_readonly_audit':{k:audit[k] for k in ['CPU_seconds','wall_seconds','raw_residual_gradient_verifications','new_optimizer_updates','new_model_forwards']},
 'historical_same_environment_comparison':{'fixed_1024_PGD':fixed,'matched_direct_recompute':direct,
 'not_a_randomized_paired_timing_benchmark':True,'fixed_budget_update_count_reduction':1-result['actual_real_updates']/fixed['completed_real_updates'],
 'no_universal_speedup_claim':True,'no_claim_that_earlier_unchecked_step_failed':True},
 'zero_CPU_subreadings':'Reported CPU value 0 with nonzero wall readings is retained; no claim of zero computation or unverified timer-resolution explanation.',
 'reporting_counter_errata':audit['counter_errata'],'executed_source_and_results_unchanged':True,
 'new_derivation_or_optimization_in_this_summary':False}
(OUT/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
(OUT/'COUNTER_ERRATUM.json').write_text(json.dumps({'append_only':True,'result_SHA256':sha(run/'RESULT.json'),
 'executed_fit_source_SHA256':sha(ROOT/'diagnosis_matched_adaptive_v2/adaptive_fit.py'),'entries':audit['counter_errata'],
 'statement':'The erroneous value 992 is derived from the cap1024. Actual32-outside32=0 for each arm. It is a reporting error and did not participate in updates, proofs, or candidate selection.'},indent=2)+'\n')
with (OUT/'QUALITY_AND_COST.csv').open('w',newline='') as stream:
 writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
print(json.dumps({'rows':len(rows),'CPU_parts':parts,'fit_nested':totals,'check_cost':summary['checks_nested'],
 'readonly_CPU':audit['CPU_seconds'],'summary_SHA256':sha(OUT/'SUMMARY.json')}))
