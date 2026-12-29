"""Root source/normal/input review without importing any scientific candidate."""
from pathlib import Path
import ast
import hashlib
import json

B=Path(__file__).resolve().parents[1];P=B/'ndu_text_block_owner_v2_runner';O=Path(__file__).resolve().parent
checks=0
def check(v,label):
 global checks
 if not v:raise ValueError(label)
 checks+=1
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(p):return json.loads(p.read_bytes())
def payload(p):
 d=read(p);return d.get('structuredContent') or json.loads(next(x['text'] for x in d['content'] if x['type']=='text'))
h=read(P/'FINAL_HANDOFF.json');packet=read(P/'SOURCE_PACKET.json')
check(pin((P/'SOURCE_PACKET.json').read_bytes())=={'bytes':848397,'sha256':'93cb07cfd5542ce8886b59e552450d301752c90e9ccc1ec639a3e04f9a911947'},'canonical source packet')
for scope,mf in [('source','SOURCE_MANIFEST.json'),('execution','EXECUTOR_MANIFEST.json')]:
 files=packet['source_files' if scope=='source' else 'executor_files']
 for name,body in files.items():check((P/scope/name).read_bytes()==body.encode(),'packet original '+scope+'/'+name)
 d=read(P/scope/mf)
 for name,ref in d['files'].items():check(pin((P/scope/name).read_bytes())==ref,'manifest '+scope+'/'+name)
for name,ref in h['complete_host_source_files'].items():check(pin((P/name).read_bytes())==ref,'complete source '+name)
for name,ref in h['all_auxiliary_files'].items():check(pin(Path(ref['path']).read_bytes())=={k:ref[k] for k in ('bytes','sha256')},'auxiliary '+name)
report=read(P/'normal_static/STATIC_REPORT.json')
check(report['passed'] and report['AST_count']==53,'actual AST-only report')
check(report['candidate_imports']==report['LP_calls']==report['native_calls']==report['scientific_calls']==report['target_body_reads']==0,'source preparation scope')
check(report['source_files']==h['complete_host_source_files'],'68 actual host source identities')
status=payload(O/'STATUS.tool.json');logs=payload(O/'LOGS.tool.json');info=payload(O/'SOURCE_PACKET.tool.json')
check(info['size']==848397 and info['sha256']=='93cb07cfd5542ce8886b59e552450d301752c90e9ccc1ec639a3e04f9a911947','remote whole source packet identity')
check(status['job_id']==logs['job_id']==h['static']['normal_job']=='1a2b60b39cd-d253-3a62d','same source-only normal')
check(status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'],'complete source-only normal')
for name,count in [('stdout',320),('stderr',0)]:
 d=logs[name];raw=bytes.fromhex(d['bytes_hex'])
 check(d['offset']==0 and d['next_offset']==d['size']==len(raw)==count and d['eof'],'source-only complete '+name)
 check(status['log_bytes'][name]=={'seen':count,'stored':count} and status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None,'source-only durable '+name)
peer=read(B/'runtime_hia_text_block_review_v2/HANDOFF.json')
check(peer['status']=='NO_BLOCKER_WITHIN_REVIEWED_SOURCE_SCOPE' and not peer['blocking_findings'],'independent source review')
check(peer['science_manifest_sha256']==h['source_manifest']['sha256'] and peer['executor_manifest_sha256']==h['executor_manifest']['sha256'],'peer bound frozen sources')
for name,ref in peer['files'].items():check(pin((B/'runtime_hia_text_block_review_v2'/name).read_bytes())==ref,'peer original '+name)
protocol=read(P/'source/PROTOCOL.json');expected=protocol['named_calls']
check(sum(expected.values())==1208,'complete declared named-call matrix')
literal_labels=set()
for folder in ['source/research','source/original_t']:
 for file in (P/folder).glob('*.py'):
  tree=ast.parse(file.read_bytes())
  for node in ast.walk(tree):
   if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr=='call' and isinstance(node.func.value,ast.Name) and node.func.value.id=='meter' and node.args and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str):literal_labels.add(node.args[0].value)
check(literal_labels<=set(expected),'every literal scientific meter operation registered')
check(expected['target_descriptor_read']==2 and expected['target_payload_read']==8 and expected['bounded_T_LP']==2,'fixed target and training counts')
check(expected['codec_serialize']==96 and expected['actual_joint_hard_score']==24 and expected['fresh_T_native_C0']==8,'fixed actual hard outputs and native forwards')
check(protocol['resources']['normal_seconds']==300 and protocol['resources']['science_seconds']==180 and protocol['resources']['child_wait_seconds']==240,'unchanged finite resource bounds')
prepared=B/'root_T_input_preparation_v1'
for name,count,original in [('INSTALL_RECEIPT.original.json',16,144835),('TARGET_INSTALL_RECEIPT.original.json',10,158616)]:
 d=read(prepared/name);check(d['complete'] and len(d['files'])==count and d['original_bytes']==original,'actual prepared inputs '+name)
 for f in d['files']:check(f['outcome']=='created' and f['full_readback_equal'],'create-only input '+f['path'])
check(read(prepared/'TARGET_INSTALL_RECEIPT.original.json')['upstream_operator_source_descriptor_reads']==2 and read(prepared/'TARGET_INSTALL_RECEIPT.original.json')['upstream_operator_source_payload_reads']==8,'operator target I/O disclosed')
out={'schema':'ndu.root-T-v2-source-review.v1','passed':True,'checks':checks,
 'source_manifest_sha256':h['source_manifest']['sha256'],'executor_manifest_sha256':h['executor_manifest']['sha256'],
 'source_packet':pin((P/'SOURCE_PACKET.json').read_bytes()),'complete_source_files':68,'literal_operations_checked':sorted(literal_labels),
 'actual_source_only_normal':status['job_id'],'source_only_AST_files':53,'scientific_calls':0,
 'public_original_inputs':16,'operator_prepared_target_files':10,'operator_source_descriptor_reads':2,'operator_source_payload_reads':8,
 'next_scientific_target_reads_are_separate':True,'actual_scientific_execution_not_yet_started':True,
 'reviewed_method':{'same_capacity_Direct_control':True,'shared10_states_and_Direct2_states':True,
  'two_bounded_LP_proposals':True,'actual_joint_output_gate_required':True,'old829287words_immutable':True,
  'candidate_phase_reuses_this_run_fixed_physics_head':True,'normative_single_path_fee_not_hardware_calibration':True,
  'offline_enumeration_not_single_path_execution':True,'NDU_gradient_or_HJB_optimum_claimed':False},
 'target_scope_note':'Original descriptor exposes text supervision and target-derived trace metadata after initial seal; generator and LP do not consume nontext trace; full six other payloads only after final seal.',
 'remaining_before_science':['final original operator ledger and cohort SHA','source publication and readback','actual publication control'],
 'no_holdout_or_foundation_model_completion_claimed':True}
(O/'ROOT_REVIEW.json').write_text(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k not in ('literal_operations_checked','reviewed_method')},ensure_ascii=False,sort_keys=True))
