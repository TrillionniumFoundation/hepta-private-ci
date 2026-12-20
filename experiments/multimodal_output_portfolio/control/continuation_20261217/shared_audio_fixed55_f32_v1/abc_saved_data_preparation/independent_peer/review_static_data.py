"""Byte/JSON interface review only. No reviewed module is imported or run."""
import hashlib,json,resource,signal,time
from pathlib import Path
BASE=Path('/workspace/scratch/722d298732ac/.audit_tmp')
A=BASE/'fixed55_abc_saved_data_v1'
OUT=BASE/'fixed55_abc_runtime_peer_v1'
rows=[]
def ck(ok,label,detail=None):
    rows.append({'label':label,'passed':bool(ok),'detail':detail})
    if not ok: raise AssertionError(label)
def sha(b): return hashlib.sha256(b).hexdigest()
def git(b): return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
resource.setrlimit(resource.RLIMIT_CPU,(20,21))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
signal.alarm(30)
start=time.monotonic()
pins={'abc_saved_pcm.py':'bb4007a84f63693938292bf6b09ee2ef1ff8adec','INPUT.json':'e011688dfc069a693b13739747c434775ceeb096','BUDGET.json':'0a697000a94c793aecebccce0dca1965094fab94','PROCESS.json':'04724faee573f7c6ae6d898cd7b58224b1a41f8b','CONTRACT_ZH.md':'1cda6cde406cf8ea2d642ca7aa70c33ef5d1f28a'}
raw={}
for name,pin in pins.items():
    b=(A/name).read_bytes();raw[name]=b
    ck(git(b)==pin,'prepared_original:'+name,{'bytes':len(b),'sha256':sha(b),'git_blob':git(b)})
cfg=json.loads(raw['INPUT.json']);budget=json.loads(raw['BUDGET.json']);process=json.loads(raw['PROCESS.json']);text=raw['abc_saved_pcm.py'].decode()
ck(len(text.splitlines())==405,'source405lines')
ck(cfg['source_sha256']==budget['source']['sha256']==process['source']['sha256']==sha(raw['abc_saved_pcm.py']),'SOURCE_cascade')
ck(budget['input']['sha256']==process['input']['sha256']==sha(raw['INPUT.json']),'INPUT_cascade')
ck(process['arguments'][:4]==['-I','-S','-B','-u'] and process['arguments'][5]==cfg['source_sha256'] and process['arguments'][7]==sha(raw['INPUT.json']) and process['arguments'][8]==cfg['output_dir'],'fixed_isolated_argv')
ck(process['self_limits']==budget['resources'] and process['outer_process_group_hard_wall'] is None and process['root_only_execution'],'single_process_resource_scope')
ck(len(budget['output_caps'])==22 and sum(budget['output_caps'].values())==5177344,'22_output_caps')
ck(len(cfg['files'])==95==cfg['input_file_count'] and len({r['path'] for r in cfg['files'].values()})==95,'95_unique_inputs')
ck(sum(r['bytes'] for r in cfg['files'].values())==39907284==cfg['input_total_bytes']==budget['input_bytes'],'95_input_total')
data={}
for role,p in sorted(cfg['files'].items()):
    b=Path(p['path']).read_bytes()
    ck(len(b)==p['bytes'] and sha(b)==p['sha256'] and git(b)==p['computed_git_blob'],'actual_identity:'+role)
    if p['path'].endswith('.json'):data[role]=json.loads(b)
for role,p in cfg['files'].items():
    if 'manifest_role' in p:
        m={r['name']:r for r in data[p['manifest_role']]['files']}
        z=m[p['manifest_name']]
        ck((z['bytes'],z['sha256'])==(p['bytes'],p['sha256']),'original_manifest:'+role)
