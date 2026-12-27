"""Verify final operator ledger and complete remote binding without model calls."""
from pathlib import Path
import hashlib
import json
B=Path(__file__).resolve().parents[1]; O=Path(__file__).resolve().parent
P=B/'ndu_text_block_owner_v2_runner'; I=B/'root_T_input_preparation_v1'
def read(p): return json.loads(p.read_bytes())
def identity(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def tool(p):
 d=read(p); assert not d.get('isError'),str(p)
 return d.get('structuredContent') or json.loads(next(x['text'] for x in d['content'] if x['type']=='text'))
binding_raw=(O/'ROOT_COHORT_INPUT_BINDING.json').read_bytes()
ledger_raw=(O/'OPERATOR_PREPARATION_LEDGER.actual.json').read_bytes()
assert identity(binding_raw)=={'bytes':6628,'sha256':'0d6b6d36b904ceea81638020c1ac9389967ba3387abb8f001010625e7ae04aba'}
assert identity(ledger_raw)=={'bytes':6721,'sha256':'163934e91e75ba42327a49f2802ff0f9a31d94f6ede60b84210bc803959d4605'}
binding,ledger=json.loads(binding_raw),json.loads(ledger_raw)
frozen=read(P/'execution/ROOT_COHORT_INPUT_BINDING.template.json')
assert {k:v for k,v in binding.items() if k!='operator_preparation'}=={k:v for k,v in frozen.items() if k!='operator_preparation'}
readback=tool(O/'FINAL_BINDINGS_READ.tool.json')
assert len(readback['files'])==2 and not readback['truncated']
for f in readback['files']:
 assert f['eof'] and identity(f['text'].encode())=={'bytes':f['size'],'sha256':f['sha256']}
 assert (O/Path(f['path']).name).read_bytes()==f['text'].encode()
info=tool(O/'ACTUAL_BINDING_INFO.tool.json')
assert {'bytes':info['size'],'sha256':info['sha256']}==identity(binding_raw)
record=binding['operator_preparation']['record']
assert {k:record[k] for k in ('bytes','sha256')}==identity(ledger_raw)
assert record['path']==readback['files'][1]['path']
assert ledger['target_values_used_for_selection'] is False
assert ledger['cohort_preselected_original_ordinals']==[0,1]
assert ledger['not_new_holdout'] and ledger['all16_previously_exposed_development']
assert ledger['operator_upstream_original_reads']=={'descriptors':2,'payloads':8}
assert ledger['installer_local_validation_reads']==10
assert ledger['subsequent_frozen_science_reads_planned_separately']=={'descriptors':2,'payloads':8}
target_receipt=read(I/'TARGET_INSTALL_RECEIPT.original.json'); public_receipt=read(I/'INSTALL_RECEIPT.original.json')
assert target_receipt==ledger['target_receipt_full_original']
for field,name in [('public_install_receipt','INSTALL_RECEIPT.original.json'),('target_install_receipt','TARGET_INSTALL_RECEIPT.original.json')]:
 assert {k:ledger[field][k] for k in ('bytes','sha256')}==identity((I/name).read_bytes())
for name,ref in ledger['normal_controls'].items():
 assert identity(Path(ref['path']).read_bytes())=={k:ref[k] for k in ('bytes','sha256')}
status,logs=tool(I/'TARGET_INSTALL_STATUS.tool.json'),tool(I/'TARGET_INSTALL_LOGS.tool.json')
assert status['job_id']==logs['job_id']==target_receipt['normal_job_id']=='1a2b60e8c5b-d253-3a6ed'
assert status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable']
for name,size in [('stdout',2416),('stderr',0)]:
 row=logs[name]
 assert row['offset']==0 and row['next_offset']==row['size']==len(bytes.fromhex(row['bytes_hex']))==size and row['eof']
 assert status['log_bytes'][name]=={'seen':size,'stored':size}
 assert status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None
root='/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v2/input/'
public={root+r['path']:r for r in public_receipt['files']}; assert len(public)==16
for group in ['embedding_files','observed_files']:
 for row in binding[group]:
  for ref in row:
   actual=public.pop(ref['path'])
   assert {k:ref[k] for k in ('bytes','sha256')}=={k:actual[k] for k in ('bytes','sha256')}
   assert actual['full_readback_equal'] and actual['outcome']=='created'
assert not public
targets={root+r['path']:r for r in target_receipt['files']}; assert len(targets)==10
for row in binding['target_rows']:
 ref=row['descriptor'];actual=targets[ref['path']]
 assert {k:ref[k] for k in ('bytes','sha256')}=={k:actual[k] for k in ('bytes','sha256')}
assert read(O/'ROOT_REVIEW.json')['passed']
out={'schema':'ndu.root-T-final-binding-review.v1','passed':True,'binding':identity(binding_raw),'operator_ledger':identity(ledger_raw),
 'only_binding_subtree_changed':'operator_preparation','remote_complete_originals_readback_equal':True,
 'installed_original_public_files':16,'installed_original_target_files':10,'upstream_target_descriptor_reads':2,
 'upstream_target_payload_reads':8,'operator_installer_validation_reads':10,'future_scientific_descriptor_and_payload_reads':[2,8],
 'scientific_calls_in_this_review':0,'source_and_executor_remain_frozen':True,
 'remaining_before_science':['source publication and readback','actual publication control'],
 'scope':'Two previously exposed development inputs, no unseen or foundation-model claim.'}
(O/'ROOT_FINAL_BINDING_REVIEW.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,ensure_ascii=False))
