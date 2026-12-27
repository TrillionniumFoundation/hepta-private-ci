"""Aggregate-only consistency review; no row targets, model weights or GPU."""
from pathlib import Path
import hashlib,json,math,os
ROOT=Path('/home/alex/hcsn_stem49878/worker_observer_v1/replay_20261227_v1')
REPORT_SHA='f3c916414a75e1940cc97212855f3582d68f9ad96ba62cb823e0d9cb1f18be56'
def main():
 os.umask(0o077);p=ROOT/'frozen_model_evaluation_v1/report.json';raw=p.read_bytes();assert hashlib.sha256(raw).hexdigest()==REPORT_SHA
 r=json.loads(raw);protocol=json.loads((ROOT/'protocol.json').read_text());checks={}
 def check(name,value):
  checks[name]=bool(value)
  if not value:raise AssertionError(name)
 check('frozen_protocol',r['protocol_sha256']=='d644659cbff07546a43ee21eeebee605734f0810d0b58de89894be1551d1727f')
 check('frozen_dataset',r['dataset_sha256']=='224a1edf83d5783e8c57f1b0dd0d9f8d36cd926cc41a0c494e703e53c502c79e')
 check('four_frozen_bindings',r['models']==protocol['models_frozen_before_cutoff'])
 check('counts',r['rows_total']==214 and r['primary_rows']==207)
 check('actual_cuda_qualified_profile',str(r['runtime_profile']['device']).startswith('cuda') and r['runtime_profile']==r['required_profile'])
 check('complete_capture',r['source_capture_complete'])
 for key in ('old_worker_test_arrays_or_labels_read','new_weights_fit','normalization_refit','threshold_or_checkpoint_selection','online_prediction','prelaunch_decision','calibration_claim','semantic_task_success_or_utility_claim'):check('false_'+key,r[key] is False)
 metrics=protocol['fixed_metrics_for_root_ABI'];delta_error=0.;group_error=0.
 for cohort,n in [('primary_all_future',207),('secondary_new_group_relative_to_checked_history',206)]:
  row=r['cohorts'][cohort]
  for arm in ('worker100M','metadata'):
   x=row[arm];v=x['metrics'];prefix=cohort+'/'+arm+'/'
   check(prefix+'counts',x['status']=='scored' and x['rows']==n and x['request_groups']==n and x['qualified_nonzero_exits']==14)
   check(prefix+'metric_set',set(v)==set(metrics));check(prefix+'finite_nonnegative',all(type(t) in (int,float) and math.isfinite(t) and t>=0 for t in v.values()))
   check(prefix+'brier_range',v['Brier']<=1 and v['request_group_mean_Brier']<=1)
   check(prefix+'mae_squared_at_most_mse',v['log_MAE']**2<=v['log_MSE']+1e-12)
   for a,b in [('request_group_mean_log_MSE','log_MSE'),('request_group_mean_Brier','Brier')]:
    group_error=max(group_error,abs(v[a]-v[b]));check(prefix+a+'_singleton_identity',math.isclose(v[a],v[b],rel_tol=1e-12,abs_tol=1e-15))
  for metric in metrics:
   expected=row['worker100M']['metrics'][metric]-row['metadata']['metrics'][metric];actual=row['worker_minus_metadata'][metric];delta_error=max(delta_error,abs(expected-actual));check(cohort+'/delta/'+metric,math.isclose(expected,actual,rel_tol=1e-12,abs_tol=1e-15))
 check('cache_counts_bounded',0<r['unique_worker_forward_inputs']<=72 and 0<r['unique_metadata_readout_inputs']<=72)
 result={'schema':'hepta.worker.prospective.aggregate-only-independent-review.v1','passed':True,'report_sha256':REPORT_SHA,'checks':checks,'max_paired_delta_recomputation_error':delta_error,'max_singleton_group_identity_error':group_error,'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'row_targets_or_predictions_loaded':False,'models_run':0,'old_worker_test_read':False,'performance_metric_values_relayed':False,'scope':['Internal aggregate arithmetic, fixed bindings and profile verified; no raw prediction/label metric recomputation.','Request groups are all singletons: row-mean and group-mean MSE/Brier are the same information.','207 physical rows contain only 72 raw inputs; request uniqueness is not input independence.','Conditional exit and wall elapsed do not establish utility, calibration or full-RSI quality.','Observation replay does not establish online deadline or prelaunch intervention benefit.']}
 target=ROOT/'frozen_model_evaluation_v1/independent_aggregate_review_v1.json'
 with target.open('x') as f:json.dump(result,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 print(json.dumps({'passed':True,'checks':len(checks),'path':str(target),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'performance_values_in_stdout':False}))
if __name__=='__main__':main()
