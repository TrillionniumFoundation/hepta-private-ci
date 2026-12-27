"""Check existing host projections, public cloud records and source reads only."""
import base64,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CHECKS=[]
def check(name,ok):
 CHECKS.append({'name':name,'passed':bool(ok)})
 if not ok:raise ValueError(name)
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def pin(p):return {'path':str(p),**ident(p.read_bytes())}
def obj(p):return json.loads(p.read_bytes())
def unwrap(v):
 if isinstance(v,dict) and v.get('status')=='fulfilled':return unwrap(v['value'])
 if isinstance(v,dict) and 'result' in v and 'name' in v:return unwrap(v['result'])
 if isinstance(v,dict) and 'content' in v:
  check('MCP isError false',not v.get('isError',False));t=[c['text'] for c in v['content'] if c.get('type')=='text'];check('one JSON text',len(t)==1);return json.loads(t[0])
 return v
def save(n,x):
 b=(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode();p=ROOT/n
 with p.open('xb') as f:f.write(b)
 check('saved '+n,p.read_bytes()==b)
def normal(folder):
 request=obj(folder/'REQUEST.json');start=unwrap(obj(folder/'START.original.json'));status=unwrap(obj(folder/'STATUS.original.json'));logs=unwrap(obj(folder/'LOGS.original.json'));result=obj(folder/'RESULT.json')
 j=start['job'];check('one original launch '+str(folder),start['reused'] is False and start['launch']['ok'] is True)
 for k in ('host','executable','args','cwd','idempotency_key'):check('request/start '+k,j[k]==request[k])
 check('matching normal job',j['id']==status['job_id']==logs['job_id'])
 check('complete normal exit0',status['exit_code']==0 and status['state']=='succeeded' and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'])
 check('no timeout/retry/cancel',not any(status[k] for k in ('automatic_retry','timed_out','cancelled')))
 for k in ('stdout','stderr'):
  row=logs[k];b=bytes.fromhex(row['bytes_hex']);check('exact original '+k,row['offset']==0 and row['next_offset']==row['size']==len(b) and row['eof'] and row['text'].encode()==b)
  check('exact normal bytes '+k,status['log_bytes'][k]=={'seen':len(b),'stored':len(b)} and status['log_synced'][k] and not status['log_truncated'][k] and status['log_errors'][k] is None)
  if k=='stdout':check('actual stdout equals saved result',json.loads(b)==result)
  else:check('empty stderr',not b)
 check('no automatic rotation',result['result']['automatic_account_rotation'] is False)
 check('all recorded candidates not ready',all(r['ready'] is False for r in result['result']['candidates']))
 return {'job':j['id'],'request':pin(folder/'REQUEST.json'),'result':pin(folder/'RESULT.json'),'normal_status':pin(folder/'STATUS.original.json'),'normal_logs':pin(folder/'LOGS.original.json'),'recorded_candidates':result['result']['candidates'],'normal_exit0_is_not_ready':True}
hosts=unwrap(obj(ROOT/'evidence/ROOT_461_HOST_LIST.tool.json'))['hosts']
config=unwrap(obj(ROOT/'evidence/ROOT_461_EFFECTIVE_CONFIG.tool.json'))
check('exact seven current aliases',[r['name'] for r in hosts]==['ai395','desktop','mac','main','pocket4','rog','x230'])
check('effective config same seven aliases',[r['alias'] for r in config['hosts']]==[r['name'] for r in hosts])
check('effective config is not target readiness',config['target_probe_performed'] is False)
current=[]
for tool,name in [('CURRENT_CLI_READ.tool.json','hepta-compute.current'),('CURRENT_BOOTSTRAP_READ.tool.json','bootstrap_fixed.current.py')]:
 d=unwrap(obj(ROOT/'evidence'/tool));b=base64.b64decode(d['data_base64'],validate=True)
 check('complete source read '+name,d['offset']==0 and d['eof'] and d['next_offset']==d['size']==len(b))
 check('source SHA '+name,hashlib.sha256(b).hexdigest()==d['chunk_sha256'] and b==(ROOT/'originals'/name).read_bytes())
 current.append({'remote_path':d['path'],'version':d['version'],'source':pin(ROOT/'originals'/name),'tool_original':pin(ROOT/'evidence'/tool)})
entry=(ROOT/'originals/hepta-compute.current').read_text();boot=(ROOT/'originals/bootstrap_fixed.current.py').read_text()
check('current evaluate routes to v23 compute','v23-readiness-diagnostics-29c21622-v2/bootstrap_fixed.py compute "$@"' in entry)
check('bootstrap fixed isolated release','if not sys.flags.isolated or not sys.dont_write_bytecode:' in boot and '"compute":"hepta_compute_adoption"' in boot)
check('bootstrap keeps source manifest gate','ADOPTION_RELEASE_HASH_MISMATCH' in boot and 'hepta_compute_base.py' in boot and 'trusted/account_launcher.py' in boot)
old=normal(ROOT/'originals')
latest={p:normal(ROOT/'qiqian_437'/p) for p in ('colab','kaggle')}
check('exact Colab recorded blocker',latest['colab']['recorded_candidates'][0]['blockers']==['AUTH_KEYRING_LOCKED'])
check('exact Kaggle recorded blocker',latest['kaggle']['recorded_candidates'][0]['blockers']==['HTTP_ERROR'])
check('last known qiqian only',all(len(r['recorded_candidates'])==1 and r['recorded_candidates'][0]['account']=='qiqian' for r in latest.values()))
check('older six configured pairs',len(old['recorded_candidates'])==6)
result={'schema':'hepta.cloud-bridge.targeted-source-discovery.v1','passed_evidence_checks':True,'checks':CHECKS,'current_host_aliases':[r['name'] for r in hosts],'cloud_aliases_present':False,'current_entry_and_bootstrap':current,'bridge_found':True,'bridge_kind':'Installed hepta-compute CLI through normal h_process_start on rog, not a cloud host alias.','current_provider_session_probe_performed':False,'current_bootstrap_executed':False,'entire_release_hash_gate_reexecuted':False,'credential_store_or_environment_read':False,'cloud_job_allocation':False,'new_login_or_account_rotation':False,'scientific_execution':False,'latest_saved_qiqian_observations':latest,'earlier_all_configured_observation':old,'current_ready_session_established_by_this_discovery':False,'interpretation':'A real installed official bridge exists and prior normal invocations completed. Last saved provider observations are not ready. Source presence and host capability projection do not prove current authentication, quota, a runnable cloud session, or every argument permission. HTTP_ERROR does not identify an HTTP status or root cause.','next_resource_policy':'Keep Colab/Kaggle first when an official current admission is ready and the numerical profile is bound. This source-only discovery authorizes no new cloud request. Continue already-authorized bounded ROG CPU research; do not stall on absent ready evidence.','input_pins':{'root_host_list':pin(ROOT/'evidence/ROOT_461_HOST_LIST.tool.json'),'root_effective_config':pin(ROOT/'evidence/ROOT_461_EFFECTIVE_CONFIG.tool.json'),'latest_root_review':pin(ROOT/'qiqian_437/ROOT_REVIEW.json'),'current_tool_names':pin(ROOT/'evidence/AVAILABLE_H_TOOL_NAMES.json')},'last_saved_cloud_git_commit':'442b33150fe1f0d24a305e9d4104c2e155b98241','last_saved_qiqian_subtree':'5061fa95b62e293ea32721f6fc7300a591130d7c'}
save('RESULT.json',result)
print(json.dumps({'passed':True,'checks':len(CHECKS)-1,'bridge_found':True,'new_readiness_probes':0,'new_cloud_allocations':0,'result':pin(ROOT/'RESULT.json')}))
