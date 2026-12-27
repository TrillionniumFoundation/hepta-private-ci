"""Create the small source-only packet and handoff, without candidate imports."""
import base64
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pin(path):
    data = path.read_bytes()
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def create(name,value):
    data = (json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
    with (ROOT/name).open('xb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    assert (ROOT/name).read_bytes()==data
    return pin(ROOT/name)


assert not (ROOT/'actual_v1').exists()
mf = json.loads((ROOT/'SOURCE_MANIFEST.json').read_bytes())
for item in mf['members']:
    assert pin(ROOT/'source'/item['name']) == {k:item[k] for k in ('bytes','sha256')}
assert len(mf['members'])==13
names = sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file())
assert not set(names)&{'FILE_INDEX.json','SOURCE_PACKET.json','HANDOFF.json'}
members=[]
for name in names:
    path=ROOT/name
    assert not path.is_symlink()
    members.append(dict(name=name,**pin(path)))
index=create('FILE_INDEX.json',{'schema':'ndu.full-pullback.source-index.v1',
    'members':members,'count':len(members),'raw_bytes':sum(v['bytes'] for v in members),
    'excludes_self_packet_and_handoff':True,'candidate_runs':0})
payload=[]
for name in names+['FILE_INDEX.json']:
    path=ROOT/name;data=path.read_bytes()
    payload.append(dict(name=name,**pin(path),encoding='base64',
                        content=base64.b64encode(data).decode('ascii')))
packet=create('SOURCE_PACKET.json',{'schema':'ndu.full-pullback.source-packet.v1',
    'source_manifest':pin(ROOT/'SOURCE_MANIFEST.json'),
    'protocol':pin(ROOT/'PROTOCOL.json'),'members':payload,
    'source_only':True,'candidate_imports':0,'candidate_calls':0})
for item in json.loads((ROOT/'SOURCE_PACKET.json').read_bytes())['members']:
    original=(ROOT/item['name']).read_bytes();restored=base64.b64decode(item['content'],validate=True)
    assert original==restored and len(restored)==item['bytes']
    assert hashlib.sha256(restored).hexdigest()==item['sha256']
protocol=json.loads((ROOT/'PROTOCOL.json').read_bytes())
handoff={
 'schema':'ndu.full-pullback.handoff.v1',
 'status':'SOURCE_FROZEN_PURE_QUALIFICATION_PENDING_ROOT',
 'root':str(ROOT),'root_is_sole_scientific_launcher':True,
 'source_manifest':dict(name='SOURCE_MANIFEST.json',**pin(ROOT/'SOURCE_MANIFEST.json')),
 'protocol':dict(name='PROTOCOL.json',**pin(ROOT/'PROTOCOL.json')),
 'source_packet':dict(name='SOURCE_PACKET.json',**packet),
 'file_index':dict(name='FILE_INDEX.json',**index),
 'key_documents':{name:pin(ROOT/name) for name in (
     'THEORY_ZH.md','INTERFACE_AND_REPAIR_ZH.md','SOURCE_AUDIT_ZH.md',
     'RESOURCE_AND_PORTABILITY_ZH.md','SOURCE_PINS.json',
     'VECTOR_DEPENDENCY_MANIFEST.json','STATIC_REPORT.json','STATIC_EXECUTION.tool.json')},
 'source_members':13,'source_bytes':128389,'AST_compile_only_passed':13,
 'actual_candidate_imports':0,'actual_candidate_calls':0,'actual_runs':0,
 'entry':'source/run_once.py','child_entry':'source/experiment.py',
 'portable_root_example':'/dev/shm/ndu_full_ndu_pullback_29c21622_v1',
 'portable_argv_example':['python','-I','-B',
     '/dev/shm/ndu_full_ndu_pullback_29c21622_v1/source/run_once.py',
     '/dev/shm/ndu_full_ndu_pullback_29c21622_v1'],
 'copy_complete_packet_before_run':True,'tmpfs_requires_immediate_durable_postrun_export':True,
 'future_output':['actual_v1/REQUEST.json','actual_v1/START.original.json',
     'actual_v1/STATUS.original.json','actual_v1/STDOUT.original','actual_v1/STDERR.original',
     'actual_v1/SOURCE_BEFORE.json','actual_v1/SOURCE_AFTER.json','actual_v1/SOURCE_ORIGINALS/',
     'actual_v1/returns/','ACTUAL.original.zip','ARCHIVE_REPORT.json','ACTUAL_RECEIPT.json'],
 'fixed_matrix':{'semantic_groups':protocol['semantic_cases'],'named_requests':89,
     'named_returns':80,'expected_rejections':9,'inner_returns':protocol['expected_inner_returns'],
     'FD_comparisons':22,'perturbed_primal_evaluations':44},
 'limits':protocol['limits'],
 'resource_qualifications':{
     'raw_JSON_cap_bytes':134217728,'two_streams_combined_file_cap_bytes':33554432,
     'source_original_copy_bytes':128389,'ZIP_independent_byte_hard_cap':None,
     'disk_gate_is_not_a_usage_quota':True,'CPU_limits_are_per_process':True,
     'pure_runtime_standard_library_only':True,'actual_completion_not_guaranteed':True},
 'implementation':{
     'negative_risk_original_sign':True,'two_atom_full_nine_input_reverse':True,
     'raw_normalized_weight_CE_and_shared_value_policy_paths':True,
     'fixed_support_fee_after_inverse_and_recursive_context_explicit':True,
     'MM4_live_vector_source_implemented_but_unqualified':True,
     'current_live_vector_blocks':34,'current_live_vector_parameter_words':845542,
     'conditional_proposal_port_updates_original_new11_blocks_only':True,
     'old_base23_held_fixed_in_that_port':True,
     'hard_codec_gradient_or_foundation_model_training_claimed':False},
 'preserved_prefreeze_failures':[
     {'root':'pre_freeze_resource_r0','scope':'unexecuted parent/child CPU hard-limit inheritance defect; corrected before freeze'},
     {'root':'pre_freeze_document_io_r0','scope':'actual ENOSPC partial unfrozen theory; original partial retained and final section restored from prior full read'}],
 'old_scientific_source_or_Git_mutated':False,
 'final_peer':'runtime_hia reviewing this exact SOURCE_MANIFEST; no claim of completed formal receipt until delivered',
 'complete_package_files':names+['FILE_INDEX.json','SOURCE_PACKET.json','HANDOFF.json']}
h=create('HANDOFF.json',handoff)
print(json.dumps({'handoff':h,'source_manifest':pin(ROOT/'SOURCE_MANIFEST.json'),
    'packet':packet,'packet_members':len(payload),'package_files':len(handoff['complete_package_files']),
    'candidate_imports':0,'candidate_calls':0},sort_keys=True))
