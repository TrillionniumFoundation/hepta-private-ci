"""Bind the fixed public cohort to a newly qualified exact-byte CPU runtime."""
from pathlib import Path
import json,sys,os,copy
ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-recovery-93254713-v1')
OLD=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1')
sys.path.insert(0,str(ROOT/'source'))
from gpu_io import canonical,checked,descriptor,need,parse,stable,write
from cpu_environment import source_gate
from cpu_normal import admit_environment_actual,tool
from cpu_lock import policy,validate_lock
from cpu_inputs import inputs

def save(path,raw):
    write(path,raw)
    return {'path':str(path),**descriptor(raw)}

spec=json.load(sys.stdin);source=ROOT/'source';sha=spec['source_manifest_sha256']
before=source_gate(source,sha)
profile=parse(stable(source/'RECOVERY_PROFILE.json',1<<20))
need(profile['selection_already_fixed_before_runtime_recovery'] is True
     and profile['preparation_plan_identity']=='fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8','Original cohort remains fixed')
normal={}
for name,raw in spec['metadata_normal'].items():
    need(name in ('request','start','status','logs'),'Only four full actual normals')
    normal[name]=save(ROOT/'metadata_normals'/('NORMAL_'+name.upper()+'.json'),raw.encode())
need(set(normal)=={'request','start','status','logs'},'Whole actual metadata normal')
names={'result':'RESULT.json','process':'PROCESS.json','environment':'ENVIRONMENT.original.json',
       'source_before':'SOURCE_BEFORE.json','source_after':'SOURCE_AFTER.json'}
originals={n:{'path':str(ROOT/'environment_actual_v1'/filename),
             **descriptor(stable(ROOT/'environment_actual_v1'/filename,2<<20))} for n,filename in names.items()}
job=tool(spec['metadata_normal']['status'].encode())['job_id']
actual={'schema':'ndu.cpu28.environment-actual.v1','source_manifest_sha256':sha,
        'job_id':job,'normal':normal,'originals':originals}
proof=admit_environment_actual(actual,source,sha)
save(ROOT/'ENVIRONMENT_ACTUAL_BINDING.json',canonical(actual))
lock={**policy(source,sha),'environment_actual':actual,'environment_admission':proof}
need(lock['selector_has_not_run'] is False and lock['selection_preserved_from_original_plan'] is True,
     'No false new-preselection claim')
need(lock['original_preselection_lock']==profile['original_preselection_lock'],'Old plan lock retained')
lockraw=canonical(lock);lockpin=save(ROOT/'ENCODER_RUNTIME_LOCK.json',lockraw)
need(validate_lock(lock,source,sha)==proof,'Actual runtime lock independently validates')
oldbindingraw=checked(OLD/'public_inputs/CPU_BINDING.json',
    {'bytes':10383,'sha256':'f16444f8fd6efc0ca713c23907561da88e205cd8f716835724e485eca27709d9'},1<<20)
oldbinding=parse(oldbindingraw)
need(oldbinding['encoder_lock']==profile['original_preselection_lock']
     and oldbinding['preparation_plan_identity']==profile['preparation_plan_identity']
     and oldbinding['execution_authorized'] is True,'Exact previously staged original selection')
public_raw=checked(OLD/'public_inputs/GPU_INPUT_MANIFEST.json',oldbinding['public_manifest'],256<<10)
public=parse(public_raw)
sourcepublic=checked(OLD/'public_inputs/SOURCE_PUBLIC_MANIFEST.json',public['source_public_manifest'],256<<10)
binding=copy.deepcopy(oldbinding)
binding.update(encoder_lock=lockpin,encoder_source_manifest_sha256=sha,
               environment_requirement=descriptor(stable(source/'ENVIRONMENT_REQUIREMENT.json',65536)),
               idempotency_key=lock['resource_contract']['idempotency_key'])
