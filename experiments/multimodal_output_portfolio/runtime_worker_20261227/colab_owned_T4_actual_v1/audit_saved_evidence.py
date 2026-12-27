"""Only saved originals; no cloud SDK, probe, model, or network execution."""
import base64, hashlib, json
from pathlib import Path
from verify_normal_originals import exact_write, verify, tool
P = Path(__file__).resolve().parent
C = []
def ck(name, value):
    C.append({'name': name, 'passed': bool(value)})
    if not value: raise ValueError(name)
def j(name): return json.loads((P/name).read_bytes())
def desc(name):
    b=(P/name).read_bytes()
    return {'name':name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
normal=[]
for path in sorted((P/'queries').iterdir()):
    r=verify(path.name); s=tool(path/'START.tool.json')
    ck(path.name+'.once',s['reused'] is False and s['job']['launch_state']=='launched')
    ck(path.name+'.terminal',r['state']=='succeeded' and r['exit_code']==0 and not any(r[k] for k in ('automatic_retry','cancelled','timed_out')))
    normal.append(r)
ck('fifteen_normal_control_jobs',len(normal)==15)
before=j('queries/inventory/stdout.original');after=j('queries/post_create_inventory/stdout.original')
created=j('queries/create/stdout.original');bound=j('queries/bind/stdout.original')
submitted=j('queries/environment_submit/stdout.original');done=j('queries/environment_run/stdout.original')
env=j('ENVIRONMENT.original.json');wanted={'accelerator':'T4','shape':'STANDARD','variant':'GPU'}
for label,inv in [('before',before),('after',after)]:
    ck(label+'.free',inv['subscription']=={'status':'available','tier':'SUBSCRIPTION_TIER_FREE'})
    ck(label+'.paid_units_zero',inv['consumption']['status']=='available' and inv['consumption']['paid_compute_units_balance']==0)
    ck(label+'.eligible',any(all(r.get(k)==v for k,v in wanted.items()) and r['eligible'] is True for r in inv['eligibility']['runtime_specs']))
ck('same_account',before['account']['account_email']==after['account']['account_email']==created['account_email']==bound['account_email'])
ck('new_owned_runtime',created['phase']=='runtime_ready' and created['owned_runtime'] is True and created['owned_kernel'] is False and created['runtime_submit_attempts']==1 and created['kernel_submit_attempts']==0)
ck('exact_T4',created['requested_spec']==created['actual_spec']==wanted)
ck('distinct_endpoint',created['endpoint'] not in {r['endpoint'] for r in before['assignments']['runtimes']})
ck('bound_owned_kernel',bound['phase']=='bound' and bound['owned_runtime'] is True and bound['owned_kernel'] is True and bound['runtime_submit_attempts']==bound['kernel_submit_attempts']==1)
for k in ('key','endpoint','client_session_id','notebook_hash','session_name','requested_spec','actual_spec','resource_contract'):
    ck('create_bind.'+k,created[k]==bound[k])
ck('scoped_profile',bound['key']=='ndu-prospective-encoder-29c21622-v1' and bound['profile_path'].endswith(hashlib.sha256(bound['key'].encode()).hexdigest()+'.json'))
ck('bound_contract',bound['bound_resource_contract_sha256']==bound['resource_contract']['sha256'])
ck('assigned_after',any(r['endpoint']==bound['endpoint'] and all(r[k]==v for k,v in wanted.items()) for r in after['assignments']['runtimes']))
ck('probe_source',submitted['code_sha256']==done['code_sha256']==desc('ENVIRONMENT_PROBE.py')['sha256'])
for k in ('job_id','endpoint','kernel_id','session_id','payload_sha256','remote_dir'):
    ck('probe_submission.'+k,submitted[k]==done[k])
ck('probe_profile',done['endpoint']==bound['endpoint'] and done['kernel_id']==bound['kernel_id'] and done['session_id']==bound['client_session_id'])
ck('single_dispatch',submitted['submit_attempts']==0 and done['submit_attempts']==1 and done['state']=='succeeded' and done['error_code'] is None)
ck('no_private_inputs',submitted['private_inputs'] is None and done['private_inputs'] is None)
r=done['cloud_receipt']
ck('cloud_closed',r['state']=='succeeded' and r['exit_code']==0 and r['cloud_execution_stopped'] is True and r['cloud_process_group_alive'] is False and r['execution_started'] is True and r['reason'] is None)
for k in ('job_id','endpoint','kernel_id','session_id','payload_sha256'): ck('receipt.'+k,r[k]==done[k])
for channel in ('stdout','stderr'):
    v=j('queries/environment_'+channel+'/stdout.original');raw=base64.b64decode(v['data_base64'],validate=True);entry=done['artifacts'][channel]
    ck(channel+'.identity',v['job_id']==done['job_id'] and v['stream']==channel)
    ck(channel+'.full',v['offset']==0 and v['next_offset']==v['observed_size']==len(raw) and v['verified'] is True and v['eof'] is True)
    ck(channel+'.bytes',raw==v['text'].encode() and hashlib.sha256(raw).hexdigest()==v['sha256']==entry['sha256'] and len(raw)==entry['size'])
    exact_write(P/('CLOUD_'+channel+'.original'),raw)
raw=(P/'ENVIRONMENT.original.json').read_bytes();fetch=j('queries/environment_fetch/stdout.original');remote=tool(P/'ENVIRONMENT_ARTIFACT_READBACK.tool.json')['files'][0]
ck('fetch_verified',fetch['verified'] is True and fetch['job_id']==done['job_id'] and fetch['artifact']=='ENVIRONMENT.json')
ck('all_environment_bytes',raw==(P/'CLOUD_stdout.original').read_bytes()==remote['text'].encode())
ck('all_environment_sizes',len(raw)==fetch['size']==remote['size']==done['artifacts']['ENVIRONMENT.json']['size'])
ck('all_environment_hashes',hashlib.sha256(raw).hexdigest()==fetch['sha256']==remote['sha256']==done['artifacts']['ENVIRONMENT.json']['sha256'])
ck('environment_passed',env['passed'] is True and all(env['checks'].values()) and not env['errors'] and all(v==0 for v in env['scope'].values()))
gpu=env['gpu_query']
for stream in ('stdout','stderr'): ck('gpu_raw.'+stream,base64.b64decode(gpu[stream+'_base64'],validate=True)==gpu[stream+'_text'].encode())
ck('T4_metadata',gpu['returncode']==0 and gpu['returned'] is True and 'Tesla T4' in gpu['stdout_text'])
summary={'schema':'ndu.prospective-colab.saved-evidence-audit.v1','passed':True,'checks':C,
 'normal_jobs':[{'name':x['name'],'job_id':x['job_id'],'exit_code':x['exit_code'],'streams':x['streams']} for x in normal],
 'bound_resource':bound,'cloud_receipt':r,'environment':desc('ENVIRONMENT.original.json'),
 'old_endpoint_absence':{'endpoints':sorted({x['endpoint'] for x in before['assignments']['runtimes']}-{x['endpoint'] for x in after['assignments']['runtimes']}),'cause':'unknown','continuous_old_CPU_availability_verified':False,'explicit_stop_restart_unassign_takeover_requested':False},
 'counts':{'normal_control_jobs':15,'runtime_assign':1,'kernel_create':1,'read_only_probe':1,'scientific':0,'models':0,'targets':0,'package_installs':0,'paid_purchase_or_upgrade':0},
 'lease_expiry_observed':False,'job_wall_cap_is_not_lease_TTL':True,
 'Kaggle_latest':j('queries/kaggle_evaluate/stdout.original')}
out=(json.dumps(summary,sort_keys=True,separators=(',',':'))+'\n').encode();exact_write(P/'SAVED_EVIDENCE_AUDIT.json',out)
print(json.dumps({'passed':True,'checks':len(C),'bytes':len(out),'sha256':hashlib.sha256(out).hexdigest(),'endpoint':bound['endpoint']}))
