"""Independent saved ABC result audit; never imports/runs ABC or recomputes PCM SSE."""
import json,hashlib,resource,signal,time
from pathlib import Path
from fractions import Fraction as F
ROOT=Path('/workspace/scratch/722d298732ac/.audit_tmp')
IN=ROOT/'fixed55_abc_saved_data_v1/output_01'
OUT=ROOT/'fixed55_abc_runtime_actual_peer_v1'
rows=[]
def ck(v,s,detail=None):
 rows.append({'label':s,'passed':bool(v),'detail':detail})
 if not v:raise AssertionError(s)
def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def f(x):
 assert isinstance(x,list) and len(x)==2
 return F(int(x[0]),int(x[1]))
def rat(v):return [str(v.numerator),str(v.denominator)]
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));resource.setrlimit(resource.RLIMIT_CPU,(25,26));signal.alarm(30)
start=time.monotonic();K=16000*65535**2
raw={p.relative_to(IN).as_posix():p.read_bytes() for p in IN.rglob('*') if p.is_file()}
man=json.loads(raw['ARTIFACT_MANIFEST.json'])
expected={r['name'] for r in man['files']}|{'ARTIFACT_MANIFEST.json'}
ck(set(raw)==expected==set(man['output_caps']) and len(raw)==22,'exact22namespace')
ck(man['complete'] and man['manifest_excludes_itself'] and not man['invalid_json_prefix_files'] and man['expected_success_file_count']==22,'complete_manifest_scope')
for p in man['files']:
 ck(len(raw[p['name']])==p['bytes'] and sha(raw[p['name']])==p['sha256'],'manifest_whole_bytes:'+p['name'])
ck(sum(len(b) for n,b in raw.items() if n!='ARTIFACT_MANIFEST.json')==man['actual_bytes_before_manifest']==386753,'21_member_byte_total')
ck(sum(map(len,raw.values()))==390194,'all22byte_total')
for n,b in raw.items():ck(len(b)<=man['output_caps'][n],'per_file_cap:'+n)
ck(sum(man['output_caps'].values())==5177344,'aggregate_cap')
ck(git(raw['SOURCE.original.py'])=='bb4007a84f63693938292bf6b09ee2ef1ff8adec','actual_source_is_frozen_source')
ck(git(raw['INPUT.original.json'])=='e011688dfc069a693b13739747c434775ceeb096','actual_INPUT_is_frozen_INPUT')
cfg=json.loads(raw['INPUT.original.json']);result=json.loads(raw['RESULT.json']);receipt=json.loads(raw['RECEIPT.json']);admission=json.loads(raw['INPUT_ADMISSION.json'])
ck(result['complete'] and result['status']=='COMPLETE_SAVED_DATA_DECOMPOSITION' and result['error'] is None and result['contexts_completed']==16 and result['audio_occurrences_completed']==304 and result['PCM_comparisons_completed']==4864000,'result_complete16_304')
ck(receipt['complete'] and receipt['program_exit_code']==0 and receipt['input_whole_after_verified'] and result['input_roles_whole_after_verified'],'saved_receipt_exit_and_after_identity')
ck(not result['B_is_generated'] and not result['new_selection_or_acceptance'] and result['CE_is_saved_evidence_only'],'result_inference_boundaries')
ck(result['new_model_calls']==result['new_exp_log_solver_calls']==result['new_codec_imports_or_calls']==0 and receipt['runtime']['processes_created']==0,'zero_new_model_scientific_calls')
ck(receipt['cpu_seconds']<100 and receipt['wall_seconds']<100 and receipt['runtime']['AS']==[268435456]*2 and receipt['runtime']['CPU']==[100,101] and len(receipt['runtime']['affinity'])==1 and receipt['runtime']['nice']>=15 and not receipt['runtime']['cgroup_limit_claimed'],'actual_process_resource_scope')
ck(admission['input_total_bytes']==cfg['input_total_bytes']==39907284 and len(admission['files'])==95,'saved_admission95')
for x in admission['files']:
 p=cfg['files'][x['role']]
 ck((x['bytes'],x['sha256'])==(p['bytes'],p['sha256']) and len(x['observed_stat'])==5,'admission_role:'+x['role'])
