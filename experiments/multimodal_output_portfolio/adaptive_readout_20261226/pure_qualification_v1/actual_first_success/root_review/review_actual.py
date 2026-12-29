"""Root review of saved pure8 results; no scientific implementation is imported."""
from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parent
A=R.parent/'runtime_hia_adaptive_readout_pure_v1'/'actual_v1'
S=A/'originals'/'science'
C=A.parent/'frozen_source'
E=A.parent/'executor'
checks=[]
def read(p): return json.loads(p.read_bytes())
def identity(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(name,v):
 checks.append({'name':name,'passed':bool(v)})
 if not v: raise AssertionError(name)
def tool(p):
 r=read(p);check('tool_success:'+p.name,not r.get('isError',False))
 return r.get('structuredContent') or json.loads('\n'.join(x['text'] for x in r['content'] if x['type']=='text'))
h=read(A/'HANDOFF.json');pm={x['remote_path']:x for x in h['originals'] if x.get('remote_path')}
for x in h['originals']:
 q=x['local'];check('original:'+Path(q['path']).relative_to(A).as_posix(),identity(Path(q['path']))=={'bytes':q['bytes'],'sha256':q['sha256']})
for name in ('ROOT_REMOTE_GATE.tool-result.json','ROOT_REMOTE_OUTER.tool-result.json'):
 for x in tool(R/name)['files']:
  b=x['text'].encode();q=Path(pm[x['path']]['local']['path'])
  check('remote_original:'+x['path'],x['eof'] and len(b)==x['size'] and hashlib.sha256(b).hexdigest()==x['sha256'] and b==q.read_bytes())
for name,pin in [('SOURCE_MANIFEST.json','23314733bbc814c8be48c416b35ae9bfddbee0e09739c406dacf0a82e443eb5c'),('EXECUTOR_MANIFEST.json','795737afaa0f9c6e67ef7189e3865bafad83902b7a2ca3b86539942b3f64bd30')]:
 folder=C if name.startswith('SOURCE') else E;check('published_manifest:'+name,identity(folder/name)['sha256']==pin)
 for n,p in read(folder/name)['files'].items():check('published_source:'+folder.name+'/'+n,identity(folder/n)==p)
sf=read(C/'SOURCE_MANIFEST.json')['files'];ef=read(E/'EXECUTOR_MANIFEST.json')['files']
check('source_after',read(A/'originals/SOURCE_AFTER.json')=={'science':sf,'executor':ef,'unchanged':True})
check('science_source_after',read(S/'SOURCE_AFTER.json')=={'files':sf,'unchanged':True})
for n in ('ROOT_ACTUAL_PUBLICATION.json','ROOT_INPUT_BINDING.json','NORMAL_REQUEST.json','NORMAL_START.original.json'):
 check('original_launch:'+n,(R/n).read_bytes()==(A/n).read_bytes())
normal=read(A/'NORMAL_STATUS.original.json');logs=read(A/'NORMAL_LOGS.original.json');start=read(R/'NORMAL_START.original.json')
check('actual_job',normal['job_id']==logs['job_id']==start['job']['id']=='1a2b4f47f9c-d253-3702f')
check('first_unique_job',start['reused'] is False and start['job']['idempotency_key']==read(R/'NORMAL_REQUEST.json')['idempotency_key'])
check('terminal_success',normal['state']=='succeeded' and normal['exit_code']==0 and normal['output_complete'] and normal['output_durable'] and not normal['timed_out'] and not normal['cancelled'])
root_terminal=tool(R.parent/'root_encoder_v2r4b_actual/PURE8_STATUS_OBSERVATION.json')
check('root_direct_terminal',root_terminal==normal)
for name,count in [('stdout',741),('stderr',0)]:
 x=logs[name];b=bytes.fromhex(x['bytes_hex'])
 check('stream:'+name,x['offset']==0 and x['size']==x['next_offset']==len(b)==count and x['eof'] and b==x['text'].encode()==(A/('NORMAL_'+name+'.original')).read_bytes() and normal['log_bytes'][name]=={'seen':count,'stored':count} and normal['log_synced'][name] and not normal['log_truncated'][name] and normal['log_errors'][name] is None)
outer=read(A/'originals/OUTER_RECEIPT.original.json');inner=read(A/'originals/science.RECEIPT.json');ores=read(A/'originals/OUTER_RESULT.json');process=read(S/'PROCESS.json')
check('normal_stdout_receipt',json.loads((A/'NORMAL_stdout.original').read_bytes())==outer)
check('outer_complete',outer['passed'] and ores['passed_before_archive'] and outer['error'] is None and ores['error'] is None and outer['finalization_errors']==ores['finalization_errors']==[])
check('inner_complete',inner['passed'] and inner['finalization_errors']==[] and inner==ores['child_complete_archive'] and process['status']=='PASSED' and process['science_returned_passed'] and process['complete_qualification_verified'] and process['error'] is None and process['finalization_errors']==[])
om=read(A/'originals/FILE_MANIFEST.json');sm=read(S/'FILE_MANIFEST.json')
check('inventory_errors_empty',om['inventory_errors']==sm['inventory_errors']==[])
for n,p in sm['files'].items():check('science_inventory:'+n,om['files']['science/'+n]==p)
archives=[]
for i,label,receipt,mf in [(1,'outer',outer,om),(2,'science',inner,sm)]:
 info=tool(R/f'ROOT_REMOTE_ACCEPT_{i}.tool-result.json');a=receipt['archive']
 check('root_whole_archive:'+label,a['archive_record']=={'bytes':info['size'],'sha256':info['sha256']} and info['metadata']['link_count']==1)
 check('producer_full_member_readback:'+label,a['preservation_passed'] and a['within_fixed_cap'] and a['full_member_sha_and_eof_crc_checked'] and a['errors']==[] and a['payload_files']==len(mf['files']) and a['manifest_members']==len(mf['files'])+1)
 archives.append({'label':label,'bytes':info['size'],'sha256':info['sha256'],'members':a['manifest_members']})
protocol=read(C/'PROTOCOL.json');result=read(S/'RESULT.json');kernel=read(S/'KERNEL_RESULT.original.json');counts=result['actual_counts'];close=read(S/'records/GROUP_CLOSE.json')
check('result_identity',result['passed'] and result['published_commit']=='b8758836dab231abfa06e37bed7311afe63be901' and result['source_manifest_sha256']==identity(C/'SOURCE_MANIFEST.json')['sha256'])
check('kernel_and_counts',kernel==result['candidate_result'] and kernel['counts']==protocol['expected_calls'] and counts==read(S/'ACTUAL_COUNTS.json')['counts']==process['actual_counts'])
for k,v in protocol['expected_callback_counts'].items():check('actual_count:'+k,counts[k]==v)
check('no_unknown_callbacks',counts['pending_callback'] is None and counts['request_callback_refused_before_call']==counts['request_returned_but_computation_outcome_unknown']==[])
check('all_cases',[x['name'] for x in kernel['cases']]==protocol['cases'] and kernel['cases']==read(S/'CASE_REPORTS_RETURNED.json'))
for x in kernel['cases']:
 check('case:'+x['name'],x['passed'] and set(x['checks'])==set(protocol['required_checks'][x['name']]) and all(v is True for v in x['checks'].values()) and x['actual_counts']==protocol['expected_case_counts'][x['name']])
check('close',close==read(S/'CLOSE_RETURN.original.json') and close['status']=='ACKNOWLEDGED_COMPLETE' and close['frontier']==counts['frontier'] and close['error'] is None and not close['storage_failed'] and close['captures_recorded']==close['captures_durable']==49 and close['frontier']['durable_frames']==close['frontier']['completed_frames']==49 and close['frontier']['closed'] and close['frontier']['open_frame'] is None and close['frontier']['pending_complete_frames']==[])
check('complete_frames',close['file']=={'name':'RETURNS.frames',**identity(S/'records/RETURNS.frames')})
audit=read(A/'INDEPENDENT_AUDIT.json');check('agent_review_source',identity(A/'INDEPENDENT_AUDIT.json')=={'bytes':h['audit']['bytes'],'sha256':h['audit']['sha256']})
check('agent_full_readback',audit['passed'] and audit['check_count']==len(audit['checks'])==340 and all(x['passed'] for x in audit['checks']) and audit['typed_records_independently_read']==49 and audit['maximum_integer_bits']==1075 and audit['frames']==identity(S/'records/RETURNS.frames'))
expected=read(S/'ORIGINAL_FINGERPRINT_INDEX.json');report=read(S/'TYPED_READBACK_RETURN_BEFORE_ASSERT.json')
check('typed_projection',len(expected)==len(report['records'])==len(audit['typed_fingerprints'])==49 and report['passed'])
for x,y,z in zip(expected,report['records'],audit['typed_fingerprints']):check('typed_record:'+x['name'],x['name']==y['name']==z['name'] and x['fingerprint']==y['expected_fingerprint']==y['actual_fingerprint']==z['fingerprint'] and y['passed'])
check('all3992_saved_coordinate_comparisons',audit['saved_arithmetic']['R03_coordinates']==3992 and len(audit['saved_arithmetic']['R03_comparisons'])==6 and all(x['passed'] for x in audit['saved_arithmetic']['R03_comparisons']))
for k in ('new_storage_qualification_calls','full_tree_calls','native_C0_calls','head_calls','foundation_calls','bank_or_target_reads','training_updates'):check('zero_scope:'+k,result[k]==0)
review={'schema':'natural400.pure8.root-actual-review.v1','status':'FIXED_PURE8_ACTUAL_ACCEPTED_FULL_NDU_PENDING','source_commit':result['published_commit'],'normal_job':normal['job_id'],'root_saved_metadata_checks':len(checks),'all_root_checks_passed':True,'source_members_including_manifests':len(sf)+len(ef)+2,'cases':8,'case_checks':22,'wrapper_attempted_returned_expected_rejects':[20,16,4],'captures_frames':49,'acknowledged_groups':9,'whole_frame_file_identity_checked':True,'all49_agent_independent_typed_fingerprints_reviewed':True,'root_duplicate_typed_expansion':False,'agent_saved_F64_Fraction_coordinates':3992,'agent_readonly_checks':340,'source_of_numerical_readback':'Original frozen producer and independent audit_saved.py/saved_arithmetic.py, both reviewed; root checked all original identities and exact typed-report projections.','archives':archives,'root_independent_whole_archive_SHA':True,'member_SHA_CRC_EOF_scope':'Original frozen producer; no root second full ZIP expansion.','six_controls_directly_read_from_remote':True,'science_work_wall_seconds':result['work_wall_seconds'],'limits':'Fixed small readout only; full recursive NDU, cost calibration, hard output and unseen quality remain open.','new_scientific_calls_in_root_review':0}
(R/'ROOT_CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n')
(R/'ROOT_REVIEW.json').write_text(json.dumps(review,indent=2)+'\n')
print(json.dumps(review))
