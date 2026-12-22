import pathlib,json,hashlib,csv,io,statistics
root=pathlib.Path('/private/tmp/hepta-online-schur-qualification-results-d01ae8c518bc-v1/online-schur-qualification-v1')
out=pathlib.Path('/private/tmp/hepta-online-schur-stage-cost-analysis-d01ae8c518bc-v1')
out.mkdir(exist_ok=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
stage_path=root/'execution-bundle-v1/execution-v1/STAGES.json'
if sha(stage_path)!='f7c3ca2858d1fa6c0172eef8b9aaf7bf617ece2d77929310fefd7d48d65996bd':raise ValueError('stages')
stages=json.loads(stage_path.read_bytes());index={s['label']:s for s in stages}
if len(stages)!=171 or len(index)!=171:raise ValueError('stage count')
pm=root/'PACKAGE_MANIFEST.json'
if sha(pm)!='d970a2a162d86164c659f0671a55deca2ad499e03dcb11c8662d63d9b04d0c19':raise ValueError('manifest')
manifest=json.loads(pm.read_bytes())
def save(name,obj):
 raw=(json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()
 (out/name).open('xb').write(raw)
def compact(s):
 return {'label':s['label'],'status':s['status'],'arithmetic_attempts':s['arithmetic_attempts'],'cpu_seconds':s['cpu_seconds'],'wall_seconds':s['wall_seconds'],'counts':s['counts'],'max_numerator_bits':s['max_numerator_bits'],'max_denominator_bits':s['max_denominator_bits']}
def aggregate(items):
 if not items or any(s['status']!='ok' for s in items):raise ValueError('comparison needs successful actual stages')
 return {'stages':len(items),'arithmetic_attempts':sum(s['arithmetic_attempts'] for s in items),'cpu_seconds':sum(s['cpu_seconds'] for s in items),'wall_seconds':sum(s['wall_seconds'] for s in items),'cpu_min':min(s['cpu_seconds'] for s in items),'cpu_median':statistics.median(s['cpu_seconds'] for s in items),'cpu_max':max(s['cpu_seconds'] for s in items),'labels':[s['label'] for s in items]}
cells=[]
for c in (4,5,6,7):
 p='cell%d.'%c
 app=[index[p+'append%d'%i] for i in range(8)]
 rem=[index[p+'remove%d'%i] for i in range(8)]
 full=index[p+'full_factor'];base=index[p+'base_factor'];batch=index[p+'batch'];merge=index[p+'merge']
 items={'cell':c,'full_factor':compact(full),'base_factor':compact(base),
 'single_append_8_stages':aggregate(app),'last_append_same_endpoint':compact(app[-1]),
 'single_remove_8_stages':aggregate(rem),'last_remove_same_endpoint':compact(rem[-1]),
 'woodbury_8_rows':compact(batch),'raw_moment_merge':compact(merge),
 'held_8_rows_moments':compact(index[p+'held_shard']),
 'held_moments_plus_merge':aggregate([index[p+'held_shard'],merge]),
 'initial_all_moments_plus_full_factor':aggregate([index[p+'keep_shard'],index[p+'held_shard'],full]),
 'four_faces_separate':compact(index[p+'full.faces'])}
 items['ratios']={
  'last_append_to_full_cpu':app[-1]['cpu_seconds']/full['cpu_seconds'],
  'last_append_to_full_arithmetic':app[-1]['arithmetic_attempts']/full['arithmetic_attempts'],
  'last_remove_to_base_cpu':rem[-1]['cpu_seconds']/base['cpu_seconds'],
  'last_remove_to_base_arithmetic':rem[-1]['arithmetic_attempts']/base['arithmetic_attempts'],
  'batch_to_full_cpu':batch['cpu_seconds']/full['cpu_seconds'],
  'batch_to_full_arithmetic':batch['arithmetic_attempts']/full['arithmetic_attempts'],
  'batch_to_8_singles_cpu':batch['cpu_seconds']/sum(s['cpu_seconds'] for s in app),
  'batch_to_8_singles_arithmetic':batch['arithmetic_attempts']/sum(s['arithmetic_attempts'] for s in app),
  'merge_to_full_cpu':merge['cpu_seconds']/full['cpu_seconds'],
  'merge_to_full_arithmetic':merge['arithmetic_attempts']/full['arithmetic_attempts']}
 cells.append(items)


cohorts={}
for label,suffix,n in [('full_factor','full_factor',1),('base_factor','base_factor',1),('append_single','append',8),('remove_single','remove',8),('woodbury_8','batch',1),('raw_merge','merge',1),('faces_four','full.faces',1)]:
 selected=[index['cell%d.%s%s'%(c,suffix,str(i) if n>1 else '')] for c in (4,5,6,7) for i in range(n)]
 cohorts[label]=aggregate(selected)
controls={}
for typ in ('weighted','prior'):
 p='cell4.'+typ+'_'
 controls[typ]={'factor':compact(index[p+('factor' if typ=='weighted' else 'full_factor')]),
 'append_8':aggregate([index[p+'append%d'%i] for i in range(8)]),
 'batch':compact(index[p+'batch'])}
 if typ=='weighted':controls[typ]['remove_8']=aggregate([index[p+'remove%d'%i] for i in range(8)])
 else:controls[typ]['merge']=compact(index[p+'merge'])
save('STAGE_COST_COMPARISONS.json',{'source_stage_sha256':sha(stage_path),'source_package_manifest_sha256':sha(pm),'all_stages_count':len(stages),'source_only_saved_records':True,'solver_calls':0,'model_calls':0,'cells':cells,'cohorts':cohorts,'additional_controls':controls,'interpretation':'one frozen run, four distinct Cells; timings are not exclusive-CPU or independent repeated benchmarks; cached-moment full factor excludes row construction'})
csv_buffer=io.StringIO(newline='')
writer=csv.DictWriter(csv_buffer,fieldnames=['label','status','arithmetic_attempts','cpu_seconds','wall_seconds','add','subtract','multiply','divide','ldl_factorizations','linear_rhs','data_row_moments','positive_rank_updates','rank_downdates','max_numerator_bits','max_denominator_bits'])
writer.writeheader()
for s in stages:
 row={k:s[k] for k in ('label','status','arithmetic_attempts','cpu_seconds','wall_seconds','max_numerator_bits','max_denominator_bits')}
 for key in writer.fieldnames:
  if key not in row:row[key]=s['counts'].get(key,0)
 writer.writerow(row)
(out/'ALL_171_ORIGINAL_STAGE_FIELDS.csv').open('x',newline='').write(csv_buffer.getvalue())


prior_path=pathlib.Path('/private/tmp/hepta-science-late-packages-inventory-d01ae8c518bc-v1/SEVEN_PACKAGE_OBJECT_GROUPS_V1.json')
if sha(prior_path)!='921f0490ab73295487d0acfb11115229d04c5e08f450f62da27db50a39320f59':raise ValueError('prior object inventory')
prior={x['git_blob']:x for x in json.loads(prior_path.read_bytes())['objects']}
raw=pm.read_bytes()
self_entry={'path':'PACKAGE_MANIFEST.json','bytes':len(raw),'sha256':sha(pm),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'git_mode':'100644'}
rows=manifest['files']+[self_entry]
if len(rows)!=223:raise ValueError('complete manifest count')
def category(path):
 if path.startswith('execution-bundle-v1/execution-v1/'):return 'new_scientific_output'
 if path.startswith('readback/'):return 'new_readback_source' if path.endswith('.py') else 'new_readback_evidence'
 if path.startswith(('execution-bundle-v1/inputs/','execution-bundle-v1/reference/')):return 'historical_research_inputs_and_oracles'
 if path.startswith('execution-bundle-v1/provenance/'):return 'historical_parent_manifests'
 if path.startswith('execution-bundle-v1/kernel-candidate/references/'):return 'historical_theory_references'
 if path.startswith('execution-bundle-v1/kernel-candidate/source/'):return 'new_online_kernel_source'
 if path.startswith('execution-bundle-v1/source-v1/'):return 'new_qualification_driver_launcher_probe'
 if path.startswith('execution-bundle-v1/runtime/'):return 'new_runtime_observation'
 if path.startswith('execution-bundle-v1/discovery/'):return 'new_resource_discovery_evidence'
 if path.startswith('execution-bundle-v1/kernel-candidate/'):return 'new_kernel_candidate_documentation'
 if path.startswith('execution-bundle-v1/'):return 'new_execution_documentation_and_manifests'
 if path.startswith('preparation-evidence/'):return 'preserved_preparation_evidence'
 if path.startswith('authority/'):return 'new_run_authority'
 if path=='PACKAGE_MANIFEST.json':return 'new_package_manifest'
 if path in ('README.md','RESULTS_20261221_ZH.md'):return 'new_result_documentation'
 raise ValueError('unclassified '+path)
summary={};reuse=set();unique={}
for r in rows:
 cat=category(r['path']);g=summary.setdefault(cat,{'paths':0,'bytes':0,'matching_prior_paths':0,'matching_prior_bytes':0})
 g['paths']+=1;g['bytes']+=r['bytes'];unique[r['git_blob']]=r
 if r['git_blob'] in prior:
  old=prior[r['git_blob']]
  if old['sha256']!=r['sha256'] or old['bytes']!=r['bytes']:raise ValueError('matched OID inconsistent')
  reuse.add(r['git_blob']);g['matching_prior_paths']+=1;g['matching_prior_bytes']+=r['bytes']
save('PUBLICATION_REUSE_SUMMARY.json',{'existing_full_manifest':str(pm),'manifest_self_identity':self_entry,'complete_paths_including_manifest':len(rows),'unique_blobs_including_manifest':len(unique),'saved_prior_inventory':str(prior_path),'saved_prior_inventory_sha256':sha(prior_path),'prior_is_saved_expected_inventory_not_claim_of_all_published':True,'matching_prior_unique_blobs':len(reuse),'matching_prior_unique_bytes':sum(unique[k]['bytes'] for k in reuse),'unique_bytes':sum(r['bytes'] for r in unique.values()),'categories':summary,'reused_blob_ids':sorted(reuse),'all_output_paths_retained_even_if_content_reused':True,'no_duplicate_full_path_inventory_created':True})


script=__import__('sys').stdin.read()
(out/'ANALYZE_SAVED_FIELDS_V1.py').open('x').write(script)
cohort_rows=[{'name':k,'calls':v['stages'],'attempts_per_call':v['arithmetic_attempts']/v['stages'],'cpu_mean':v['cpu_seconds']/v['stages'],'cpu_min':v['cpu_min'],'cpu_median':v['cpu_median'],'cpu_max':v['cpu_max']} for k,v in cohorts.items()]
cell_rows=[{'cell':c['cell'],'full_cpu':c['full_factor']['cpu_seconds'],'base_cpu':c['base_factor']['cpu_seconds'],'append_last_cpu':c['last_append_same_endpoint']['cpu_seconds'],'remove_last_cpu':c['last_remove_same_endpoint']['cpu_seconds'],'batch8_cpu':c['woodbury_8_rows']['cpu_seconds'],'eight_single_cpu':c['single_append_8_stages']['cpu_seconds'],'merge_cpu':c['raw_moment_merge']['cpu_seconds'],'held_moments_plus_merge_cpu':c['held_moments_plus_merge']['cpu_seconds'],'ratios':c['ratios']} for c in cells]
files=[]
for p in sorted(out.iterdir()):
 if p.is_file():files.append({'path':p.name,'bytes':p.stat().st_size,'sha256':sha(p)})
print(json.dumps({'root':str(out),'files':files,'cohorts':cohort_rows,'per_cell':cell_rows,'manifest_self':self_entry,'categories':summary,'reuse_unique_blobs':len(reuse),'unique_blobs':len(unique),'solver_calls':0,'model_calls':0}))
