import hashlib,json,os,sys
from pathlib import Path
root=Path(sys.argv[1]);data=root/'ORIGINAL_SCIENCE'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def parse(p):return json.loads(p.read_bytes())
def require(v,msg):
 if not v:raise ValueError(msg)
tree=data/'COMPLETE_TREE.json';idx=parse(tree);actual={}
for p in data.rglob('*'):
 require(not p.is_symlink(),'symlink in evidence')
 if p.is_file() and p!=tree:actual[p.relative_to(data).as_posix()]={'bytes':p.stat().st_size,'sha256':sha(p)}
declared={x['path']:{'bytes':x['bytes'],'sha256':x['sha256']} for x in idx['files']}
require(len(declared)==len(idx['files']) and actual==declared and idx['index_excludes_only_itself'],'original full raw set or bytes differ')
res=parse(data/'RESULT.json');seal=parse(root/'SEALED.json');require('FAILED.json' not in actual,'failed original episode')
require(sha(root/'one_probe_native_v1.py')==seal['source_sha256'] and sha(root/'ONE_PROBE_PROTOCOL_V1.json')==seal['protocol_sha256'],'seal changed')
claims=parse(data/'CLAIM.json');require(claims['source_sha256']==seal['source_sha256'] and claims['protocol_sha256']==seal['protocol_sha256'],'claim changed')
proto=parse(root/'ONE_PROBE_PROTOCOL_V1.json'); cb=parse(data/'NATIVE/CALLBACKS.json');seeds=parse(data/'OWNED_STREAMS.json')
allseeds=[x['seed'] for key in ('decision_streams','callback_streams') for x in seeds[key]];require(len(set(allseeds))==len(allseeds),'seed reuse')
R=[]; C=L=0
for i,d in enumerate(res['actual_decisions']):
 path=data/f'DECISION-{i:02d}';require(d==parse(path/'DECISION.json'),'decision changed')
 sim=parse(path/'SIMULATED/TRANSITION.json');real=parse(path/'REAL/TRANSITION.json')
 rr=d['probe'];events=[parse(x) for x in sorted((path/'EVENTS').glob('*.json'))]
 ops=[x for x in events if x['kind']=='primitive_started'];lc=sum(x['operation']=='leaf' for x in ops);cc=len(ops)-lc
 require(len(events)==rr['all_events'] and len(ops)==rr['used'] and rr['used']<=proto['per_decision_probe_cap'][i],'charge changed')
 require(cc==rr['charged_transitions'] and lc==rr['charged_leaves'] and sim['action']==d['candidate'] and real['action']==d['real_action'],'raw transition/charge differs')
 require(sim['from']==real['from']==d['predecision_state_id'] and sim['seed']!=real['seed']
     and sim['to']==rr['child_identity_discarded'] and real['to']==d['real_child_identity'],'simulated origin/innovation/child mismatch')
 require(d['real_action']==(d['fallback'] if rr['status']=='primitive_cap' or rr['bit'] is True else d['candidate']),'rule differs')
 if i:require(res['actual_decisions'][i-1]['real_child_identity']==real['from'],'actual state chain broken')
 require(d['separate_tensor_storage_verified'] and d['real_parent_unchanged_verified'],'fork checks missing')
 C+=cc;L+=lc;R.append(bool(rr['bit'] is True))
leaves=[x for x in (data/'NATIVE/QUERIES').iterdir() if x.name.endswith('-leaf')]
for p in leaves:
 rr=parse(p/'RESULT.json');require(rr['media_files']==4 and len([f for f in (p/'MEDIA').rglob('*') if f.is_file()])==4,'missing media')
 require(abs(rr['X']-1/(1+rr['canonical_kernel']))==0,'reciprocal mismatch')
require(len(leaves)==L+1 and res['all_core_calls']==C+2 and res['all_media_files']==4*(L+1) and res['real_core']==2,'cost mismatch')
require(res['global_rng_unchanged'] and res['all_parameters_buffers_unchanged'] and res['autograd_calls']==res['optimizer_updates']==res['provider_calls']==0,'execution invariants changed')
out={'schema':'hepta.one-probe.local-native-independent-byte-qualification.v1','status':'one_registered_native_episode_verified','raw_files_including_index':len(actual)+1,'raw_bytes_including_index':sum(v['bytes'] for v in actual.values())+tree.stat().st_size,'index_sha256':sha(tree),'index_bytes':tree.stat().st_size,'all_declared_raw_files_rehashed':True,'exact_set':True,'source_sha256':seal['source_sha256'],'protocol_sha256':seal['protocol_sha256'],'sealed_before_science_sha256':sha(root/'SEALED.json'),'result_sha256':sha(data/'RESULT.json'),'result_bytes':(data/'RESULT.json').stat().st_size,'public_catalog_identity':res['catalog_content_identity'],'full_model_file_sha256':res['full_model_file_sha256'],'environment_sha256':res['environment_sha256'],'unique_owned_streams':len(allseeds),'catalog_constructors':240,'public_encoder_calls':res['encoder_calls'],'real_decisions':2,'old_policy_forwards':res['policy_eval_real_state']+res['inner_old_actor_calls'],'simulated_core':C,'real_core':2,'simulated_codec':L,'real_codec':1,'all_media_files':4*(L+1),'zero_bit_observed':False in R,'one_bit_observed':True in R,'cap_observed':any(x['probe']['status']=='primitive_cap' for x in res['actual_decisions']),'claim_scope':'Single CPU Torch2.10 source/model interface, not population utility or net efficiency. No native rerun, no inherited Kaggle runtime qualification.','new_neural_executions_for_this_verification':0,'new_provider_calls':0,'new_optimizer_steps':0}
with (root/'VERIFIED_ORIGINAL.json').open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
print(json.dumps(out,sort_keys=True))