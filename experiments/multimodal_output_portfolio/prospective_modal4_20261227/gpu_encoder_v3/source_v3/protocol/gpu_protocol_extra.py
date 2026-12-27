"""Source fragment assembled into the independent immutable GPU protocol."""

def validate_bound_profile(profile, declaration):
    require(declaration.get('schema') == SCHEMA, 'GPU_SCHEMA_REQUIRED')
    require(profile.fingerprint == OWNED_RUNTIME['profile_fingerprint']
        and profile.endpoint == OWNED_RUNTIME['endpoint']
        and profile.kernel_id == OWNED_RUNTIME['kernel_id']
        and profile.session_id == OWNED_RUNTIME['client_session_id']
        and profile.session_name == OWNED_RUNTIME['session_name']
        and profile.resource_contract is None
        and (profile.max_wall_seconds, profile.max_artifact_bytes, profile.max_output_bytes)
            == (3600, 128 << 20, 8 << 20), 'EXACT_OWNED_GPU_BASE_PROFILE')

def validate_launcher_context(context, provision_key):
    require(provision_key == OWNED_RUNTIME['provision_key']
        and context['router_binding']['task_id'] == TASK_ID
        and context['process_profile'] == PROCESS_PROFILE
        and context['preparation'] == PREPARATION_CONTRACT,
        'GPU_EXPLICIT_OWNED_PROVISION_BINDING')

def payload_fields(profile, declaration):
    validate_bound_profile(profile, declaration)
    return {'resource_contract': GPU_RESOURCE_CONTRACT, 'max_work_file_bytes': 128 << 20}

def gpu_payload_resources(payload):
    require(payload.get('resource_contract') == GPU_RESOURCE_CONTRACT
        and payload.get('max_work_file_bytes') == 128 << 20
        and payload.get('wall_seconds') == 1560
        and payload.get('max_artifact_bytes') == 128 << 20
        and payload.get('max_output_bytes') == 8 << 20
        and payload.get('endpoint') == OWNED_RUNTIME['endpoint']
        and payload.get('kernel_id') == OWNED_RUNTIME['kernel_id']
        and payload.get('session_id') == OWNED_RUNTIME['client_session_id'],
        'GPU_EXPLICIT_OWNED_PAYLOAD_AND_CAPS')
    return GPU_RESOURCE_CONTRACT

def owned_environment_root(task_id):
    require(task_id == TASK_ID, 'ONE_PROSPECTIVE_GPU_TASK')
    return Path('/content/hepta_owned_gpu_encoder_v1') / digest(task_id.encode('ascii'))

def owned_science_environment(environment_root):
    return {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
        'TMPDIR': str(Path(environment_root) / 'tmp'), 'HOME': str(environment_root),
        'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
        'NUMEXPR_NUM_THREADS': '1', 'VECLIB_MAXIMUM_THREADS': '1', 'BLIS_NUM_THREADS': '1',
        'RAYON_NUM_THREADS': '1', 'TOKENIZERS_PARALLELISM': 'false', 'HF_HUB_OFFLINE': '1',
        'TRANSFORMERS_OFFLINE': '1', 'PYTHONDONTWRITEBYTECODE': '1',
        'CUBLAS_WORKSPACE_CONFIG': ':4096:8', 'CUDA_VISIBLE_DEVICES': '0',
        'HEPTA_GPU_MODEL_ROOT': str(Path(environment_root) / 'model')}


