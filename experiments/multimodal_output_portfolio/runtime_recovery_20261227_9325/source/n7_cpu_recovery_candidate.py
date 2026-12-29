"""Admit the separately versioned CPU runtime in an isolated read-only reader."""
from pathlib import Path
import json
import subprocess
import sys
from pp_io import parse,read,pin,file_pin,save,external,source,canonical


def admit_recovery(binding, *, source_root, output, expected_lock):
    root=Path(source_root)
    output=Path(output)
    port=parse(read(root/'CPU_RECOVERY_ADMISSION_PORT.json',1<<20))
    if port['schema']!='ndu.n7.cpu-runtime-recovery-port.v1' or port['frozen'] is not True:
        raise ValueError('Explicit frozen recovered-runtime consumer port')
    declared_binding=external(port['actual_complete_CPU28_binding'],2<<20)
    if parse(declared_binding)!=binding:
        raise ValueError('Actual recovered CPU binding must equal the whole source-frozen original')
    new_source=root/'dependencies/cpu_recovery'
    files=source(new_source,port['source_manifest_sha256'])
    if files!=port['files']:
        raise ValueError('Complete recovered CPU source identity')
    profile_raw=read(new_source/'RECOVERY_PROFILE.json',1<<20)
    profile=parse(profile_raw)
    from n7_encoder_lock import actual_lock
    old_port=parse(read(root/'CPU_ADMISSION_PORT.json',1<<20))
    old_lock,old_proof=actual_lock(expected_lock,port=old_port,source_root=root)
    if (profile['original_source_manifest_sha256']!=old_port['source_manifest_sha256']
            or profile['original_preselection_lock']!=expected_lock
            or profile['selection_already_fixed_before_runtime_recovery'] is not True
            or profile['fixed_scientific_method_changed'] is not False):
        raise ValueError('Original plan lock and explicit runtime-only successor')
    actual_binding=dict(binding,reader_source_root=str(new_source))
    invocation_pin=save(output.parent/'CPU_RECOVERY_READER_BINDING.json',actual_binding)
    command=[sys.executable,'-I','-B','-c',
        "import sys,json;sys.path.insert(0,sys.argv[1]);from admit_encoder import admit_encoder;print(json.dumps(admit_encoder(json.load(sys.stdin),sys.argv[2]),sort_keys=True,separators=(',',':')))",
        str(new_source),str(output)]
    request_pin=save(output.parent/'CPU_RECOVERY_READER_REQUEST.json',{'argv':command,
        'input_binding':invocation_pin,'timeout_seconds':600,'model_and_encoder_calls':0,
        'reason':'Separate module namespace preserves original preselection-lock reader'})
    result=subprocess.run(command,input=canonical(actual_binding),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          timeout=600,check=False)
    from pp_io import write
    stdout_pin=write(output.parent/'CPU_RECOVERY_READER_STDOUT.original',result.stdout)
    stderr_pin=write(output.parent/'CPU_RECOVERY_READER_STDERR.original',result.stderr)
    if result.returncode!=0 or result.stderr or len(result.stdout)>8<<20:
        raise ValueError('Complete isolated recovered CPU consumer must succeed')
    returned=parse(result.stdout)
    if (returned['schema']!='ndu.modal4.cpu-encoder-admission.v1' or returned['passed'] is not True
            or returned['source_manifest_sha256']!=port['source_manifest_sha256']
            or returned['backend']!='desktop-cpu-f32' or returned['new_scientific_calls']!=0
            or returned['target_release_authorized'] is not False):
        raise ValueError('Actual complete recovered CPU execution, not a metadata-only substitute')
    new_lock=parse(external(returned['encoder_lock'],2<<20))
    same=('schema','locked','backend','preparation_plan_identity','model_freeze_identity',
          'historical_cpu_runtime_lock','model_api','model_revision','model_assets','processing_contract',
          'seven_video_inputs_included','old_cloud_ledger_unchanged','no_claim_of_CPU_GPU_bitwise_equality')
    if any(new_lock[k]!=old_lock[k] for k in same):
        raise ValueError('Original fixed scientific method and model lock must remain identical')
    if (new_lock['selector_has_not_run'] is not False
            or new_lock['selection_preserved_from_original_plan'] is not True
            or new_lock['original_preselection_lock']!=expected_lock
            or new_lock['runtime_recovery_profile']!=pin(profile_raw)):
        raise ValueError('Postselection runtime qualification may not impersonate preselection')
    allowed={'root','output','python','idempotency_key','CPU_current_metadata_normal'}
    old_plan,new_plan=old_lock['resource_contract'],new_lock['resource_contract']
    if {k:v for k,v in old_plan.items() if k not in allowed}!={k:v for k,v in new_plan.items() if k not in allowed}:
        raise ValueError('Same complete compute and output cardinality contract')
    old_requirement=parse(read(root/'dependencies/cpu/ENVIRONMENT_REQUIREMENT.json',65536))
    new_requirement=parse(read(new_source/'ENVIRONMENT_REQUIREMENT.json',65536))
    old_python,new_python=old_requirement.pop('python'),new_requirement.pop('python')
    if (old_requirement!=new_requirement or {k:old_python[k] for k in ('bytes','sha256')}!=
            {k:new_python[k] for k in ('bytes','sha256')}):
        raise ValueError('Whole exact Python bytes, package versions and eleven transformer sources')
    runtime=returned['runtime_recovery']
    if (runtime['profile']!=pin(profile_raw) or runtime['original_preselection_lock']!=expected_lock
            or runtime['preparation_plan_identity']!=returned['preparation_plan_identity']
            or runtime['fixed_scientific_method_and_cardinality_unchanged'] is not True
            or runtime['runtime_path_and_once_key_are_new'] is not True):
        raise ValueError('Full saved runtime lineage tied to the original frozen cohort')
    if source(new_source,port['source_manifest_sha256'])!=files:
        raise ValueError('Recovered CPU consumer source changed')
    proof=save(output.parent/'CPU_RUNTIME_RECOVERY_BRIDGE.json',{
        'schema':'ndu.n7.cpu-runtime-recovery-bridge.v1','passed':True,
        'original_preselection_lock_admission':old_proof,'successor_lock':returned['encoder_lock'],
        'original_source_manifest_sha256':old_port['source_manifest_sha256'],
        'successor_source_manifest_sha256':port['source_manifest_sha256'],
        'fixed_method_model_resource_and_cardinality_unchanged':True,
        'runtime_path_once_key_and_source_identity_explicitly_different':True,
        'postselection_environment_qualification_not_claimed_preselection':True,
        'reader_request':request_pin,'reader_stdout':stdout_pin,'reader_stderr':stderr_pin,
        'old_original_once_key_replayed':False,'new_scientific_calls':0,
        'original_failure_and_full_environment_recovery':runtime})
    return dict(returned,preselection_encoder_lock_admission=old_proof,
                explicit_runtime_recovery_bridge=proof)

