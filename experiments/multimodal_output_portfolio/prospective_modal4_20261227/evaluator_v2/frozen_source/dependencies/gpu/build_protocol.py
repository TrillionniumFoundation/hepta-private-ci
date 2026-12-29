"""Assemble source only; never import the candidate or contact a runtime."""
import ast
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/29c21622cfa1/runtime_hia_colab_encoder_execution_v1')
OUT = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()
canonical = lambda v: json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
old = (BASE/'source_metadata/colab_private_owned_encoder.py.original').read_text()
assert sha(old.encode()) == 'fa49986624c5ebe344a9c3cdfacd53f25f114b78e217dde774221e7cdf171276'
tree = ast.parse(old)
functions = {x.name: ast.get_source_segment(old,x) for x in tree.body if isinstance(x,(ast.FunctionDef,ast.ClassDef))}
names = ['PrivateInputError','require','canonical','digest','unique_json','regular_bytes','declaration',
         'pack_declared','plan_contract','snapshot','router_contract','router_contract_matches','create_file',
         'identity','contract','prepare_remote','stage_before_child','verify_inputs','stage_after_child',
         'attestation','owned_hash_file']
text = '"""Explicit new owned T4 input/assets/execution contract. Old protocols remain separate."""\n'
text += 'import hashlib,io,json,os,re,stat,zipfile\nfrom pathlib import Path\n'
bind = json.loads((BASE/'provenance/OWNED_BIND.original.json').read_bytes())
owner = {'account':'qiqian','provision_key':bind['key'],'profile_fingerprint':bind['profile_hash'],
         **{k:bind[k] for k in ('endpoint','kernel_id','client_session_id','session_name','profile_path')}}
assets = json.loads((BASE/'metadata/MODEL_ASSET_CONTRACT.json').read_bytes())
recipe = {'schema':'hepta.owned-gpu-assets.v1','files':assets['model']['assets'],
          'maximum_asset_bytes':2<<30,'total_bytes':1525810627,'retries':0}
prep = (OUT/'protocol/gpu_prepare.py').read_bytes()
boot = (OUT/'protocol/gpu_science_bootstrap.py').read_bytes()
original_python = json.loads((BASE/'provenance/GPU_ENVIRONMENT.original.json').read_bytes())['python']
python_identity = {'executable':original_python['executable'],
                   **original_python['resolved_binary'], 'version':'3.13.18'}
contract = {'schema':'hepta-colab-resource-owned-existing-gpu-v1',
            'name':'private-owned-t4-encoder-1560-assets2g-results128m-v1',
            'limits':{'max_wall_seconds':1560,'max_artifact_bytes':128<<20,'max_output_bytes':8<<20,
                      'max_work_file_bytes':128<<20,'max_preparation_asset_bytes':2<<30},
            'existing_base_profile_sha256':owner['profile_fingerprint'],'existing_runtime':owner}
contract['sha256']=sha(canonical(contract))
prep_contract = {'schema':'hepta-owned-gpu-preparation-contract-v1',
    'python_identity':python_identity,
    'recipe_sha256':sha(canonical(recipe)+b'\n'),'source':{'bytes':len(prep),'sha256':sha(prep)},
    'task_wall_seconds':1560,'preparation_wall_seconds':900,'scientific_wall_seconds':600,
    'reap_and_publication_seconds':60,'preparation_CPU':[240,250],'preparation_AS':1<<30,
    'preparation_FSIZE':2<<30,'preparation_NOFILE':64,'preparation_affinity':1,'preparation_nice':15,
    'initial_payload_attempts':15,'maximum_HTTP_requests_including_redirects':90,
    'complete_download_body_bytes':1525810627,'foundation_forward_calls_in_preparation':0,
    'existing_dedicated_runtime':owner,'no_runtime_allocation_or_restart':True}
values = {'SCHEMA':'hepta-colab-private-inputs-owned-gpu-v1','TASK_ID':'ndu-prospective-seven-gpu-29c21622-v1',
    'TASK_WALL_SECONDS':1560,'MAX_FILES':32,'MAX_FILE':4<<20,'MAX_TOTAL':8<<20,'MAX_BUNDLE':9<<20,
    'ATTESTATION':'hepta-input-attestation.json','RESOURCE_ATTESTATION':'hepta-process-resources.json',
    'OWNED_RUNTIME':owner,'GPU_RESOURCE_CONTRACT':contract,'PREPARATION_RECIPE':recipe,
    'PREPARATION_CONTRACT':prep_contract,'PREPARATION_SOURCE':prep.decode(),
    'PREPARATION_ARTIFACTS':['GPU_PREPARATION.json','GPU_ASSET_INVENTORY.json'],
    'SCIENCE_SOURCE_SHA256':sha(boot),
    'PROCESS_PROFILE':{'name':'private-owned-t4-process-v1','wall_seconds':600,'cpu_soft_seconds':550,
       'cpu_hard_seconds':560,'address_space':'inherited-unchanged','file_bytes':128<<20,
       'rss_monitor_bytes':8<<30,'nofile':128,'nice':15,'affinity_count':1,'cgroup_enforced':False,
       'gpu_allocator_fraction':0.75,'hard_gpu_memory_limit_claimed':False},
    'OWNED_INPUT_NAMES':frozenset(['SCIENCE_SOURCES.json','GPU_BINDING.json','GPU_INPUT_MANIFEST.json',
       'SOURCE_PUBLIC_MANIFEST.json']+['observed_%02d_%d.bin'%(i,m) for i in range(7) for m in range(4)])}
for key,value in values.items(): text += key+' = '+repr(value)+'\n'
for name in names:
    body=functions[name].replace('private-inputs-owned-encoder-v1','private-inputs-owned-gpu-v1')
    body=body.replace('private-input-attestation-owned-encoder-v1','private-input-attestation-owned-gpu-v1')
    if name=='contract':
        body=body.replace("    value = payload['private_inputs']","    gpu_payload_resources(payload)\n    require(set(payload['artifacts']) == {ATTESTATION,RESOURCE_ATTESTATION,*PREPARATION_ARTIFACTS,'GPU_ENCODER.original.zip','GPU_ENCODER_RECEIPT.json','GPU_SOURCE_AFTER.json'}, 'GPU_EXACT_COMPLETE_ARTIFACT_SET')\n    value = payload['private_inputs']",1)
    text+='\n\n'+body+'\n'
text+='\n'+(OUT/'protocol/gpu_protocol_extra.py').read_text()+'\n'
ast.parse(text)
(OUT/'adapter_overlay/colab_private_owned_gpu.py').write_text(text)
(OUT/'GPU_RESOURCE_CONTRACT.json').write_bytes(canonical(contract)+b'\n')
print(json.dumps({'source_bytes':len(text.encode()),'source_sha256':sha(text.encode()),'candidate_imported':False}))
