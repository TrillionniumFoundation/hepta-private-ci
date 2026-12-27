# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Freeze byte-only proposal. No native process, RPC, model or numeric solver."""
from pathlib import Path
import ast
import base64
import difflib
import hashlib
import json
import struct

ROOT = Path(__file__).resolve().parent
SOURCE_ROOT = ROOT.parent
WORKSPACE = Path('/workspace/scratch/601614ff46a5')
REMOTE_BASE = '/tmp/wsp0b80-runtime-admission-20261221-v1'
REMOTE_ROOT = REMOTE_BASE + '/rank4_subset1024_wsp601614_v75'
INPUT_SOURCE = WORKSPACE / 'root_wsp_v72/rank4_candidate_v75/actual'
PINS = {
    'BASELINE_RANK4.safetensors':'4b519b1bd8c4939810ddf75eab341f0b9c61fcd990d5723762143db22599b306',
    'CANDIDATE_RANK4.safetensors':'d439ed975b4f114675cc7d206ea80abf697ec631e6f1550525008a8159a547d3',
}


def sha(body):
    return hashlib.sha256(body).hexdigest()


def json_bytes(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()


def create(name, body):
    path = ROOT / name
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open('xb') as f:
        assert f.write(body) == len(body)
    assert path.read_bytes() == body
    return {'path':name,'bytes':len(body),'sha256':sha(body)}


def main():
    sources = {n:(INPUT_SOURCE/n).read_bytes() for n in PINS}
    assert all(len(b)==16364 and sha(b)==PINS[n] for n,b in sources.items())
    before=sources['BASELINE_RANK4.safetensors']; full=sources['CANDIDATE_RANK4.safetensors']
    hsize=struct.unpack('<Q',before[:8])[0]
    assert hsize==664 and before[:672]==full[:672]
    h=json.loads(before[8:672]);name='model.scorer.1.A'
    assert h[name]=={'data_offsets':[264,12552],'dtype':'F32','shape':[4,768]}
    assert before[:936]==full[:936] and before[13224:]==full[13224:]
    assert all(before[936+4*i:940+4*i]!=full[936+4*i:940+4*i] for i in range(3072))
    edits=[]
    subset=bytearray(before)
    for index in range(1024):
        p=936+4*index;old,new=before[p:p+4],full[p:p+4]
        assert all(int.from_bytes(word,'little') & 0x7f800000 != 0x7f800000 for word in (old,new))
        edits.append({'index':index,'expected_hex':old.hex(),'replacement_hex':new.hex()})
        subset[p:p+4]=new
    subset=bytes(subset)
    assert subset[:936]==before[:936] and subset[5032:]==before[5032:] and subset!=full
    request={'path':REMOTE_ROOT+'/inputs/BASELINE_RANK4.safetensors',
             'expected_sha256':PINS['BASELINE_RANK4.safetensors'],'tensor_name':name,'edits':edits}
    old_contracts=(SOURCE_ROOT/'primary/roundtrip_EXISTING_TOOL_CONTRACTS.json').read_bytes()
    assert sha(old_contracts)=='8f5c7e10c2baee0ad3d6caf4482a03daca3146e3a9445119f48788fe021358d7'
    names={'rea_inspect_model','weight_artifact_patch','weight_artifact_restore'}
    contracts=[x for x in json.loads(old_contracts) if x['name'] in names]
    assert len(contracts)==3
    runner=(ROOT/'run_subset_once.py').read_bytes();ast.parse(runner)
    files=[{'path':'run_subset_once.py','bytes':len(runner),'sha256':sha(runner)}]
    files.append(create('inputs/BASELINE_RANK4.safetensors',before))
    files.append(create('inputs/FULL_CANDIDATE_REFERENCE.safetensors',full))
    files.append(create('inputs/EXPECTED_SUBSET1024.safetensors',subset))
    files.append(create('PATCH_REQUEST.json',json_bytes(request)))
    files.append(create('EXPECTED_TOOL_CONTRACTS.json',json_bytes(contracts)))
    runtime={'host':'desktop','executable':'/home/qian-qi/hia-release-closure-2382-runtime-rebuilt-59ae/target/debug/hepta-runtime',
             'bytes':63676760,'sha256':'de1c731ef7999c0ea2e253f6f15318557fe3228cf0c0f84fe33eaa0d89128c92',
             'source_commit_attested':False}
    protocol={
      'schema':'hepta.rank4-partial-native-roundtrip-protocol.v1',
      'status_at_freeze':'SOURCE_ONLY_NOT_DISPATCHED_ROOT_REVIEW_REQUIRED',
      'task_key':'wsp601614-rank4-native-subset1024-v75-v1','remote_root':REMOTE_ROOT,
      'existing_config':{'path':REMOTE_BASE+'/runtime-config.json','bytes':322,
         'sha256':'ecdcd136b0f37e1163053b467cac1ab67b46543f438dc9c0e7bfef5ed62147ac'},
      'existing_state_dir':REMOTE_BASE+'/controller-state','runtime':runtime,'files':files,
      'tensor':{'name':name,'dtype':'F32','shape':[4,768],'elements':3072,'file_offset':936,'byte_length':12288},
      'selected_indices':{'start':0,'stop_exclusive':1024,'count':1024},
      'source_file_bytes':16364,'expected_subset_sha256':sha(subset),
      'baseline_sha256':sha(before),'full_candidate_reference_sha256':sha(full),
      'full_candidate_is_replacement_byte_source_only':True,
      'full3072_transaction_performed':False,'split_cohort_or_limit_bypass':False,
      'baseline_is_existing_expanded_rank4_artifact':True,'rank2_to_rank4_shape_migration':False,
      'restore_target':'complete 16364-byte isolated rank4 baseline with baseline_sha256',
      'native_call_counts':{'rea_inspect_model':1,'weight_artifact_patch':1,'weight_artifact_restore':1},
      'restore_arguments_binding':{'artifact_id':'exact successful and byte-verified PATCH_RECEIPT.artifact_id'},
      'native_patch_request_file':'PATCH_REQUEST.json',
      'quality_qualified':False,'scientific_evaluation_performed':False,
      'rejection_reasons':['UNQUALIFIED_PARTIAL_EDIT','NO_SCIENTIFIC_EVALUATION','NO_NDU_OR_PRODUCTION_QUALIFICATION'],
      'complete_candidate_scientific_result_applies_to_subset':False,
      'server_enforced_quality_gate':False,'refusal_owner':'frozen_agent_client',
      'atomicity_scope':'one immutable native candidate and reverse manifest directory; inverse is a second immutable artifact',
      'live_model_owner_commit':False,'active_pointer_or_user_CAS_created':False,
      'configuration_or_policy_changes':False,'production_adoption':False,
      'scientific_model_calls':0,'training_steps':0,'new_numeric_solver_calls':0,'hia_evaluate_calls':0,
      'automatic_retry':False,'force_signals':False,
      'unknown_rule':'Preserve original intent/reply/state; no replay and no inverse without fully verified patch receipt.',
      'failure_cleanup':'Close own stdin normally; bounded exit observation; never infer artifact absence or restored bytes from an unknown response.',
      'limits':{'ordinary_rpc_reply_seconds':30,'patch_restore_reply_seconds':340,'MCP_line_bytes':2097152,
                'MCP_stdout_bytes':16777216,'normal_close_wait_seconds':20,'control_wall_seconds':900,
                'control_cpu_quota_percent':100,'control_memory_bytes':536870912,'control_nice':15},
      'filesystem_assumptions':'existing owner-private isolated roots; source/config pins checked; no adversarial same-UID directory replacement guarantee',
      'normal_success_does_not_qualify_crash_or_timeout_recovery':True,
      'earlier_runtime_provenance':{'protocol_sha256':'8315c079bb37b2a7d359879af93a4d63045dddbabde2937e4697b0cd5908dd3e',
           'original_tool_contracts_sha256':sha(old_contracts),'original_native_controller':'1a29a2c9c95-d253-583f'},
    }
    protocol_pin=create('PROTOCOL.json',json_bytes(protocol))
    mapping={'schema':'hepta.rank4-byte-only-subset-mapping.v1','baseline_sha256':sha(before),
         'full_candidate_sha256':sha(full),'subset_sha256':sha(subset),
         'full_candidate_changed_A_words':3072,'selected_changed_A_words':1024,
         'selected_byte_range':[936,5032],'subset_changed_bytes':sum(a!=b for a,b in zip(before,subset)),
         'header_unchanged':True,'all_nonselected_bytes_unchanged':True,'whole_file_bytes':16364,
         'source_originals_unchanged':all((INPUT_SOURCE/n).read_bytes()==b for n,b in sources.items()),
         'scientific_evaluation':False,'numeric_solver_calls':0,'model_calls':0,
         'native_parameter_calls_during_preparation':0}
    create('BYTE_MAPPING.json',json_bytes(mapping))
    stage_files=files+[protocol_pin]
    encoded_files={f['path']:base64.b64encode((ROOT/f['path']).read_bytes()).decode() for f in stage_files}
    stage_config={'root':REMOTE_ROOT,'base':REMOTE_BASE,'config':protocol['existing_config'],
                  'files':stage_files,'encoded_files':encoded_files}
    prefix='''"""Create a new child under the unchanged previously admitted isolated root."""
from pathlib import Path
import base64,hashlib,json,os,stat
CONFIG = '''
    suffix='''
def need(value,code):
    if not value:raise ValueError(code)
def sha(b):return hashlib.sha256(b).hexdigest()
base=Path(CONFIG['base']);root=Path(CONFIG['root']);cfgpath=Path(CONFIG['config']['path'])
need(root.parent==base,'ORIGINAL_BASE_CHILD')
for p in (base,cfgpath,*base.parents):need(not p.is_symlink(),'NO_PARENT_SYMLINK')
s=base.stat();need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and s.st_mode&0o777==0o700,'EXISTING_PRIVATE_BASE')
fd=os.open(cfgpath,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(fd,'rb') as f:
    s=os.fstat(f.fileno());need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==322,'ORIGINAL_CONFIG_FILE')
    raw=f.read(323)
need(len(raw)==CONFIG['config']['bytes'] and sha(raw)==CONFIG['config']['sha256'],'ORIGINAL_CONFIG_IDENTITY')
cfg=json.loads(raw);need(str(base) in cfg['controller_workspace_roots'] and cfg['state_dir']==str(base/'controller-state'),'ORIGINAL_CONFIG_SCOPE')
root.mkdir(mode=0o700,exist_ok=False);(root/'inputs').mkdir(mode=0o700,exist_ok=False)
for item in CONFIG['files']:
    name=item['path'];need(not Path(name).is_absolute() and '..' not in Path(name).parts,'RELATIVE_PINNED_NAME')
    body=base64.b64decode(CONFIG['encoded_files'][name],validate=True)
    need(len(body)==item['bytes'] and sha(body)==item['sha256'],'PINNED_STAGE_BYTES')
    target=root/name;fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(body)
        while view:
            n=os.write(fd,view);need(n>0,'COMPLETE_STAGE_WRITE');view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    need(target.read_bytes()==body,'COMPLETE_STAGE_READBACK')
for directory in (root/'inputs',root,base):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
need(cfgpath.read_bytes()==raw,'CONFIG_UNCHANGED_AFTER_STAGE')
print(json.dumps({'schema':'hepta.rank4-subset-source-stage.v1','status':'STAGED_SOURCE_ONLY','root':str(root),'files':CONFIG['files'],
 'native_runtime_started':False,'native_parameter_calls':0,'config_or_old_source_modified':False},sort_keys=True))
'''
    stager=(prefix+repr(stage_config)+suffix).encode();ast.parse(stager)
    stager_pin=create('STAGE_SOURCE_ONLY.py',stager)
    requests={'schema':'hepta.rank4-subset-control-requests.v1','status':'NOT_DISPATCHED_REVIEW_REQUIRED',
      'source_stage':{'host':'desktop','executable':'/usr/bin/python3','args':['-B','-'],
        'stdin_file':str(ROOT/'STAGE_SOURCE_ONLY.py'),'stdin_sha256':stager_pin['sha256'],
        'idempotency_key':'wsp601614-rank4-subset1024-source-stage-v75-v1',
        'timeout_seconds':60,'cpu_quota_percent':100,'memory_max_bytes':268435456,'nice':15},
      'execute':{'host':'desktop','executable':'/usr/bin/python3',
        'args':['-B',REMOTE_ROOT+'/run_subset_once.py','--protocol-sha256',protocol_pin['sha256']],
        'idempotency_key':'wsp601614-rank4-subset1024-native-roundtrip-v75-v1',
        'timeout_seconds':900,'cpu_quota_percent':100,'memory_max_bytes':536870912,'nice':15},
      'stdin_file_is_local_source_to_read_verbatim_not_tool_field':True,
      'restore_is_single_dependent_native_call_in_execute_not_a_second_operator_execute':True}
    create('CONCRETE_REQUESTS.json',json_bytes(requests))
    old=(SOURCE_ROOT/'primary/roundtrip_run_once.py').read_text()
    create('RUNNER_FROM_ORIGINAL.diff',''.join(difflib.unified_diff(old.splitlines(True),runner.decode().splitlines(True),
       fromfile='retained_original/roundtrip_run_once.py',tofile='subset_proposal/run_subset_once.py')).encode())
    freeze={'schema':'hepta.rank4-native-subset-source-freeze.v1','status':'SOURCE_ONLY_NOT_DISPATCHED',
       'protocol':protocol_pin,'stager':stager_pin,'files':stage_files,
       'preparation_source':{'path':'prepare_source_only.py','bytes':len(Path(__file__).read_bytes()),'sha256':sha(Path(__file__).read_bytes())},
       'preparation_checks':['fixed original whole-file hashes','unchanged safetensors header and non-A bytes',
         '1024 unique raw finite F32 words','same-layout complete subset SHA','source originals unchanged','AST parsing only'],
       'scientific_calculations':0,'native_process_launches':0,'parameter_tool_calls':0,'config_writes':0}
    create('SOURCE_FREEZE.json',json_bytes(freeze))
    print(json.dumps({'protocol':protocol_pin,'runner':files[0],'stager':stager_pin,'mapping':mapping},sort_keys=True))


if __name__=='__main__':main()