saved={}
def get(role):
 if role not in saved:
  p=cfg['files'][role];b=Path(p['path']).read_bytes()
  ck(len(b)==p['bytes'] and sha(b)==p['sha256'],'original_JSON_binding:'+role)
  saved[role]=json.loads(b)
 return saved[role]
quality=get('quality_C');dev=get('dev_C');method=get('method_C');decision=get('decision_C');oldq=get('quality_A_recovery')
ck(quality['fixed_floors']==oldq['fixed_floors'],'same_original32floors')
summary=[];contexts=[]
empty_keys=['policy_node_state_differences','policy_probability_differences','policy_count_differences','policy_other_field_differences','non_audio_payload_differences','payload_head_input_differences']
for conf in cfg['contexts']:
 split,i=conf['split'],conf['index'];n=f'contexts/{split}_{i:02d}.json';v=json.loads(raw[n]);contexts.append(v)
 a,c=get(conf['A_tree']),get(conf['C_tree'])
 ck(v['split']==split and v['context_index']==i and v['video_id']==conf['video_id']==a['video_id']==c['video_id'],'context_identity:'+n)
 ck(len(v['occurrences'])==19 and not v['B_domain_violations'] and all(o['B_domain_valid'] and o['B_is_counterfactual_not_generated'] for o in v['occurrences']),'recorded_domain_and19:'+n)
 weights={}
 for tag,t in [('A',a),('C',c)]:
  mass=[F(0) for _ in range(76)];mu=[F(0) for _ in range(76)]
  qq=[F(0) for _ in range(4)];um=[F(0) for _ in range(4)]
  for leaf in t['leaves']:
   for m,j in enumerate(leaf['payload_ids']):
    mass[j]+=F(leaf['count'],1024);mu[j]+=F(1,73)
    qq[m]+=F(leaf['count'],1024)*f(t['payloads'][j]['quality']);um[m]+=f(t['payloads'][j]['quality'])/73
  weights[tag]=(mass,mu)
  ck([rat(q) for q in qq]==v[tag+'_own_quality'] and [rat(q) for q in um]==v[tag+'_canonical_mu_quality'],'saved_quality_aggregation:'+n+tag)
 ids=[j for j,p in enumerate(a['payloads']) if p['mode']=='audio']
 ck([o['payload_id'] for o in v['occurrences']]==ids,'saved_occurrence_order:'+n)
 sums={k:F(0) for k in v['weighted_SSE_decomposition']}
 negative=[];nonzero=[]
 for o in v['occurrences']:
  j=o['payload_id'];wa,wc=f(o['A_law_weight']),f(o['C_law_weight']);mu=f(o['canonical_leaf_mu_weight'])
  ck(wa==weights['A'][0][j] and wc==weights['C'][0][j] and mu==weights['A'][1][j]==weights['C'][1][j],'leaf_induced_weights:'+n+':'+str(j))
  sa,sb,sc=o['SSE_A'],o['SSE_B_formal_integer'],o['SSE_C']
  ck(all(type(z) is int and z>=0 for z in (sa,sb,sc)) and sa-sb==o['D_ideal'] and sa-sc==o['D_actual'] and sb-sc==o['D_actual_minus_ideal'],'saved_integer_SSE_difference:'+n+':'+str(j))
  ck(1-F(sa,K)==f(a['payloads'][j]['quality']) and 1-F(sc,K)==f(c['payloads'][j]['quality']),'saved_SSE_to_saved_quality:'+n+':'+str(j))
  ck(o['A_sha256']==a['payloads'][j]['sha256'] and o['C_sha256']==c['payloads'][j]['sha256'] and o['all_PCM_words_checked']==16000,'saved_occurrence_identity_scope:'+n+':'+str(j))
  nz=o['epsilon_nonzero_count'];first=o['epsilon_first32'];l2=o['epsilon_l2_squared'];ma=o['epsilon_max_abs']
  ck(0<=nz<=16000 and len(first)==min(nz,32) and len({x[0] for x in first})==len(first) and all(0<=x[0]<16000 and x[1]!=0 for x in first),'saved_epsilon_prefix_shape:'+n+':'+str(j))
  ck(nz<=l2<=nz*ma*ma if nz else l2==ma==0 and not first,'saved_epsilon_summary_bounds:'+n+':'+str(j))
  if nz<=32:ck(sum(x[1]**2 for x in first)==l2 and max([abs(x[1]) for x in first]+[0])==ma,'complete_small_saved_epsilon_summary:'+n+':'+str(j))
  if nz:nonzero.append(j)
  if o['D_actual']<0:negative.append(j)
  for key,d in [('ideal',o['D_ideal']),('actual',o['D_actual']),('correction',o['D_actual_minus_ideal'])]:
   sums[key+'_A_law']+=wa*d;sums[key+'_canonical_mu']+=mu*d
  sums['law_shift_quality']+=(wc-wa)*(1-F(sc,K));sums['formal_B_quality_A_law']+=wa*(1-F(sb,K))
  if split=='train':
   old=method['SSE_rows'][19*i+ids.index(j)]
   ck((old['payload_index'],old['old_sse'],old['new_sse'],old['old_minus_new_sse'])==(j,sa,sc,o['D_actual']),'original_train_method_record:'+n+':'+str(j))
 ck(all(sums[k]==f(z) for k,z in v['weighted_SSE_decomposition'].items()),'all_context_weighted_sums:'+n)
 ck(f(v['C_own_quality'][2])-f(v['A_own_quality'][2])==sums['actual_A_law']/K+sums['law_shift_quality'],'own_law_identity:'+n)
 ck(f(v['C_canonical_mu_quality'][2])-f(v['A_canonical_mu_quality'][2])==sums['actual_canonical_mu']/K,'canonical_mu_identity:'+n)
 ck(f(v['B_audio_quality_A_law_if_domain_valid'])==sums['formal_B_quality_A_law'],'formal_B_mean:'+n)
 inv=v['invariants']
 expected={
 'policy_node_state_differences':[j for j,(x,y) in enumerate(zip(a['policy_nodes'],c['policy_nodes'])) if x['state_f32_hex']!=y['state_f32_hex']],
 'policy_probability_differences':[j for j,(x,y) in enumerate(zip(a['policy_nodes'],c['policy_nodes'])) if x['policy_f32_hex']!=y['policy_f32_hex']],
 'policy_count_differences':[j for j,(x,y) in enumerate(zip(a['policy_nodes'],c['policy_nodes'])) if x['integer_counts']!=y['integer_counts']],
 'raw_history_hash_differences':[j for j,(x,y) in enumerate(zip(a['policy_nodes'],c['policy_nodes'])) if x['public_history_sha256']!=y['public_history_sha256']],
 'payload_head_input_differences':[j for j,(x,y) in enumerate(zip(a['payloads'],c['payloads'])) if any(x[k]!=y[k] for k in ('emission_public_state_f32_hex','model_head_argument_state_f32_hex'))],
 'payload_feedback_differences':[j for j,(x,y) in enumerate(zip(a['payloads'],c['payloads'])) if x['feedback_f64_hex']!=y['feedback_f64_hex']],
 'non_audio_payload_differences':[j for j,(x,y) in enumerate(zip(a['payloads'],c['payloads'])) if x['mode']!='audio' and x!=y]
 }
 ck(all(inv[k]==x for k,x in expected.items()),'saved_metadata_invariance_crosscheck:'+n)
 fields=('path','depth','count','payload_ids','fee','structural_complete','terminal_status')
 same=all(all(x[k]==y[k] for k in fields) for x,y in zip(a['leaves'],c['leaves']))
 ck(same==inv['same_complete_path_counts_and_fees'] and a['encoder_memory']==c['encoder_memory'],'same_saved_path_law_and_memory:'+n)
 direct=inv['same_saved_route_metadata'] and inv['initial_encoder_memory_equal'] and same and all(not inv[k] for k in empty_keys+['payload_feedback_differences'])
 ck(v['direct_coordinate_realization_attribution_supported']==direct,'conservative_direct_flag:'+n)
 if split=='train':
  for m in range(4):
   r=decision['conditional32_floor']['rows'][4*i+m];q=f(v['C_own_quality'][m]);kap=f(quality['fixed_floors']['rows'][i]['policy_law_quality_floor'][m])
   ck(f(r['candidate'])==q and f(r['floor'])==kap and f(r['difference'])==q-kap and r['passed']==(q>=kap),'original_floor_actual_fields:'+n+':'+str(m))
 summary.append({'split':split,'index':i,'video_id':v['video_id'],'ideal_A_law':rat(sums['ideal_A_law']),'actual_A_law':rat(sums['actual_A_law']),'correction_A_law':rat(sums['correction_A_law']),'ideal_mu':rat(sums['ideal_canonical_mu']),'actual_mu':rat(sums['actual_canonical_mu']),'correction_mu':rat(sums['correction_canonical_mu']),'law_shift':rat(sums['law_shift_quality']),'negative_occurrences':len(negative),'epsilon_nonzero_occurrences':len(nonzero),'epsilon_nonzero_words':sum(o['epsilon_nonzero_count'] for o in v['occurrences']),'head_input_differences':inv['payload_head_input_differences'],'h_differences':inv['policy_node_state_differences'],'feedback_differences':inv['payload_feedback_differences'],'counts_differences':inv['policy_count_differences'],'direct_flag':direct})