ck(data['quality_C']['fixed_floors']==data['quality_A_recovery']['fixed_floors'] and data['quality_C']['fixed_floors']['checkpoint_sha256']=='95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2','original95899_floor_fields')
ck(data['decision_C']['incumbent']['checkpoint_sha256']==cfg['A_checkpoint_sha256']=='677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8','A677d_identity')
ck(data['decision_C']['candidate']['checkpoint_sha256']==cfg['C_checkpoint_sha256']=='583913b24b215bbd8e1ddf2d618f58926f23b46d60dfb6ff3b0f85ff276496d5','C55_identity')
ck(data['decision_C']['candidate']==data['decision_C']['retained'] and data['decision_C']['committed'] and not data['decision_C']['deployment_accepted'],'actual_retained_and_nonproduction_scope')
ck(len(data['method_C']['SSE_rows'])==152 and len(data['fixed_words']['changes'])==110 and len(data['fixed_words']['signed_coefficients55'])==64,'method_word_access_shapes')
ck(data['installation_C']['words_installed']==110 and data['installation_C']['new_inverse_queries']==0,'actual_installation_access_fields')
ck(not data['dev_C']['used_to_change_candidate_or_thresholds'] and data['dev_C']['selection_complete_before_any_development_payload_read'],'saved_dev_order_declaration')
summary=[]
payload_fields={'mode','quality','bytes','sha256','decoded_valid','structural_complete','decode_status','emission_public_state_f32_hex','model_head_argument_state_f32_hex','feedback_f64_hex'}
node_fields={'state_f32_hex','policy_f32_hex','integer_counts','public_history_sha256','normalized_represented_probabilities','legal_actions'}
for k,c in enumerate(cfg['contexts']):
    split,i=c['split'],c['index']
    ck((split,i)==(('train',k) if k<8 else ('dev',k-8)),'context_order:'+str(k))
    old,new=data[c['A_tree']],data[c['C_tree']]
    bank=[p for p in data['bank_manifest']['packets'] if p['split']==('train' if split=='train' else 'eval')][i]
    target=cfg['files'][c['target']]
    ck(bank['video_id']==c['video_id']==old['video_id']==new['video_id'] and old['targets_sha256']==new['targets_sha256'],'context_pairing:'+str(k))
    ck(target['sha256']==old['targets_sha256'][2]==bank['targets'][2]['sha256'] and target['bytes']==bank['targets'][2]['bytes'],'target_pairing:'+str(k))
    for tag,t in [('A',old),('C',new)]:
        ck(t['schema']=='neural-media-complete-tree-payload-v1' and (len(t['payloads']),len(t['policy_nodes']),len(t['first_branches']),len(t['leaves']))==(76,9,8,73) and t['integer_total']==1024 and t['failure_probability_count']==0,'tree_schema:'+str(k)+tag)
        ck(all(payload_fields<=set(p) and isinstance(p['quality'],list) and len(p['quality'])==2 for p in t['payloads']) and all(node_fields<=set(n) for n in t['policy_nodes']),'accessed_fields:'+str(k)+tag)
        ck(len(t['payload_storage']['offsets'])==76 and all(isinstance(v,int) for v in t['payload_storage']['offsets']) and t['payload_storage']['bundle']['sha256']==cfg['files'][c[tag+'_bundle']]['sha256'],'offset_bundle_schema:'+str(k)+tag)
    aid=[j for j,p in enumerate(old['payloads']) if p['mode']=='audio']
    cid=[j for j,p in enumerate(new['payloads']) if p['mode']=='audio']
    ck(aid==cid and len(aid)==19,'19_audio_order:'+str(k))
    ck([l['path'] for l in old['leaves']]==[l['path'] for l in new['leaves']] and [l['payload_ids'] for l in old['leaves']]==[l['payload_ids'] for l in new['leaves']],'all_path_payload_pairing:'+str(k))
    x=data['quality_C']['baseline']['contexts'][i] if split=='train' else data['dev_C']['original_accepted']['contexts'][i]
    y=data['quality_C']['candidate']['contexts'][i] if split=='train' else data['dev_C']['retained']['contexts'][i]
    ck(x['video_id']==y['video_id']==c['video_id'] and all(len(r[f])==4 for r in (x,y) for f in ('policy_weighted_quality','fixed_mu_quality')),'saved_metric_schema:'+str(k))
    if split=='train':
        ss=data['method_C']['SSE_rows'][19*i:19*(i+1)]
        ck([r['payload_index'] for r in ss]==aid and all({'old_sse','new_sse','old_minus_new_sse'}<=set(r) for r in ss),'saved_SSE_row_order:'+str(k))
        fr=data['decision_C']['conditional32_floor']['rows'][4*i:4*i+4]
        ck([r['modality'] for r in fr]==list(range(4)) and all(r['video_id']==c['video_id'] for r in fr),'four_floor_index_order:'+str(k))
    summary.append({'split':split,'index':i,'video_id':c['video_id'],'audio_payload_ids':aid,'target_sha256':target['sha256']})
codec=(BASE/'recovered_archives/old59/source_originals/codec.py').read_bytes()
ck(len(codec)==11489 and sha(codec)=='628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36','original_codec_only_source_identity')
for s,name in [("b=[v+d for v,d in zip(ya,z)]",'unclamped_B'),("if not -32767<=v<=32767",'B_domain'),("actual-ideal==correction",'exact_integer_SSE'),("sums['law_shift_quality']+=(wc[j]-wa[j])*(1-F(sc,K))",'C_quality_in_law_shift'),("qc[2]-qa[2]==sums['actual_A_law']/K+sums['law_shift_quality']",'ownlaw_decomposition'),("mu[j]+=F(1,73)",'73leaf_mu'),("None if domain_bad else pair(sums['formal_B_quality_A_law'])",'invalid_B_mean_null'),("'INVALID_COUNTERFACTUAL_DOMAIN'",'B_invalid_not_complete'),("'attribution_is_conditional_saved_data_not_new_forward_confirmation':True",'attribution_limit'),("'CE_is_saved_evidence_only':True",'saved_CE_only'),("status,error='UNKNOWN_RESOURCE_PREFIX'",'resource_unknown'),("return exit_code if complete else 2",'incomplete_nonzero'),("'manifest_excludes_itself':True",'manifest_excludes_self')]:
    ck(s in text,'source_scope:'+name)
report={'schema':'hepta.fixed55.abc.independent-static-data-interfaces.v1','passed':all(r['passed'] for r in rows),'checks_count':len(rows),'checks':rows,'contexts':summary,'all95_input_bytes_read_hashed':39907284,'source_import_or_execution':False,'AST_execution':False,'new_SSE_feedback_Hamilton_model_solver_exp_log_or_sampling':False,'new_candidate':False,'elapsed_seconds':time.monotonic()-start,'scope':'Pure identity/JSON/type/index checks; mathematics manually reviewed; not ABC execution.'}
OUT.mkdir(exist_ok=True,mode=0o700)
(OUT/'REPORT.json').write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
signal.alarm(0)
print(json.dumps({'passed':report['passed'],'checks':len(rows),'bytes_hashed':39907284,'reviewed_source_runs':0,'elapsed':report['elapsed_seconds']},sort_keys=True))
