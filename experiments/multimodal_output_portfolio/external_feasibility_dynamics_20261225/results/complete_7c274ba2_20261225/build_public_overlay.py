"""Metadata-only readback; no model imports, scientific calls, or reselection."""
import csv,hashlib,json,os,shutil,zipfile
from pathlib import Path
R=Path(__file__).resolve().parent;O=R/'full_results_public_overlay'
PIN='3f7b3450a43544e44a2bde86a1a76c3eb901e816'
SHA='7c274ba20cd2455569b4d0bed76605b77d7bc35d9a792555872e27520f90abd6'
def rd(p):return json.loads(p.read_text())
def ident(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(n,x):
 p=O/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+'\n')
def cp(src,n):
 p=O/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,p)
def add(*items):
 out={}
 for item in items:
  for k,vs in item.items():
   row=out.setdefault(k,{})
   for a,v in vs.items():row[a]=row.get(a,0)+v
 return out
def emit(label):
 x=rd(R/f'{label}_attempt1/results/emit3/call_counts.json');return add(*(v['counts'] for v in x.values()))
if O.exists():raise SystemExit('Create-only overlay already exists')
O.mkdir()
labels=['qualification']+[f'segment{i:02d}' for i in range(1,9)]+['assembly','selection','evaluation']
archives=[]
for label in labels:
 d=R/f'{label}_attempt1'
 lp=R/('QUALIFICATION_LIBRARY_RECEIPT.json' if label=='qualification' else f'{label}_LIBRARY_RECEIPT.json')
 pp=R/('QUALIFICATION_PRESERVATION_AND_ADMISSION.json' if label=='qualification' else f'{label}_PRESERVATION.json')
 saved=rd(lp)['structuredContent'];pres=rd(pp);z=d/'external_feasibility.original.zip';zi=ident(z)
 expected=pres['archive'] if label=='qualification' else {'bytes':pres['archive_bytes'],'sha256':pres['archive_sha256']}
 assert zi==expected and saved['file_size_bytes']==zi['bytes'] and saved['status']=='succeeded'
 for a in [*saved['xattrs'],{'name':'user.library-file-id','value':saved['library_file_id']}]:assert os.getxattr(z,a['name'])==a['value'].encode()
 phase=rd(d/'results/PHASE_RECEIPT.json');outer=rd(d/'OUTER_RECEIPT.json');ex=rd(R/f'{label}_executor_attempt1/EXECUTION_RECEIPT.json')
 assert phase['status']=='passed' and outer['exit_code']==ex['exit_code']==0
 fi=ident(d/'results/FILE_MANIFEST.json');assert fi['sha256']==pres['phase_manifest_sha256']
 count=next(pres[k] for k in ['archive_payloads_sha_verified','all_original_payloads_verified','payloads_sha_verified'] if k in pres)
 row={'phase':label,'archive':{'path':str(z),**zi},'library':{'id':saved['library_file_id'],'file_name':saved['file_name'],'version':saved['current_version_number']},'original_payloads_previously_sha_verified':count,'xattrs_reverified':True,'phase_manifest':fi,'phase_seconds':phase['wall_seconds'],'process_group_seconds':ex['process_group_wall_seconds'],'executor_seconds_including_preservation':ex['wall_seconds_including_preservation'],'post_launch_limit_seconds':ex['process_group_limit_seconds'],'exit_code':ex['exit_code'],'timeout':ex['timeout'],'automatic_retries':ex['automatic_retries'],'binding':phase['binding'],'resource_admission':phase.get('resource_admission')}
 if label.startswith('segment'):row['segment_seal']=rd(d/'results/SEGMENT_SEAL.json')
 archives.append(row)
 cp(lp,f'receipts/{label}/LIBRARY_RECEIPT.json');cp(pp,f'receipts/{label}/PRESERVATION.json');cp(d/'results/PHASE_RECEIPT.json',f'receipts/{label}/PHASE_RECEIPT.json')
 for n in ['OUTER_RECEIPT.json','ARCHIVE_RECEIPT.json','PREIMPORT_ADMISSION.json']:cp(d/n,f'receipts/{label}/{n}')
 cp(R/f'{label}_executor_attempt1/EXECUTION_RECEIPT.json',f'receipts/{label}/EXECUTION_RECEIPT.json')
 if label.startswith('segment'):cp(d/'results/SEGMENT_SEAL.json',f'receipts/{label}/SEGMENT_SEAL.json')