cohort={}
for split in ('train','dev'):
 selected=[v for v in contexts if v['split']==split];saved_result=result['aggregate'][split]
 sums={k:sum(f(v['weighted_SSE_decomposition'][k]) for v in selected)/8 for k in selected[0]['weighted_SSE_decomposition']}
 ck(len(selected)==8 and {k:rat(v) for k,v in sums.items()}==saved_result['weighted_SSE_decomposition_prior1_over8'],'all8_cohort_sums:'+split)
 ck(sum(o['epsilon_nonzero_count']>0 for v in selected for o in v['occurrences'])==saved_result['epsilon_nonzero_occurrences'] and sum(o['D_actual']<0 for v in selected for o in v['occurrences'])==saved_result['negative_actual_occurrences'],'cohort_occurrence_counts:'+split)
 cohort[split]={k:rat(v) for k,v in sums.items()}
 cohort[split]['ideal_audio_quality_change_A_law']=rat(sums['ideal_A_law']/K)
 cohort[split]['actual_audio_quality_change_own_law']=rat(sums['actual_A_law']/K+sums['law_shift_quality'])
 cohort[split]['correction_audio_quality_A_law']=rat(sums['correction_A_law']/K)
 cohort[split]['actual_audio_quality_change_mu']=rat(sums['actual_canonical_mu']/K)
 if sums['ideal_A_law']:
  cohort[split]['absolute_net_correction_over_absolute_ideal']=rat(abs(sums['correction_A_law']/sums['ideal_A_law']))
