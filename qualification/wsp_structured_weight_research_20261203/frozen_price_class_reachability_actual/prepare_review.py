"""Pin existing bytes and source only; zero numerical certificate execution."""
import ast
import hashlib
import json
from pathlib import Path
import shutil
import time

start=time.process_time()
root=Path(__file__).parent
def pin(p):
    b=p.read_bytes()
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
inputs={
    'candidate':Path('/tmp/wsp-20a6-literature-recovery/act_training_source_audit_v1/sources/current_candidate.private.json'),
    'adapter':Path('/tmp/wsp-20a6-literature-recovery/act_margin_mechanism_v1/inputs/CURRENT_ADAPTER.safetensors'),
    'v3_source':root/'sources/resident_price_calibration_v3.py',
    'dispatch_source':root/'sources/resident_price_calibration.py',
    'predict_source':Path('/tmp/wsp-20a6-literature-recovery/act_training_source_audit_v1/sources/resident_predict.py'),
    'remote_source_receipt':root/'REMOTE_SOURCE_RECEIPT.json'}
ast.parse((root/'certify.py').read_bytes())
for k,expected in {
    'candidate':'4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9',
    'adapter':'94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0',
    'v3_source':'623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96',
    'dispatch_source':'e4a83db996d36c5079691c6dc273de8097f58264f8b1b6c7f1361f49fa421bf1',
    'predict_source':'5aeaf0649edc3e9064b94e250c52962a6b19cc36518365230ac58135e5bf88c7'
}.items():
    if pin(inputs[k])['sha256']!=expected: raise ValueError('Original input hash: '+k)
p={'schema':'hepta-current-v8-frozen-price-class-reachability-v1',
   'status':'FOR_INDEPENDENT_STATIC_REVIEW_ZERO_EXECUTIONS',
   'output':str(root/'actual_v1'),
   'inputs':{k:{'path':str(v),**pin(v)} for k,v in inputs.items()},
   'sources':{n:pin(root/n) for n in ('certify.py','METHOD_FOR_REVIEW_ZH.md','prepare_review.py')},
   'expected_fixed_counts':{'ideal_class_criteria':7,'coefficient_threshold_pairs':42,
       'float_exclusion_pairs':42,'vertex_replays':7,'existing_training_replays':32,
       'neural_forward':0,'gradient_calls':0,'parameter_edits':0,'fresh_rows':0,'parameter_searches':0},
   'budgets':{'complete_CPU_seconds':5,'complete_wall_seconds':15,
       'CPU_soft_limit':6,'CPU_hard_limit':7,'emergency_wall_alarm_seconds':18,
       'minimum_output_volume_free_bytes':2*1024**3,'receipt_reserve_bytes':1024**2},
   'selection':'All7 classes and vertices, all32 existing training receipts; no selection, alpha search or model edit.',
   'numeric_scope':'Exact stored-dyadic ideal proof and conservative source RN64 bound, plus named local scalar replay; no remote model replay.',
   'original_tmp_ENOSPC_relocation':'/workspace/scratch/20a6b66edb68/research_storage/RELOCATION_COMPLETE.json',
   'new_training_or_forward':False,'new_candidates':0,'production_eligible':False,
   'observed_workspace_free_bytes':shutil.disk_usage(root).free}
target=root/'PROTOCOL_FOR_REVIEW.json'
with target.open('xb') as f: f.write((json.dumps(p,sort_keys=True,indent=2)+'\n').encode())
record={'status':'PREPARED_PINS_ONLY_ZERO_SCIENCE','CPU_seconds':time.process_time()-start,
        'protocol':pin(target),'source_files':p['sources'],'complete_input_pins':p['inputs']}
with (root/'PREPARATION_RECEIPT.json').open('xb') as f: f.write((json.dumps(record,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'status':record['status'],'protocol':record['protocol'],'CPU_seconds':record['CPU_seconds']},sort_keys=True))
