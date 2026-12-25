"""Bind already-read files and package static findings; no target imports."""
from pathlib import Path
import hashlib, json, os, resource, time, zipfile

ROOT=Path(__file__).resolve().parent
OLD=Path('/tmp/wsp-20a6-neuron/act40_source_closure_static_v1')
ACTUAL=Path('/tmp/wsp-20a6-literature-recovery/act40_capture_plan_v1/bound_inputs/actual_job.json')

def pin(p):
    b=p.read_bytes()
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def write(p,b):
    with p.open('xb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    if p.read_bytes()!=b:raise RuntimeError('WRITE_READBACK')

def dump(p,x):
    write(p,(json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode())

def archive(p,files):
    with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n,f in sorted(files.items()):z.writestr(n,f.read_bytes())
    with p.open('rb') as f:os.fsync(f.fileno())
    with zipfile.ZipFile(p) as z:
        if z.testzip() is not None or set(z.namelist())!=set(files):raise RuntimeError('ZIP_CRC_DIRECTORY')
        for n,f in files.items():
            if z.read(n)!=f.read_bytes():raise RuntimeError('ZIP_MEMBER')
    return pin(p)

def main():
    start=time.monotonic()
    wrapper_name='3cc984bce6b81906810ff84bfdd33d4e8b756b7dbb750b49c5d754cf80fb2325.json'
    wrapper=json.loads((ROOT/wrapper_name).read_bytes())
    if pin(ROOT/wrapper_name)['sha256']!=wrapper_name[:-5]:raise RuntimeError('WRAPPER_PIN')
    original_name=Path(wrapper['original_config']).name
    if pin(ROOT/original_name)['sha256']!=wrapper['original_config_sha256']:raise RuntimeError('ORIGINAL_CONFIG_PIN')
    job=json.loads(ACTUAL.read_bytes())
    if pin(ACTUAL)['sha256']!='6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5':raise RuntimeError('ACTUAL_JOB_PIN')
    if {'path':wrapper['original_config'],'sha256':wrapper['original_config_sha256']} not in job['retained_registration_configs']:raise RuntimeError('RETAINED_CONFIG_REFERENCE')
    sources={}
    for n,h in wrapper['guard_files_sha256'].items():
        p=ROOT/n
        if pin(p)['sha256']!=h:raise RuntimeError('GUARD_SOURCE_PIN:'+n)
        sources[n]={**pin(p),'authority':'OBSERVED_WRAPPER_GUARD_FILES_SHA256','source_review_scope':'Main guard fully read; dependencies byte-bound, not an independent execution audit'}
    for n in ('resident_rewards.py','financial_value_train.py'):
        p=ROOT/n
        if pin(p)['sha256']!=job['runtime_sha256']['learn/laya_cell/'+n]:raise RuntimeError('ECONOMIC_SOURCE_PIN:'+n)
        sources[n]={**pin(p),'authority':'ORIGINAL_ACT08082_JOB_RUNTIME_SHA256','source_review_scope':'Complete static source read, not execution/data availability verification'}
    dump(ROOT/'SOURCE_BINDING.json',{'schema':'hepta.act40.resource-economic-static-binding.v1','sources':sources,
        'wrapper':pin(ROOT/wrapper_name),'original_config':pin(ROOT/original_name),'ACT08082_job':pin(ACTUAL),
        'retained_config_reference_only_not_historical_launch_proof':True,
        'prior_static_review':pin(OLD/'REVIEW_ZH.md'),'document':pin(ROOT/'RESOURCE_AND_ECONOMIC_CONTRACT_ZH.md')})
    result={'schema':'hepta.act40.resource-economic-static-result.v1',
        'status':'DEPLOYED_GUARD_LOCATED_PROXY_TARGET_IDENTIFIED_ECONOMIC_COUNTERFACTUAL_NOT_IDENTIFIED_FROM_ACT40',
        'observed_guard_release':'5662989b3ad20f9f05f3d9aa5995286d64c4b416a55ebb3638fcf772e52b3743',
        'original_ACT_job_release':'08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223',
        'ACT08082_guard_directory_lookup':'FILE_NOT_FOUND_RECORDED',
        'heavy_gate_roles':['trainer','evaluator','value-predictor','owner-advisory'],
        'CLI_roles':['trainer','evaluator'],'heavy_worker_host_minimum_bytes':8589934592,
        'light_registration_is_worker_permission':False,'historical_ACT40_capture_role_established':False,
        'fresh_execution_admission_performed':False,'unit_disk_config_is_process_memory_identity':False,
        'economic_target_modes_proposed':['ParentCorrectnessProxy','InformationAcquisitionValue','BehaviorBoundExecutionValue'],
        'actual_ACT40_identifies':'Finite observed frozen-parent correctness and explicitly declared proxy loss table',
        'economic_ESCALATE_cost_answer_continuation_observed_in_ACT40':False,
        'financial_reward_path_source_exists':True,'current_financial_reward_availability_queried':False,
        'new_science_or_capture_or_service_mutation':False,
        'new_source_profile_or_role_implemented':False,
        'metadata_packager_cost':{'CPU_seconds_through_snapshot':resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,
           'wall_seconds_through_snapshot':time.monotonic()-start,'scope':'This packager through snapshot only; remote source reads/static review/final archives not measured here'}}
    dump(ROOT/'STATIC_RESULT.json',result)
    safe=ROOT/'safe_publication';safe.mkdir()
    for n in ('RESOURCE_AND_ECONOMIC_CONTRACT_ZH.md','SOURCE_BINDING.json','STATIC_RESULT.json','package_static_contract.py',*sources):
        write(safe/n,(ROOT/n).read_bytes())
    safe_files={p.name:p for p in safe.iterdir() if p.is_file()}
    dump(safe/'MANIFEST.json',{n:pin(p) for n,p in sorted(safe_files.items())});safe_files['MANIFEST.json']=safe/'MANIFEST.json'
    write(ROOT/'ACTUAL_JOB.private.json',ACTUAL.read_bytes())
    full={str(p.relative_to(ROOT)):p for p in ROOT.rglob('*') if p.is_file() and p.suffix!='.zip'}
    dump(ROOT/'COMPLETE_MANIFEST.json',{n:pin(p) for n,p in sorted(full.items())});full['COMPLETE_MANIFEST.json']=ROOT/'COMPLETE_MANIFEST.json'
    out={'complete':archive(ROOT/'ACT40_ResourceEconomicContract_COMPLETE_PRIVATE_v1.zip',full),
        'safe':archive(ROOT/'ACT40_ResourceEconomicContract_SAFE_v1.zip',safe_files),
        'document':pin(ROOT/'RESOURCE_AND_ECONOMIC_CONTRACT_ZH.md'),'result':pin(ROOT/'STATIC_RESULT.json')}
    dump(ROOT/'ARCHIVE_BINDING.json',out);print(json.dumps(out,sort_keys=True))

if __name__=='__main__':main()
