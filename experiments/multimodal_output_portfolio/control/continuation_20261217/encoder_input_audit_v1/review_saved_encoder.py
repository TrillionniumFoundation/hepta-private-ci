"""Independent saved source/JSON inspection. No encoder/module execution."""
import hashlib,json,time,resource,signal
from pathlib import Path
B=Path('/workspace/scratch/722d298732ac/.audit_tmp')
D=B/'encoder_input_audit_v1'
rows=[]
def ck(v,k):
 rows.append({'label':k,'passed':bool(v)})
 if not v: raise AssertionError(k)
def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));signal.alarm(30)
start=time.monotonic();inp=json.loads((D/'FETCHED_TEXTS.json').read_bytes())
ck(inp['tree_entries']==315 and not inp['tree_truncated'],'fixed_originals_tree_complete')
fixed={}
identities=[]
for r in inp['fixed']+inp['records']:
 raw=r['content'].encode()
 ck(git(raw)==r['git_blob'] and (r['bytes'] is None or len(raw)==r['bytes']),'fetched_full_text_identity:'+r['path'])
 identities.append({'path':r['path'],'bytes':len(raw),'sha256':sha(raw),'published_git_blob':r['git_blob']})
 if r in inp['fixed']:fixed[r['path']]=(raw,json.loads(raw) if r['path'].endswith('.json') else raw.decode())
bank=fixed['BANK_MANIFEST.json'][1];result=fixed['encoder_result.original.json'][1];closure=fixed['source_manifest.original.json'][1];source=fixed['encode_epic64.py'][1]
ck(sha(fixed['BANK_MANIFEST.json'][0])=='909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c','fixed_BANK_SHA')
ck(sha(fixed['source_manifest.original.json'][0])==bank['source_manifest_sha256']==result['source_manifest_sha256'],'source_closure_binding')
ck(sha(fixed['runtime_lock.original.json'][0])==bank['runtime_lock_sha256']==result['runtime_lock_sha256'],'runtime_lock_binding')
ck(sha(fixed['encode_epic64.py'][0])==closure['sources']['encode_epic64.py']['sha256']=='02cdcda3b556226ef3778584cc4be1a8af8ec90a4e58f048469c538555c68a79','encoder_source_bound')
ck(result['complete'] and result['exit_code']==0 and result['forward_attempts']==result['completed_forwards']==64 and result['completed_packets']==16,'saved_encoder_completion')
ck(not result['model_parameters_changed'] and not result['training_executed'] and not result['natural_semantic_quality_established'],'frozen_encoder_scope')
ck(bank['model_revision']==result['model_revision']==fixed['model_api.original.json'][1]['sha'],'fixed_model_revision')
published={r['path']:r for r in inp['records']};sums={'audio':0,'vision':0,'language':0};examples=[];patterns={}
modes=['text','image','audio','video']
special=[set(),{'pixel_values','image_position_ids'},{'input_features','input_features_mask'},{'pixel_values_videos','video_position_ids','num_frames_per_video'}]
for i,p in enumerate(bank['packets']):
 for m,mode in enumerate(modes):
  name=f'forwards/{i:02d}_{mode}.json';item=published[name];raw=item['content'].encode();v=json.loads(raw);ref=p['encoder_rows'][m]
  ck(len(raw)==ref['forward_record']['bytes'] and sha(raw)==ref['forward_record']['sha256']==ref['forward_record_sha256'],'BANK_record_bytes:'+name)
  ck(v['index']==4*i+m and v['packet_index']==i and v['modality']==mode and v['input']==p['inputs'][m] and v['input_sha256']==ref['input_sha256']==p['inputs'][m]['sha256'],'modality_input_binding:'+name)
  ck(v['unit_f32_sha256']==ref['unit_f32_sha256'] and v['vectors']==ref['raw_and_unit_vectors'],'saved_vector_link:'+name)
  ck(v['model_revision']==bank['model_revision'] and v['runtime_lock_sha256']==bank['runtime_lock_sha256'],'per_forward_source_runtime:'+name)
  keys=set(v['processor_tensors']);expected={'vision':int(m in (1,3)),'audio':int(m==2),'language':1}
  ck(special[m]<=keys and len(keys&{'pixel_values','pixel_values_videos','input_features'})==int(m!=0) and v['tower_calls']==expected,'actual_numeric_tensors_and_towers:'+name)
  ck(v['hidden_shape']==[1,len(v['input_ids'][0]),768] and v['processor_tensors']['input_ids']['shape']==[1,len(v['input_ids'][0])] and len(v['attention_mask'][0])==len(v['input_ids'][0]),'saved_sequence_shapes:'+name)
  ck(v['hidden_and_processor_tensor_words_saved'] is False,'intermediate_words_not_saved:'+name)
  if m==3:ck(v['video_metadata_returned'] and v['processor_tensors']['pixel_values_videos']['shape'][0]==4,'four_frame_video:'+name)
  for k,x in expected.items():sums[k]+=x
  patterns.setdefault(mode,set()).add(tuple((k,tuple(q['shape']),q['dtype']) for k,q in sorted(v['processor_tensors'].items()) if k not in ('input_ids','attention_mask')))
  if i==0:examples.append({'modality':mode,'record_git':item['git_blob'],'record_sha256':sha(raw),'input_sha256':v['input_sha256'],'processor_tensors':v['processor_tensors'],'hidden_shape':v['hidden_shape'],'tower_calls':v['tower_calls'],'intermediate_words_saved':False})