t=rd(R/'assembly_attempt1/results/TRAINING_SEAL.json');s=rd(R/'selection_attempt1/results/SELECTION_SEAL.json');e=rd(R/'evaluation_attempt1/results/EVALUATION.json');q=rd(R/'qualification_attempt1/results/QUALIFICATION.json');nw=rd(R/'qualification_attempt1/results/NEW_QUALIFICATION_WORK.json')
to=rd(R/'assembly_attempt1/results/OPERATION_RECORDS.json');so=rd(R/'selection_attempt1/results/OPERATION_RECORDS.json');eo=rd(R/'evaluation_attempt1/results/OPERATION_RECORDS.json')
assert [x['assessment_id'] for x in to]==list(range(65))
assert t['accepted_updates']==32 and t['ndu_iterations']==0 and t['feasibility_entry'] is None
assert s['selected_candidate_id']==e['selected_candidate_id']==0 and not e['reselection_performed']
segs=[x for x in archives if x['phase'].startswith('segment')]
for i,x in enumerate(segs):
 a=x['segment_seal'];assert a['segment_index']==i+1 and a['completed_iterations']==4*(i+1)
 assert a['previous_phase_manifest_sha256']==(None if i==0 else segs[i-1]['phase_manifest']['sha256'])
 assert a['binding']==segs[0]['segment_seal']['binding']
pipeline=rd(R/'SEGMENT_PIPELINE_RESULT.json');assert [x['segment'] for x in pipeline['completed']]==list(range(2,9))
index={'schema':'hepta.external-feasibility.complete-original-index.v1','source_commit':PIN,'source_manifest_sha256':SHA,'execution_profile':'independent local CPU; not Colab or Kaggle','all_12_phases':archives,'all_archive_bytes':sum(x['archive']['bytes'] for x in archives),'segment_pipeline_scope':{'original_file':ident(R/'SEGMENT_PIPELINE_RESULT.json'),'original_unmodified':True,'contains_segments':list(range(2,9)),'complete_index_segments':list(range(1,9)),'reason':'segment01 was separately executed and Library-preserved before the metadata-only remaining-segment loop, whose entry explicitly admits indices2..16. It stopped at the original terminal in segment08.'},'readback_only':True}
put('COMPLETE_ORIGINAL_ARCHIVE_INDEX.json',index);cp(R/'SEGMENT_PIPELINE_RESULT.json','original_metadata/SEGMENT_PIPELINE_RESULT.json');cp(R/'preserve_segment_metadata.py','original_metadata/preserve_segment_metadata.py')
for label,n in [('assembly','TRAINING_SEAL.json'),('selection','SELECTION_SEAL.json'),('evaluation','EVALUATION.json'),('qualification','QUALIFICATION.json'),('qualification','NEW_QUALIFICATION_WORK.json'),('qualification','REUSED_FIRST_ATTEMPT.json'),('qualification','NEW_METHOD_RESUME_PARITY.json'),('qualification','NEW_METHOD_STOPPING.json'),('qualification','NEW_REAL_CACHE_PARITY.json')]:cp(R/f'{label}_attempt1/results/{n}',f'original_results/{n}')
for label in ['assembly','selection','evaluation']:cp(R/f'{label}_attempt1/results/OPERATION_RECORDS.json',f'original_results/{label}_OPERATION_RECORDS.json')
for c in t['candidates']:
 if 'checkpoint' in c:
  folder=c['checkpoint']['directory']
  for p in sorted((R/'assembly_attempt1/results'/folder).iterdir()):
   if p.is_file():cp(p,f'original_results/{folder}/{p.name}')
rows=[]
for split,obj in [('selection32',s),('evaluation64',e)]:
 baseline=obj['candidates'][0]['metrics']['external_root_ce']
 for c in obj['candidates']:
  m=c['metrics'];rows.append({'split':split,'candidate_id':c['candidate_id'],'name':c['name'],'kind':c['kind'],'selected':c['candidate_id']==s['selected_candidate_id'],'selection_eligible':next(z['eligible'] for z in s['candidates'] if z['candidate_id']==c['candidate_id']),**{k:m[k] for k in ['external_root_ce','root_recursive_utility','mean_physical_work','maximum_path_work','mean_token_accuracy','mean_image_quality','mean_gross_reward','mean_net_reward']},'external_ce_gap_vs_same_split_emit3':m['external_root_ce']-baseline})
