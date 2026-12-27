"""Bind the preselection encoder lock to actual metadata and saved execution.

Only stdlib and original-file readers are used. The lock is an independently
created actual artifact, never the source manifest or an unfilled template.
Its preparation_plan_identity stays null: the plan points to the lock SHA,
so no cyclic identity or postselection rewriting is permitted.
"""
from pathlib import Path
from pp_io import external,parse,read,pin,normal,tool

ENVIRONMENT_SOURCES=(
    '__init__.py','audio_utils.py','models/auto/feature_extraction_auto.py',
    'models/embedding_gemma2/modeling_embedding_gemma2.py',
    'models/embedding_gemma2/processing_embedding_gemma2.py',
    'models/embedding_gemma2/video_processing_embedding_gemma2.py',
    'models/gemma4/feature_extraction_gemma4.py','processing_utils.py',
    'video_processing_utils.py','video_utils.py')
VERSIONS={'torch':'2.14.1+cu130','torchvision':'0.29.1+cu130','transformers':'5.24.1',
    'numpy':'2.4.6','safetensors':'0.8.0','accelerate':'1.16.0','pillow':'13.0.0'}


def actual_lock(descriptor,*,port,source_root):
    root=Path(source_root)/'dependencies/gpu'
    template=parse(read(root/port['encoder_lock_template_member'],1<<20))
    raw=external(descriptor,4<<20);value=parse(raw)
    mutable={'locked','environment_actual','environment_lock'}
    if (set(value)!=set(template) or value['schema']!='ndu.modal4.prospective-gpu-lock.v1'
            or any(value[k]!=template[k] for k in set(template)-mutable)
            or value['locked'] is not True or value['seven_video_inputs_included'] is not False
            or value['preparation_plan_identity'] is not None
            or value['source_manifest_sha256']!=port['source_manifest_sha256']):
        raise ValueError('Actual complete preselection encoder lock, with a one-way plan binding')
    actual=value['environment_actual']
    if type(actual) is not dict or set(actual)!={'normal','cloud_result','artifact'}:
        raise ValueError('Actual environment normal, complete cloud result and original artifact')
    n=actual['normal']
    if type(n) is not dict or set(n)!={'job_id','request','start','status','logs'}:
        raise ValueError('All four original environment normal controls')
    request_template=parse(read(root/port['environment_normal_template_member'],65536))
    normal_proof=normal({k:n[k] for k in ('request','start','status','logs')},
        expected_job=n['job_id'],expected_key=request_template['idempotency_key'])
    # normal() above has already checked the complete original streams.
    # Read their public metadata directly; no GPU decoder import is needed
    # to construct the preselection plan.
    logs=tool(external(n['logs'],16<<20))
    stdout=bytes.fromhex(logs['stdout']['bytes_hex'])
    cloud=parse(external(actual['cloud_result'],1<<20))
    request=normal_proof['request'];argv=[cloud['job_id'] if x is None else x for x in request_template['args']]
    if (request['args']!=argv
            or any(request[k]!=request_template[k] for k in ('host','executable','cwd'))):
        raise ValueError('The actual metadata normal ran only the predeclared same cloud job')
    runtime=value['resource_contract']['existing_runtime']
    if (parse(stdout)!=cloud or cloud['state']!='succeeded' or cloud['submit_attempts']!=1
            or cloud['endpoint']!=runtime['endpoint'] or cloud['kernel_id']!=runtime['kernel_id']
            or cloud['session_id']!=runtime['client_session_id']
            or cloud['code_sha256']!=port['files']['environment_probe.py']['sha256']):
        raise ValueError('Successful original metadata job on the same owned endpoint and source')
    receipt=cloud['cloud_receipt']
    if (receipt['exit_code']!=0 or receipt['cloud_execution_stopped'] is not True
            or receipt['cloud_process_group_alive'] is not False
            or any(receipt[k]!=cloud[k] for k in ('job_id','payload_sha256','endpoint','kernel_id','session_id'))):
        raise ValueError('Actual metadata cloud terminal and same complete execution identity')
    artifact=actual['artifact'];entry=cloud['artifacts']['GPU_ENVIRONMENT_QUALIFICATION.json']
    if {'bytes':entry['size'],'sha256':entry['sha256']}!={k:artifact[k] for k in ('bytes','sha256')}:
        raise ValueError('Actual cloud manifest to whole environment artifact')
    observation=parse(external(artifact,4<<20));env=value['environment_lock']
    if (observation['schema']!='ndu.gpu-encoder.environment-qualification.v1'
            or observation['passed'] is not True or observation['errors']
            or observation['approval']!='observation-only-root-lock-still-required'
            or observation['observed_only'] is not True
            or any(observation[k]!=0 for k in ('model_imports','model_loads','model_weight_bytes_read',
                'target_reads','media_reads','network_calls_from_probe'))
            or observation['python']!=value['raw_and_resolved_python_requirement']
            or observation['python']!=value['preparation_contract']['python_identity']
            or observation['python']['version']!='3.13.18' or observation['versions']!=VERSIONS
            or set(observation['transformers_sources'])!=set(ENVIRONMENT_SOURCES)
            or set(observation['source_originals'])!=set(ENVIRONMENT_SOURCES)):
        raise ValueError('Complete successful metadata qualification without candidate or data execution')
    for name in ENVIRONMENT_SOURCES:
        if pin(observation['source_originals'][name].encode('utf8'))!=observation['transformers_sources'][name]:
            raise ValueError('All ten original Transformer source texts and hashes')
    expected={k:observation[k] for k in ('python','versions','all_distributions','transformers_sources')}
    expected.update(approval='root-frozen-before-model-load',observed_only=False)
    if env!=expected:raise ValueError('Actual observation with only the explicit root approval fields changed')
    return value,{'lock':descriptor,'environment_actual':actual,'complete_normal':normal_proof,
        'ten_original_sources_checked':True,'actual_metadata_only_scope_preserved':True,
        'plan_points_to_lock_and_lock_has_no_reverse_plan_identity':True}


def bind_saved_execution(binding,lock,*,port,source_root):
    root=Path(source_root)/'dependencies/gpu'
    gpu=parse(external(binding['gpu_binding'],1<<20))
    expected_readers={name:port['files']['science/'+name] for name in ('gpu_io.py','gpu_returns.py')}
    if (binding['reader_source_root']!=str(root/'science')
            or binding['reader_sources']!=expected_readers
            or binding['science_sources']!=lock['science_sources']
            or binding['source_manifest_sha256']!=lock['source_manifest_sha256']
            or gpu['encoder_source_manifest_sha256']!=lock['source_manifest_sha256']
            or gpu['environment']!=lock['environment_lock']
            or gpu['model_assets']!=lock['assets'] or gpu['model_revision']!=lock['model_revision']
            or gpu['execution_authorized'] is not True
            or binding['resource_contract']!=lock['resource_contract']
            or binding['process_profile']!=lock['process_profile']
            or binding['preparation_recipe_sha256']!=lock['preparation_contract']['recipe_sha256']):
        raise ValueError('The actual GPU execution used the whole preselection source/environment/assets/resource lock')
    runtime=lock['resource_contract']['existing_runtime']
    if (binding['endpoint']!=runtime['endpoint'] or binding['kernel_id']!=runtime['kernel_id']
            or binding['session_id']!=runtime['client_session_id']):
        raise ValueError('Same predeclared owned runtime, not another encoder environment')
    return {'encoder_lock_matches_saved_execution':True,
        'source_manifest_sha256':lock['source_manifest_sha256'],
        'read_only_dependency_root':str(root/'science'),
        'new_GPU_environment_model_or_scientific_calls':0}