files=[{'name':n,'bytes':len(b),'sha256':sha(b),'computed_git_blob':git(b)} for n,b in sorted(raw.items())]
report={'schema':'hepta.fixed55.abc.actual-independent-saved-review.v1','passed':all(r['passed'] for r in rows),'checks_count':len(rows),'checks':rows,'actual_files':files,'actual_file_count':22,'actual_total_bytes':390194,'context_summary':summary,'cohort_summary':cohort,'producer_pre_RESULT_checks':result['checks'],'producer_stdout_final_checks_reported_by_ROOT':91361,'external_terminal':'ROOT normal session24025/chunk981f38 exit0; raw tool terminal not reread by this peer','saved_receipt':receipt,'new_PCM_SSE_feedback_Hamilton_or_forward_computations':0,'prepared_source_import_AST_execution':0,'new_exp_log_sampling_optimizer_or_candidate':False,'domain_claim_scope':'All stored domain flags and complete source/manifest agree; no fresh PCM range recomputation in this peer.','invariance_claim_scope':'Compared saved word/metadata/hash fields only; no model replay.','elapsed_seconds':time.monotonic()-start}
OUT.mkdir(exist_ok=True,mode=0o700);(OUT/'REPORT.json').write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
signal.alarm(0)
print(json.dumps({'passed':report['passed'],'checks':len(rows),'files':22,'bytes':390194,'new_PCM_SSE_or_model':0,'elapsed':report['elapsed_seconds']},sort_keys=True))
