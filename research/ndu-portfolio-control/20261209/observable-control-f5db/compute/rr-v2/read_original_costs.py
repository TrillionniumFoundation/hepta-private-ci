from pathlib import Path
import hashlib,json,math,time
root=Path('/home/qq/HeptaRuntimeTasks/ndu-rr-constrained-training-b388-ai395-v2')
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
execution=read(root/'EXECUTION.json');analysis=read(root/'analysis/RESULTS.json')
assert execution['complete'] and execution['scientific_complete']
assert sha(root/'analysis/RESULTS.json')==execution['analysis_result_sha256']
assert len(analysis['all101_jobs'])==101
assert set(x['job_id'] for x in analysis['all101_jobs'])==set(execution['jobs'])
groups={};allcounts={};rows=[]
for registered in analysis['all101_jobs']:
 key=registered['job_id'];path=root/'blocks'/key/'RESULTS.json'
 assert sha(path)==registered['result_sha256']
 result=read(path);state=execution['jobs'][key]
 assert state['state']=='complete'
 parts=key.split('/')
 group='/'.join(parts[:2]) if len(parts)>1 else key
 out=groups.setdefault(group,{'jobs':0,'counts':{},'sum_overlapping_job_elapsed_seconds':0.0})
 out['jobs']+=1
 elapsed=state['end_unix']-state['start_unix'];assert math.isfinite(elapsed) and elapsed>=0
 out['sum_overlapping_job_elapsed_seconds']+=elapsed
 for name,value in result['counts'].items():
  assert type(value) is int and value>=0
  out['counts'][name]=out['counts'].get(name,0)+value
  allcounts[name]=allcounts.get(name,0)+value
 rows.append({'job_id':key,'result_sha256':sha(path),'elapsed_seconds':elapsed})
assert allcounts==analysis['actual_population_counts']==execution['actual_population_counts']
report={'schema':'hepta.original-101-study.independent-cost-readback.v1',
 'request_id':execution['request_id'],'source_manifest_sha256':execution['source_manifest_sha256'],
 'analysis_result_sha256':sha(root/'analysis/RESULTS.json'),'execution_sha256':sha(root/'EXECUTION.json'),
 'all_original_job_result_hashes_checked':101,'all_original_jobs_complete':True,
 'failed_jobs_this_registered_run':sum(v['state']!='complete' for v in execution['jobs'].values()),
 'original_failed_predecessor_30_update_replay_preserved':execution['all30_original_failed_updates_exact_replay_verified'],
 'counts':allcounts,'groups':groups,'original_job_rows':rows,
 'original_execution_elapsed_seconds':execution['elapsed_seconds'],
 'elapsed_group_values_overlap_and_are_not_CPU_seconds':True,'money_or_energy_measured':False,
 'new_neural_executions':0,'new_random_samples':0,'new_optimizer_updates':0,
 'observed_unix':time.time()}
print(json.dumps(report,sort_keys=True,allow_nan=False))