put('ALL_CANDIDATE_METRICS.json',rows)
with (O/'ALL_CANDIDATE_METRICS.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
by={'qualification_continuation':nw['actual_calls']['counts'],'training_all_8_segments_once':add(*(x['counts'] for x in to),emit('segment01')),'selection':add(*(x['counts'] for x in so),emit('selection')),'evaluation':add(*(x['counts'] for x in eo),emit('evaluation'))}
counts=add(*by.values())
cost={'scope':'Observed exposed Python call boundaries and phase times, not FLOPs or hardware latency certificates.','new_counts_by_stage':by,'new_total_counts':counts,'complete_tree_assessments':{'qualification':4,'training':65,'selection':5,'evaluation':5,'total':79},'emit3_constructors':5,'external_reverse_sweeps':32,'ndu_reverse_sweeps':0,'accepted_updates':32,'trial_evaluations':sum(x['trial_count'] for x in t['history']),'rejected_trials':sum(x['trial_count'] for x in t['history'])-32,'training_phase_seconds':t['sum_segment_phase_wall_seconds'],'all_12_phase_seconds':sum(x['phase_seconds'] for x in archives),'all_12_process_group_seconds':sum(x['process_group_seconds'] for x in archives),'all_12_executor_seconds_including_preservation':sum(x['executor_seconds_including_preservation'] for x in archives),'post_launch_limit_scope':'120/600 seconds after launch, not executor-entry total wall.','archive_limit_bytes':128*1024*1024,'archive_limit_checked_after_creation':True,'public_colab_32MiB_admission_claimed':False,'deduplication':'Cumulative65 training OPERATION_RECORDS from final assembly used exactly once; earlier cumulative copies not added. New qualification includes deliberately failed reverse prefix forward work.','old_91cac_first_failure_separate':{'status':'failed_preserved','math_fd_repeated':0,'real_fd_forwards':84,'complete_tree_forwards':85,'full_reverse_sweeps':8,'baseline_input_reverse_sweeps':1,'qvi_step_calls':27200,'qvi_row_ticks':54400,'original_pure_fixture_assessments':3,'new_pure_fixture_assessments':q['pure_fixture_assessments_new']}}
put('OBSERVED_COST_AND_FAILURES.json',cost)
summary={'source_commit':PIN,'source_manifest_sha256':SHA,'qualification_status':'controlled_continuation_passed','original_first_qualification_status':'failed_and_preserved','training_status':t['termination_reason'],'restoration_updates':32,'ndu_updates':0,'fit_anchor_ce':t['fit_anchor']['external_root_ce'],'fit_final_ce':t['fit_final']['external_root_ce'],'fit_emit3_ce':t['fit_emit3']['external_root_ce'],'fit_absolute_threshold':t['fit_absolute_threshold'],'selected_candidate_id':s['selected_candidate_id'],'evaluation_selected_candidate_id':e['selected_candidate_id'],'evaluation_reselection':False,'evaluation_emit3_ce':e['candidates'][0]['metrics']['external_root_ce'],'evaluation_final_ce':e['candidates'][-1]['metrics']['external_root_ce'],'new_counts':counts,'archive_count':12,'all_originals_library_preserved':True,'scope':'Fixed synthetic conditional-law finite78-coordinate training; no natural media, no learned posterior, no certified global infeasibility.'}
put('SUMMARY.json',summary)
put('PROVENANCE.json',{'source_commit':PIN,'source_manifest_sha256':SHA,'builder':ident(Path(__file__)),'original_results_root':str(R),'no_scientific_imports_or_calls':True,'missing_candidates':t['missing_candidates'],'old_failure_archive':{'sha256':'f1a09233e546be3382398e4293d81f096671ff61bbaa1bd935c609d364c3f175','library_file_id':'libfile_fde3_f-0a6f2febe8088191a0c11614296b76b4_8da960a3c0b48191a74898256d846263'},'old_failure_prefix':{'sha256':'342ca8cf6d78e33db13b3ea997a012ee44686486db75b79a4f10072ef2c119e2','library_file_id':'libfile_fde3_f-461ae2457d348191a2381dda185e8b0e_8da960a3c0b48191a74898256d846263'}})
cp(Path(__file__),'build_public_overlay.py')
print(json.dumps({'output':str(O),'summary':summary,'cost':cost,'archive_bytes':index['all_archive_bytes']},ensure_ascii=False))
