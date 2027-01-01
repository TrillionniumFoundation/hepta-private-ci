"""Validate and copy original completed blocks; no hidden/head forward call."""
from head_common import *
def reuse_complete(root,case,record,out,seal,inputs,counts):
 start=time.process_time();name=case['output_name'];n=case['states'];prefix=name+'/'
 payload={relative:read(root/x['input'],{k:x[k] for k in ('bytes','sha256')}) for relative,x in record['files'].items()}
 row=json.loads(payload[prefix+'HEAD_SUMMARY.json'])
 need(all(row[k]==case[k] for k in ('case_id','output_name','group','split','states','fit','ordinal')),'reused case metadata')
 need(set(row['arms'])==set(ARMS),'all reused candidate heads')
 world=json_read(root/case['world']);need(len(world['states'])==len(world['masks'])==n and world['root']==0,'reused complete state graph')
 fwd=array(gzip.decompress(read(root/case['forward50'],inputs[case['forward50']])),(n,50))
 source='fit/' if case['fit'] else 'reuse/';cached={}
 for file,shape in [('H48.f64le.gz',(n,48)),('OUT0_4.f64le.gz',(n,4)),('TARGET4.f64le.gz',(n,4))]:
  path=source+prefix+file;cached[file]=array(gzip.decompress(read(root/path,inputs[path])),shape)
 need(words(cached['OUT0_4.f64le.gz'])==words(fwd[:,[1,2,3,7]]),'reused baseline out4 exact words')
 baseline=bytes(first(q[:6],mask) for q,mask in zip(fwd,world['masks']))
 need(baseline==payload[prefix+'E6_BASELINE_ACTIONS.u8'],'reused parent action from stored Q')
 counts['reused_parent_action_decodes']=counts.get('reused_parent_action_decodes',0)+n
 for arm in ARMS:
  need(row['arms'][arm]['parameters']==seal['candidates'][arm]['parameters'] and row['arms'][arm]['actual_head_forwards']==n,'same original candidate identity')
  tail=array(gzip.decompress(payload[prefix+arm+'_TAIL8.f64le.gz']),(n,8))
  actions=bytes(first(q[:6],mask) for q,mask in zip(tail,world['masks']))
  need(actions==payload[prefix+arm+'_ACTIONS.u8'],'reused candidate action from stored Q')
  counts['reused_candidate_action_decodes']=counts.get('reused_candidate_action_decodes',0)+n
  counts['reused_tail_words_verified']=counts.get('reused_tail_words_verified',0)+8*n
 for relative,raw in payload.items():out.save(relative,raw)
 out.json(prefix+'REUSED_BLOCK_RECEIPT.json',dict(original_protocol=seal['source_protocol_sha256'],source_reuse_record=record,
  word_and_action_validation=True,new_hidden_or_head_forward_calls=0,old_case_cpu_seconds_is_historical=row['case_cpu_seconds'],old_application_terminal_profile_available=False))
 counts['reused_complete_worlds']=counts.get('reused_complete_worlds',0)+1
 counts['reused_complete_states']=counts.get('reused_complete_states',0)+n
 counts['reuse_validation_and_copy_CPU_seconds']=counts.get('reuse_validation_and_copy_CPU_seconds',0.)+time.process_time()-start
 return row
