"""Read fixed source and saved JSON/CSV only; no project imports, arrays, or model execution."""
import ast,csv,hashlib,json,math,sys
from pathlib import Path
from collections import defaultdict
r=Path(sys.argv[1]);raw=r/'raw'
def identity(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def inventory():
 return {str(p.relative_to(raw)):identity(p) for p in raw.rglob('*') if p.is_file()}
def read(n):
 return json.loads((raw/n).read_bytes())
def close(a,b):
 assert abs(a-b)<3e-14,(a,b)
before=inventory();tree={x['path']:x for x in read('../TREE.json')['tree'] if x['type']=='blob'}
assert len(before)==50 and set(before)==set(tree)
for n,q in before.items():assert q['bytes']==tree[n]['size'] and q['git_blob']==tree[n]['sha']
asts=[];tests={}
for n in before:
 if n.endswith('.py'):
  t=ast.parse((raw/n).read_text(),filename=n);asts.append(n)
  if n.startswith('test_'):tests[n]=sum(isinstance(x,ast.FunctionDef) and x.name.startswith('test_') for x in ast.walk(t))
assert sum(tests.values())==20
seeds=(4103,5207,6301);byarm=defaultdict(list);rounds={};journals={};bindings=[];external=[]
for label,arms,updates,crit in [('pilot_v2',('affine','entropic','oce'),540,0),('followup_v1',('oracle_oce','calibrated_oce'),360,600),('calibration_v1',('risk_calibrated_oce',),180,600)]:
 d=read('results/'+label+'/RESULT.json');fits=d['fits']
 assert d['completed'] and d['device']=='cpu' and d['training_inputs']==512 and d['torch']=='2.14.0+cpu'
 assert len(fits)==3*len(arms) and {(x['seed'],x['arm']) for x in fits}=={(s,a) for s in seeds for a in arms}
 assert sum(x.get('model_updates',x.get('updates',0)) for x in fits)==updates
 assert sum(x.get('critic_only_updates',0) for x in fits)==crit
 for x in fits:
  assert x.get('model_updates',x.get('updates',0))==60;byarm[x['arm']].append(x)
  if label!='pilot_v2':assert x['all_joint_adam_steps']==60 and x['optimizer_parameter_count']==(18 if x['arm']=='oracle_oce' else 22)
 checks=[('updates.jsonl',{(s,a,i) for s in seeds for a in arms for i in range(1,61)})]
 if crit:checks.append(('critic_updates.jsonl',{(s,'critic_only',i) for s in seeds for i in range(1,201)}))
 for name,expected in checks:
  rows=[json.loads(x) for x in (raw/'results'/label/name).read_text().splitlines()]
  keys=[(x['seed'],x.get('arm','critic_only'),x['step']) for x in rows]
  assert len(keys)==len(set(keys))==len(expected) and set(keys)==expected
  assert all(math.isfinite(v) for row in rows for v in row.values() if isinstance(v,float))
  journals[label+'/'+name]=len(rows)
 q=read('results/'+label+'/QUALIFICATION.json');assert q['successful'] and q['errors']==q['failures']==0
 assert q['tests_run']=={'pilot_v2':3,'followup_v1':4,'calibration_v1':8}[label]
 t=read('results/'+label+'/TERMINAL_PUBLIC.json');assert t['state']=='succeeded' and t['exit_code']==0 and not t['timed_out']
 assert all(t[k] for k in ('output_complete','output_durable','terminal_publication_confirmed'))
 rounds[label]={'fits':len(fits),'model_updates':updates,'critic_only_updates':crit,'public_terminal':t,'qualification_record':q}
 for k in ('input_manifest','parent_manifest','followup_manifest'):
  for n,v in d.get(k,{}).get('files',{}).items():
   item={'round':label,'kind':k,'path':n,**v}
   if n in before:
    assert {z:before[n][z] for z in ('bytes','sha256')}==v;bindings.append(item)
   else:external.append(item)
means={a:{k:None if f[0]['final'][k] is None else math.fsum(x['final'][k] for x in f)/3 for k in f[0]['final']} for a,f in byarm.items()}
s=read('results/TRAINING_SUMMARY.json');assert s['model_updates']==1080 and s['additional_critic_only_updates']==1200
assert s['baseline_fits']+s['followup_fits']+s['calibration_fits']==18
assert s['calibration']==read('results/calibration_v1/RESULT.json')
for row in s['seed_means']:
 for k,v in row['metrics'].items():
  if v is None:assert means[row['arm']][k] is None
  else:close(v,means[row['arm']][k])
failed=read('results/pilot_v1_failed/TERMINAL_PUBLIC.json');assert failed['state']=='failed' and failed['exit_code']==1
reload=read('results/followup_v1/RELOAD_V2.json')
assert reload['passed'] and (reload['fits'],reload['journal_entries'],reload['checkpoint_files'])==(9,540,21)
assert reload['same_evaluation_implementation'] and reload['max_metric_absolute_error']==0 and not reload['optimizer_state_was_retained']
for x in reload['records']:assert x['final_metrics']==next(f['final'] for f in byarm[x['arm']] if f['seed']==x['seed'])
rean=read('results/reanalysis/RESULT.json');assert rean['rows']==120 and rean['input_risk_evaluations']==43080
diff=[{'path':n,'recorded':v,'fixed_commit_value':before[n]['sha256']} for n,v in rean['source_sha256'].items() if before[n]['sha256']!=v]
for n in ('risk.py','generation_graph.py','rescore.py'):assert rean['source_sha256'][n]==before[n]['sha256']
with (raw/'results/reanalysis/policies.csv').open(newline='') as f:policies=list(csv.DictReader(f))
with (raw/'results/reanalysis/paired.csv').open(newline='') as f:pairs=list(csv.DictReader(f))
assert len(policies)==120 and len(pairs)==72
index={(x['seed'],x['policy'],x['mode'],x['gamma']):x for x in policies};assert len(index)==120
pooled=defaultdict(list)
for x in pairs:
 a,b,c,d=(x[k] for k in ('seed','mode','gamma','baseline'))
 l=index[a,'joint',b,c];z=index[a,d,'fixed' if d=='static_T' else b,c]
 close(float(x['mean_delta']),float(l['mean_conditional_ce'])-float(z['mean_conditional_ce']))
 assert sum(int(x[k]) for k in ('improved','worsened','unchanged'))==359
 pooled[b,c,d].append(float(x['mean_delta']))
for x in policies:
 close(float(x['mean_affine_utility']),float(x['mean_quality'])-5e-6*float(x['mean_macs']))
 close(float(x['risk_penalty']),float(x['mean_affine_utility'])-float(x['mean_conditional_ce']))
assert before==inventory()
out={'schema':'hepta.portfolio-risk.fixed-record-review.v1','fixed_commit':'8848167f77e633351d9aaa0ed61a5ebe49e55546','saved_record_checks_passed':True,'source_before_after_equal':True,'files':50,'source_bytes':sum(x['bytes'] for x in before.values()),'ast_files':asts,'test_definitions_not_executed':tests,'rounds':rounds,'journals':journals,'fit_count':18,'model_updates_from_records':1080,'critic_only_updates_from_records':1200,'means_from_saved_summaries':means,'reanalysis_pooled_from_saved_csv':[{'mode':k[0],'gamma':int(k[1]),'baseline':k[2],'mean_delta':math.fsum(v)/3,'per_seed':v} for k,v in sorted(pooled.items())],'embedded_sources_verified':bindings,'external_inputs_not_materialized':external,'historical_source_inventory_differences':diff,'failed_attempt_preserved':failed,'model_executions':0,'training_recomputed':False,'project_tests_executed':0,'array_files_read':0,'per_input_rewards_recomputed':False,'own_h_terminal_query':False,'checkpoint_arrays_reloaded':False,'author_execution_claim':False}
(r/'AUDIT.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
(r/'SOURCE_INVENTORY.json').write_text(json.dumps(before,sort_keys=True,indent=2)+'\n')
print(json.dumps({k:out[k] for k in ('saved_record_checks_passed','files','source_bytes','fit_count','model_updates_from_records','critic_only_updates_from_records','historical_source_inventory_differences')}))