ck(sums==result['actual_tower_calls']=={'audio':16,'vision':32,'language':64},'64_tower_aggregate')
for snippet,label in [('return {"images": [Image.frombytes("RGB", (32, 32), bytes(values))]','raw_pixels_to_processor'),('return {"audio": [array], "sampling_rate": 16000}','PCM_to_audio_processor'),('return {"videos": [array]','four_frames_to_video_processor'),('hidden = model(**moved).last_hidden_state','numeric_kwargs_enter_model'),('module.register_forward_pre_hook(hook)','actual_tower_hook'),('unit_words.append(words[3072:])','unit_vector_concatenation'),('item = packet["inputs"][mode]','only_damaged_input_in_forward'),('with torch.inference_mode():','encoder_inference_context')]:
 ck(snippet in source,'static_source_callchain:'+label)
down=[]
for fname,hashvalue in [('legacy_model.py','4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8'),('worker_helpers.py','069d711801229621e14fe8fea7483cba9ca2fd274276c44fbc6f00a88e26f165')]:
 raw=(B/'recovered_archives/old59/source_originals'/fname).read_bytes()
 ck(sha(raw)==hashvalue,'downstream_frozen_source:'+fname)
 down.append({'name':fname,'bytes':len(raw),'sha256':sha(raw),'computed_git_blob':git(raw)})
 txt=raw.decode()
 if fname=='worker_helpers.py':
  ck('torch.tensor(values, dtype=torch.float32, device="cpu").reshape(4, 768)' in txt and 'row["unit_f32_sha256"] == sha(words)' in txt,'downstream_actual_F32_tensor_and_unit_hash')
 else:
  ck('torch.tanh(TF.linear(embedding[m], self.weights["adapter_w"][m]' in txt and 'return torch.cat(blocks)' in txt,'downstream_four_affine_tanh_blocks')
report={'schema':'hepta.encoder-four-modal-input-saved-audit.v1','passed':all(r['passed'] for r in rows),'checks_count':len(rows),'checks':rows,'source_identity_records':identities,'downstream_sources':down,'examples_packet00':examples,'saved_actual_tower_calls':sums,'processor_numeric_patterns':{k:[list(v) for v in sorted(vals)] for k,vals in patterns.items()},'actual_records_read':64,'record_bytes':sum(r['bytes'] for r in inp['records']),'full_processor_or_hidden_words_independently_replayed':False,'new_encoder_model_processor_codec_AST_calls':0,'new_training_or_hyperparameter_selection':False,'elapsed_seconds':time.monotonic()-start,'scope':'Saved original JSON plus frozen-source call chain; full intermediate words unavailable; historical recorded execution evidence, not a rerun or semantic-generalization proof.'}
(D/'REPORT.json').write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
signal.alarm(0)
print(json.dumps({'passed':report['passed'],'checks':len(rows),'records':64,'towers':sums,'new_model_calls':0,'elapsed':report['elapsed_seconds']},sort_keys=True))