allowed={'encoder_lock','encoder_source_manifest_sha256','environment_requirement','idempotency_key'}
need({k:v for k,v in binding.items() if k not in allowed}==
     {k:v for k,v in oldbinding.items() if k not in allowed},'All selection/method/public input words unchanged')
files={'GPU_INPUT_MANIFEST.json':public_raw,'SOURCE_PUBLIC_MANIFEST.json':sourcepublic,'CPU_BINDING.json':canonical(binding)}
for r in oldbinding['inputs']:
    need(r['name'].startswith('observed/') and '..' not in Path(r['name']).parts,'Observed-only input')
    files[r['name']]=checked(OLD/'public_inputs'/r['name'],r['source'],65536)
need(len(files)==31 and len(oldbinding['inputs'])==28,'Exactly original 28 observations')
publicroot=ROOT/'public_inputs';publicroot.mkdir(mode=0o700,exist_ok=False)
for name,raw in files.items():save(publicroot/name,raw)
inputs(publicroot,binding)
mfraw=stable(source/'SOURCE_MANIFEST.json',1<<20);mf=parse(mfraw)
publication={'schema':'ndu.cpu28.publication.v1','publication_verified':True,
 'source_manifest_sha256':sha,'commit':'sha256:'+sha,'source_publication_kind':'immutable_runtime_source_package',
 'preexecution_GitHub_commit':None,'scientific_execution_started':False,
 'files':{**mf['files'],'SOURCE_MANIFEST.json':descriptor(mfraw)},
 'input_runtime_recovery':{'producer_manifest_sha256':'ce2abc2d1b6a965cf6029eb82c3f794351eb5fc0beca927f2de7a55e98dd3dcf',
                           'original_plan_lock_and_public_observation_bytes_unchanged':True,
                           'actual_encoder_runtime_lock_is_a_separate_version':True},
 'recovery_profile':descriptor(stable(source/'RECOVERY_PROFILE.json',1<<20))}
pubpin=save(ROOT/'ROOT_ACTUAL_PUBLICATION.json',canonical(publication))
bindingpin={'path':str(publicroot/'CPU_BINDING.json'),**descriptor(files['CPU_BINDING.json'])}
need(source_gate(source,sha)==before,'Whole source unchanged throughout staging')
# Read only /proc arguments for this cohort's known entry points; no process is stopped.
duplicates=[]
for p in Path('/proc').iterdir():
    if not p.name.isdecimal() or int(p.name)==os.getpid():continue
    try:parts=(p/'cmdline').read_bytes().split(b'\0')
    except (FileNotFoundError,PermissionError,ProcessLookupError):continue
    own=any(x==str(ROOT/'source').encode() or x==str(OLD/'source').encode() for x in parts)
    entry=any(b'execute_cpu_encoder.py' in x or b'run_cpu_encoder.py' in x for x in parts)
    if own and entry:duplicates.append(int(p.name))
need(duplicates==[],'No concurrent CPU28 task for this fixed cohort')
need(not (ROOT/lock['resource_contract']['output']).exists(),'New scientific output does not yet exist')
result={'schema':'ndu.cpu28.recovered-runtime-public-staging.v1','passed':True,
 'source_manifest_sha256':sha,'binding':bindingpin,'publication':pubpin,'execution_lock':lockpin,
 'original_preselection_lock':profile['original_preselection_lock'],'original_selected_binding':descriptor(oldbindingraw),
 'files':{n:descriptor(b) for n,b in files.items()},'old_public_payloads_byte_identical':28,
 'preparation_plan_identity':profile['preparation_plan_identity'],'private_target_reads':0,'model_calls':0,
 'duplicate_matching_processes':duplicates,'old_failed_once_key_replayed':False}
resultpin=save(ROOT/'PUBLIC_STAGING_RESULT.json',canonical(result))
print(json.dumps({'passed':True,'result':resultpin,'source_manifest_sha256':sha,
                  'publication':pubpin,'binding':bindingpin,'execution_lock':lockpin,
                  'private_target_reads':0,'model_calls':0},sort_keys=True,separators=(',',':')))