def owned_preparation_bootstrap():
    return """import os,resource,runpy,sys
os.umask(0o077)
for kind,soft,hard in ((resource.RLIMIT_CPU,240,250),
 (resource.RLIMIT_AS,1<<30,1<<30),(resource.RLIMIT_FSIZE,2<<30,2<<30),
 (resource.RLIMIT_NOFILE,64,64),(resource.RLIMIT_CORE,0,0)):
 a,b=resource.getrlimit(kind)
 cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
 hard=cap(b,hard);resource.setrlimit(kind,(min(cap(a,soft),hard),hard))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.nice(0)<15:os.nice(15-os.nice(0))
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""


def child_bootstrap(payload, work, inputs):
    # This executes only in the new scientific child. It does not change its
    # authenticated parent kernel's limits or claim a cgroup/aggregate limit.
    resource_path = str(Path(work) / RESOURCE_ATTESTATION)
    profile = payload['private_inputs']['process_profile']
    return '''import os,resource,runpy,sys,json
os.umask(0o077)
p = ''' + repr(profile) + '''
def lower(kind,soft,hard):
    a,b=resource.getrlimit(kind)
    cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
    hard=cap(b,hard); resource.setrlimit(kind,(min(cap(a,soft),hard),hard))
    return list(resource.getrlimit(kind))
limits={"CPU":lower(resource.RLIMIT_CPU,p["cpu_soft_seconds"],p["cpu_hard_seconds"]),
 "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
 "FSIZE":lower(resource.RLIMIT_FSIZE,p["file_bytes"],p["file_bytes"]),
 "NOFILE":lower(resource.RLIMIT_NOFILE,p["nofile"],p["nofile"]),
 "CORE":lower(resource.RLIMIT_CORE,0,0)}
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.nice(0)<p["nice"]: os.nice(p["nice"]-os.nice(0))
for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS",
            "RAYON_NUM_THREADS"):
    os.environ[key]="1"
for key in ("HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE","PYTHONDONTWRITEBYTECODE"):
    os.environ[key]="1"
record={"schema":"hepta-colab-private-process-resource-owned-gpu-v1","profile":p,
 "identity":''' + repr(identity(payload)) + ''',"code_sha256":''' + repr(payload['code_sha256']) + ''',
 "actual_rlimits":limits,"affinity":sorted(os.sched_getaffinity(0)),"nice":os.nice(0),
 "python":sys.version,"python_executable":sys.executable,"pid":os.getpid(),
 "cgroup_enforced":False,"source_imports_before_limits":False,
 "address_space_inherited_unchanged":True,"hard_gpu_memory_limit_claimed":False}
with open(''' + repr(resource_path) + ''',"x") as f:
    json.dump(record,f,sort_keys=True,separators=(",",":")); f.flush(); os.fsync(f.fileno())
os.environ["HEPTA_PRIVATE_INPUT_ROOT"]=''' + repr(str(inputs)) + '''
os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]=''' + repr(str(Path(work) / ATTESTATION)) + '''
sys.argv=[sys.argv[1]]
runpy.run_path(sys.argv[0],run_name="__main__")
'''


def verify_resource_receipt(value, payload):
    require(value.get('schema') == 'hepta-colab-private-process-resource-owned-gpu-v1'
            and value.get('profile') == PROCESS_PROFILE and value.get('cgroup_enforced') is False,
            'PRIVATE_RESOURCE_RECEIPT_PROFILE')
    require(value.get('identity') == identity(payload)
            and value.get('code_sha256') == payload['code_sha256'], 'PRIVATE_RESOURCE_RECEIPT_IDENTITY')
    maxima = {'CPU': (550, 560), 'FSIZE': (128 << 20, 128 << 20),
              'NOFILE': (128, 128), 'CORE': (0, 0)}
    for name, bounds in maxima.items():
        observed = value.get('actual_rlimits', {}).get(name)
        require(isinstance(observed, list) and len(observed) == 2
                and all(type(v) is int and 0 <= v <= upper for v, upper in zip(observed, bounds)),
                'PRIVATE_RESOURCE_RECEIPT_LIMIT')
    require(isinstance(value.get('affinity'), list) and len(value['affinity']) == 1
            and type(value['affinity'][0]) is int and value['affinity'][0] >= 0
            and type(value.get('nice')) is int and value['nice'] >= 15,
            'PRIVATE_RESOURCE_RECEIPT_AFFINITY')
    require(value.get("address_space_inherited_unchanged") is True and value.get("hard_gpu_memory_limit_claimed") is False, "GPU_LIMIT_SCOPE")

def validate_python_identity(value):
    # Pure verification of a remote original. Do not resolve a GPU path on ROG.
    require(value == PREPARATION_CONTRACT['python_identity'], 'GPU_PYTHON_IDENTITY')


def validate_owned_preparation(receipt_raw, inventory_raw, payload):
    receipt = unique_json(receipt_raw); inventory = unique_json(inventory_raw)
    expected = [{k:r[k] for k in ('name','bytes','sha256')} for r in PREPARATION_RECIPE['files']]
    require(receipt.get('schema') == 'hepta.owned-gpu-preparation.v1'
        and receipt.get('identity') == identity(payload) and receipt.get('success') is True
        and receipt.get('error') is None and receipt.get('recipe_sha256') == PREPARATION_CONTRACT['recipe_sha256']
        and inventory == {'assets':expected,'complete':True}, 'GPU_COMPLETE_PREPARATION_RECEIPTS')
    detail = receipt['details']
    require(detail.get('assets') == expected and detail.get('model_loads') == 0
        and detail.get('foundation_forwards') == 0 and 15 <= detail.get('http_requests',0) <= 90
        and detail.get('returned_body_bytes') == 1525810627
        and detail.get('environment_root') == str(owned_environment_root(TASK_ID))
        and detail.get('model_root') == str(owned_environment_root(TASK_ID)/'model')
        and detail.get('python_executable') == PREPARATION_CONTRACT['python_identity']['executable'],
        'GPU_PREPARATION_IDENTITY')
    validate_python_identity(detail.get('python_identity'))
    for row in detail['records']:
        raw = row['original_text'].encode('utf8')
        require(len(raw)==row['bytes'] and digest(raw)==row['sha256'], 'GPU_COMPLETE_NETWORK_ORIGINAL')
    return receipt

def prepare_owned_environment(payload, work, inputs, run_phase, check_parent):
    import sys
    value, _stage, _claim = contract(payload)
    require(digest(PREPARATION_SOURCE.encode()) == PREPARATION_CONTRACT['source']['sha256'], 'GPU_PREPARER_PIN')
    root = owned_environment_root(TASK_ID)
    for p in (root,*root.parents): require(not p.is_symlink(),'GPU_OWNED_ROOT_SYMLINK')
    root.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    work = Path(work)
    script = work.parent/'provider-prepare.py'; config = work.parent/'provider-preparation-config.json'
    cfg = {'identity':identity(payload),'work':str(work),'environment_root':str(root),
           'binding_path':str(Path(inputs)/'GPU_BINDING.json'),'recipe':PREPARATION_RECIPE,
           'recipe_sha256':PREPARATION_CONTRACT['recipe_sha256'],
           'python_identity':PREPARATION_CONTRACT['python_identity']}
    create_file(script,PREPARATION_SOURCE.encode());create_file(config,canonical(cfg))
    check_parent()
    result = run_phase([sys.executable,'-I','-B','-u','-c',owned_preparation_bootstrap(),str(script),str(config)],
                        900,'provider_preparation',owned_science_environment(root))
    require(result['exit_code']==0 and result['stopped'] is True and result['reason'] is None,'GPU_PREP_NOT_READY')
    receipt_raw=regular_bytes(work/PREPARATION_ARTIFACTS[0],4<<20,owner_private=True)
    inventory_raw=regular_bytes(work/PREPARATION_ARTIFACTS[1],1<<20,owner_private=True)
    receipt=validate_owned_preparation(receipt_raw,inventory_raw,payload)
    binding=unique_json(regular_bytes(Path(inputs)/'GPU_BINDING.json',1<<20))
    for row in PREPARATION_RECIPE['files']:owned_hash_file(root/'model'/row['name'],row,check_parent)
    import importlib.metadata as metadata
    tf=Path(metadata.distribution('transformers').locate_file('transformers'))
    for name,row in binding['environment']['transformers_sources'].items():owned_hash_file(tf/name,row,check_parent)
    (root/'tmp').mkdir(mode=0o700,exist_ok=False)
    verify_inputs(payload,inputs)
    require(regular_bytes(script,256<<10)==PREPARATION_SOURCE.encode(),'GPU_PREPARER_POSTIMAGE')
    return {'python_executable':receipt['details']['python_executable'],'environment_root':str(root),
        'receipt_sha256':digest(receipt_raw),'inventory_sha256':digest(inventory_raw),
        'whole_preparation_closed':True,'all15_assets_and10_sources_whole_postimages':True,
        'fresh_scientific_child_required':True,'capacity_reserved':False,
        'foundation_forward_calls_in_preparation':0}

