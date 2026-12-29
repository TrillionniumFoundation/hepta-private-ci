"""Explicit plan/execute/collect for this existing owned T4, via normal scoped CLI.

No allocation, binding mutation, cancellation, takeover, retry, or fallback.
An unknown run remains unknown and may only be observed or collected.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ENTRY='/home/qian-qi/.local/bin/hepta-colab-account'
KEY='ndu-prospective-seven-gpu-first-29c21622-v1'
ARTIFACTS=('hepta-input-attestation.json','hepta-process-resources.json','GPU_PREPARATION.json',
           'GPU_ASSET_INVENTORY.json','GPU_ENCODER.original.zip','GPU_ENCODER_RECEIPT.json','GPU_SOURCE_AFTER.json')
LOCAL_OBSERVER_BUDGETS = {
    'execute': {'work_seconds':1920, 'normal_seconds':1980, 'maximum_calls':2,
                'requested_call_timeouts':[90,1740]},
    'collect': {'work_seconds':2100, 'normal_seconds':2160, 'maximum_calls':11,
                'requested_call_timeouts':[90,90]+[180]*9},
    'cleanup_seconds_per_failed_call':15, 'finalization_reserve_seconds':30,
    'cloud_task_seconds_unchanged':1560, 'new_cloud_dispatch_attempts':1,
    'local_timeout_proves_cloud_stop':False}

def need(v,code):
    if not v:raise ValueError(code)
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def sync_directory(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def write(p,raw):
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(Path(p).read_bytes()==raw,'Complete local control readback')
    sync_directory(Path(p).parent)
def descriptor(p):
    raw=Path(p).read_bytes();return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

class LocalBudget:
    def __init__(self, action):
        self.policy=LOCAL_OBSERVER_BUDGETS[action]
        self.deadline=time.monotonic()+self.policy['work_seconds']
        self.calls=0
    def admit(self, requested):
        available=self.deadline-time.monotonic()-45
        need(self.calls<self.policy['maximum_calls'] and available>=1,
             'Before-next-observer-call boundary; original cloud job is never replayed')
        self.calls+=1
        return min(float(requested),available)


def call(root,label,args,seconds,budget=None):
    import colab_private_owned_gpu as gpu
    actual_timeout=float(seconds) if budget is None else budget.admit(seconds)
    argv=[ENTRY,'qiqian','--provision-key',gpu.OWNED_RUNTIME['provision_key'],'run',*args]
    write(root/(label+'.REQUEST.json'),canonical({'argv':argv,'requested_timeout_seconds':seconds,
          'timeout_seconds':actual_timeout,'local_cleanup_limit_seconds':15}))
    out=root/(label+'.stdout.original');err=root/(label+'.stderr.original')
    failure=None;code=None;started=time.monotonic();proc=None;reaped=False;cleanup_errors=[]
    with out.open('xb',buffering=0) as stdout,err.open('xb',buffering=0) as stderr:
        try:
            # Stay in the enclosing normal process group. Its hard wall bound
            # applies to local observers, and never sends a cloud cancellation.
            proc=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr)
            code=proc.wait(timeout=actual_timeout);reaped=True
        except BaseException as exc:
            # Terminate only this local observer. Never send cloud cancel/stop.
            failure={'type':type(exc).__name__,'message':str(exc)}
            if proc is not None:
                try:
                    proc.terminate();code=proc.wait(timeout=10);reaped=True
                except subprocess.TimeoutExpired:
                    try:
                        proc.kill();code=proc.wait(timeout=5);reaped=True
                    except BaseException as cleanup:
                        cleanup_errors.append({'type':type(cleanup).__name__,'message':str(cleanup)})
                except BaseException as cleanup:
                    cleanup_errors.append({'type':type(cleanup).__name__,'message':str(cleanup)})
        stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
    write(root/(label+'.RETURN.json'),canonical({'exit_code':code,'error':failure,
        'stdout':descriptor(out),'stderr':descriptor(err),'elapsed_seconds':time.monotonic()-started,
        'local_popen_returned':proc is not None,'local_observer_reaped':reaped,
        'cleanup_errors':cleanup_errors,
        'cloud_terminal_inferred_from_local_exit':False}))
    need(failure is None and code==0,'Normal scoped CLI did not return success; retain unknown if applicable')
    need(out.stat().st_size<=8<<20 and err.stat().st_size<=8<<20,'Original output bounds')
    return json.loads(out.read_bytes())

def plan(request_path,destination):
    import colab_private_owned_gpu as gpu
    from hepta_colab import Profile
    request=json.loads(Path(request_path).read_bytes())
    need(request['schema']=='hepta-owned-gpu-request-v1' and request['task_id']==gpu.TASK_ID
        and request['publication_verified'] is True and request['execution_authorized'] is True
        and request['storage_qualification_accepted'] is True
        and request['environment_qualification_accepted'] is True
        and request['earlier_unknown_reconciled_without_reexecution'] is True,
        'Actual publication and explicit new execution authorization')
    need(request['profile_path']==gpu.OWNED_RUNTIME['profile_path'],'Exact original scoped profile path')
    profile=Profile.load(request['profile_path'])
    gpu.validate_bound_profile(profile,{'schema':gpu.SCHEMA})
    binding={'task_id':gpu.TASK_ID,'intent_sha256':hashlib.sha256(canonical(request)).hexdigest(),
             'account_identity_sha256':hashlib.sha256(('colab:'+profile.expected_account_email.strip().casefold()).encode()).hexdigest()}
    expected,bundle=gpu.snapshot(request['input_manifest'],request['input_manifest_sha256'],binding)
    gpu.validate_launcher_context(expected,gpu.OWNED_RUNTIME['provision_key'])
    root=Path(destination);root.mkdir(mode=0o700,parents=False,exist_ok=False)
    sync_directory(root.parent)
    write(root/'REQUEST.original.json',Path(request_path).read_bytes())
    write(root/'CONTEXT.json',canonical(expected))
    code=Path(request['science_code']).read_bytes()
    need(hashlib.sha256(code).hexdigest()==gpu.SCIENCE_SOURCE_SHA256,'Exact published bootstrap')
    write(root/'SCIENCE.py',code)
    write(root/'INPUTS.original.zip',bundle)
    write(root/'PLAN.json',canonical({'schema':'hepta-owned-gpu-plan-v1','request':request,
        'context':expected,'resource_contract':gpu.GPU_RESOURCE_CONTRACT,'key':KEY,'artifacts':ARTIFACTS,
        'local_observer_budgets':LOCAL_OBSERVER_BUDGETS,
        'new_runtime_allocation':False,'same_owned_endpoint_kernel_required':True}))
    return {'planned':True,'directory':str(root),'plan':descriptor(root/'PLAN.json'),'science_executed':False}

def execute(root):
    import colab_private_owned_gpu as gpu
    root=Path(root);value=json.loads((root/'PLAN.json').read_bytes())
    need(value['local_observer_budgets']==LOCAL_OBSERVER_BUDGETS,'Explicit reviewed local observer budgets')
    budget=LocalBudget('execute')
    need(value['key']==KEY and value['context']['protocol_sha256']==hashlib.sha256(Path(gpu.__file__).read_bytes()).hexdigest(),
         'Unchanged immutable new protocol and fixed key')
    # An exclusive marker before submit prevents replay after an unknown response.
    write(root/'EXECUTION_INTENT.json',canonical({'key':KEY,'automatic_retry':False,'cloud_start_attempts_allowed':1}))
    args=['submit','--key',KEY,'--code-file',str(root/'SCIENCE.py'),'--wall-seconds','1560',
          '--private-input-manifest',value['request']['input_manifest'],'--private-input-context',str(root/'CONTEXT.json')]
    for name in ARTIFACTS:args+=['--artifact',name]
    queued=call(root,'SUBMIT',args,90,budget)
    write(root/'JOB.json',canonical(queued))
    need(queued['state']=='queued' and queued['submit_attempts']==0,'Only the one never-dispatched queued request')
    result=call(root,'RUN',['run','--job-id',queued['job_id']],1740,budget)
    write(root/'CLOUD_RESULT.original.json',canonical(result))
    return result

def collect(root,observation):
    root=Path(root);folder=Path(observation);folder.mkdir(mode=0o700,parents=False,exist_ok=False)
    sync_directory(folder.parent)
    budget=LocalBudget('collect')
    if (root/'JOB.json').exists():job=json.loads((root/'JOB.json').read_bytes())
    else:
        observed=call(folder,'INSPECT_KEY',['inspect-key','--key',KEY],90,budget)
        need(observed['found'] is True and observed['request']['code_sha256']==__import__('colab_private_owned_gpu').SCIENCE_SOURCE_SHA256,
             'Original key must resolve to the exact submitted source; no new submit/run')
        job=observed['job']
    result=call(folder,'STATUS',['status','--job-id',job['job_id']],90,budget)
    write(folder/'CLOUD_RESULT.original.json',canonical(result))
    need(result['state'] in ('succeeded','failed','cancelled','timed_out') and result['cloud_execution_stopped'] is True,
         'No terminal result yet: observe this same job, never replay')
    files=[]
    need(type(result['artifacts']) is dict and len(result['artifacts'])<=9
         and set(result['artifacts'])<=set(ARTIFACTS)|{'stdout','stderr'},'Only the nine fixed artifact names')
    for i,(name,row) in enumerate(result['artifacts'].items()):
        target=folder/('artifact_%02d'%i)
        call(folder,'FETCH_%02d'%i,['fetch','--job-id',job['job_id'],'--artifact',name,'--destination',str(target)],180,budget)
        need(descriptor(target)=={'bytes':row['size'],'sha256':row['sha256']},'Whole exact collected original')
        files.append({'artifact':name,'path':str(target),**descriptor(target)})
    write(folder/'COLLECTED_FILE_INDEX.json',canonical({'cloud_job_id':job['job_id'],
        'files':files,'observed_state':result['state'],'same_job_only':True,
        'automatic_reexecution':False}))
    return result

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(allow_abbrev=False);sub=p.add_subparsers(dest='action',required=True)
    a=sub.add_parser('plan');a.add_argument('--request',required=True);a.add_argument('--output',required=True)
    a=sub.add_parser('execute');a.add_argument('--plan-root',required=True)
    a=sub.add_parser('collect');a.add_argument('--plan-root',required=True);a.add_argument('--observation',required=True)
    a=p.parse_args()
    if a.action=='plan':result=plan(a.request,a.output)
    elif a.action=='execute':result=execute(a.plan_root)
    else:result=collect(a.plan_root,a.observation)
    print(canonical(result).decode(),end='',flush=True)
    if a.action!='plan' and result.get('state')!='succeeded':raise SystemExit(2)
if __name__=='__main__':main()
