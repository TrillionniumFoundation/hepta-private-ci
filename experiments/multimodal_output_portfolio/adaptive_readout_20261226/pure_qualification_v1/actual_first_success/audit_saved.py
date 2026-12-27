"""Saved-word readback only; never call a qualification or numerical operation."""
from pathlib import Path
from fractions import Fraction
import hashlib,io,json,struct,sys
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT.parent/'frozen_source';EXEC=ROOT.parent/'executor';O=ROOT/'originals';S=O/'science'
checks=[]
def check(name,value):
    checks.append({'name':name,'passed':bool(value)})
    if not value:raise AssertionError(name)
def read(p):return json.loads(p.read_bytes())
def rec(p):
    raw=p.read_bytes();return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canon(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
protocol=read(SOURCE/'PROTOCOL.json');sf=read(SOURCE/'SOURCE_MANIFEST.json')['files'];ef=read(EXEC/'EXECUTOR_MANIFEST.json')['files']
for folder,files in ((SOURCE,sf),(EXEC,ef)):
    for name,want in files.items():check('source:'+folder.name+'/'+name,rec(folder/name)==want)
check('outer_sourceafter',read(O/'SOURCE_AFTER.json')=={'science':sf,'executor':ef,'unchanged':True})
check('science_sourceafter',read(S/'SOURCE_AFTER.json')=={'files':sf,'unchanged':True})
omf=read(O/'FILE_MANIFEST.json');smf=read(S/'FILE_MANIFEST.json')
check('inventories',omf['inventory_errors']==smf['inventory_errors']==[])
for p in O.rglob('*'):
    if p.is_file() and p.relative_to(O).as_posix() in omf['files']:
        check('original:'+p.relative_to(O).as_posix(),rec(p)==omf['files'][p.relative_to(O).as_posix()])
for name,want in smf['files'].items():check('nested_MF:'+name,omf['files']['science/'+name]==want)
check('nested_MF_words',rec(S/'FILE_MANIFEST.json')==omf['files']['science/FILE_MANIFEST.json'])
for prefix,files in (('source',sf),('executor',ef)):
    for name,want in files.items():check('snapshot:'+prefix+'/'+name,omf['files'][prefix+'/'+name]==want)
normal=read(ROOT/'NORMAL_STATUS.original.json');logs=read(ROOT/'NORMAL_LOGS.original.json')
initial=ROOT.parent.parent/'root_pure8_actual_v1';request=read(initial/'NORMAL_REQUEST.json');start=read(initial/'NORMAL_START.original.json')
job='1a2b4f47f9c-d253-3702f'
check('job',normal['job_id']==logs['job_id']==start['job']['id']==job)
check('first_launch',start['reused'] is False and request['idempotency_key']==start['job']['idempotency_key'])
check('normal_success',normal['state']=='succeeded' and normal['exit_code']==0 and normal['output_complete'] and normal['output_durable'] and not normal['timed_out'] and not normal['cancelled'])
for stream,size in (('stdout',741),('stderr',0)):
    x=logs[stream];raw=bytes.fromhex(x['bytes_hex'])
    check('complete_'+stream,len(raw)==size==x['size']==x['next_offset'] and x['offset']==0 and x['eof'] and x['text'].encode()==raw and (ROOT/('NORMAL_'+stream+'.original')).read_bytes()==raw and normal['log_bytes'][stream]=={'seen':size,'stored':size} and normal['log_synced'][stream] and not normal['log_truncated'][stream] and normal['log_errors'][stream] is None)
outer=read(O/'OUTER_RECEIPT.original.json');inner=read(O/'science.RECEIPT.json');ores=read(O/'OUTER_RESULT.json');process=read(S/'PROCESS.json');child=read(O/'CHILD_PROCESS.original.json')
check('normal_receipt',json.loads((ROOT/'NORMAL_stdout.original').read_bytes())==outer)
check('outer_success',outer['passed'] and ores['passed_before_archive'] and outer['error'] is None and ores['error'] is None and outer['finalization_errors']==ores['finalization_errors']==[])
check('child_success',child==ores['child'] and child['exit_code']==0 and not child['timed_out'] and child['stdout']==rec(O/'stdout.original') and child['stderr']==rec(O/'stderr.original'))
check('inner_success',inner['passed'] and inner['finalization_errors']==[] and inner==ores['child_complete_archive'] and process['status']=='PASSED' and process['science_returned_passed'] and process['complete_qualification_verified'] and process['error'] is None and process['finalization_errors']==[])
infos=read(ROOT/'FILE_INFOS_AND_READBACK_CHUNK0.tool-result.json')
def info(k):return json.loads(infos[k]['value']['content'][0]['text'])
archives=[]
for label,receipt,key,mf in [('outer',outer,'outer_archive_info',omf),('science',inner,'science_archive_info',smf)]:
    a=receipt['archive'];i=info(key)
    check(label+'_archive_hash',a['archive_record']=={'bytes':i['size'],'sha256':i['sha256']} and i['metadata']['link_count']==1)
    check(label+'_archive_full_producer_check',a['preservation_passed'] and a['within_fixed_cap'] and a['full_member_sha_and_eof_crc_checked'] and a['errors']==[] and a['payload_files']==len(mf['files']) and a['manifest_members']==len(mf['files'])+1)
    archives.append({'label':label,'actual_file_info':i,'producer_complete_member_sha_crc_eof_verified':True,'independent_full_zip_downloaded':False})
result=read(S/'RESULT.json');kernel=read(S/'KERNEL_RESULT.original.json');counts=read(S/'ACTUAL_COUNTS.json')['counts'];close=read(S/'records/GROUP_CLOSE.json')
check('result_pin',result['passed'] and result['source_manifest_sha256']==rec(SOURCE/'SOURCE_MANIFEST.json')['sha256'] and result['published_commit']=='b8758836dab231abfa06e37bed7311afe63be901')
check('original_kernel',kernel==result['candidate_result'] and kernel['passed'] and kernel['counts']==protocol['expected_calls'])
check('count_copies',counts==result['actual_counts']==process['actual_counts'])
for k,v in protocol['expected_callback_counts'].items():check('count:'+k,counts[k]==v)
check('no_unknown',counts['pending_callback'] is None and counts['request_callback_refused_before_call']==counts['request_returned_but_computation_outcome_unknown']==[])
check('case_copies',kernel['cases']==read(S/'CASE_REPORTS_RETURNED.json') and [x['name'] for x in kernel['cases']]==protocol['cases'])
for c in kernel['cases']:
    n=c['name'];check('case:'+n,c['passed'] and set(c['checks'])==set(protocol['required_checks'][n]) and all(v is True for v in c['checks'].values()) and c['actual_counts']==protocol['expected_case_counts'][n])
check('close',close==read(S/'CLOSE_RETURN.original.json') and close['frontier']==counts['frontier'] and close['status']=='ACKNOWLEDGED_COMPLETE' and close['error'] is None and not close['storage_failed'] and close['captures_recorded']==close['captures_durable']==49 and close['events_recorded']==close['events_durable']==close['failed_frames_recorded']==close['failed_frames_durable']==0 and close['frontier']['durable_frames']==close['frontier']['completed_frames']==49 and close['frontier']['closed'] and close['frontier']['open_frame'] is None and close['frontier']['pending_complete_frames']==[] and close['pending_array_cache_entries']==close['pending_content_records']==0)
check('frame_hash',close['file']=={'name':'RETURNS.frames',**rec(S/'records/RETURNS.frames')} and info('frames_info')['sha256']==close['file']['sha256'])
report=read(S/'TYPED_READBACK_RETURN_BEFORE_ASSERT.json');expected=read(S/'ORIGINAL_FINGERPRINT_INDEX.json')
check('complete_readback_report',report['passed'] and report['record_count']==49 and len(report['records'])==len(expected)==49 and report['constructors_or_tape_validation_replayed']==report['model_calls']==0)
prefix=canon(report['records']);check('prefix_projection_hash',{'bytes':len(prefix),'sha256':hashlib.sha256(prefix).hexdigest()}==smf['files']['TYPED_READBACK_PREFIX.json'])
sys.dont_write_bytecode=True;sys.path.insert(0,str(SOURCE))
import n4_return_reader as reader
import arp_typed as typed
import numpy as np
blocked=[]
def guard(frame,event,arg):
    if event=='call' and frame.f_globals.get('__name__') in {'learned_mass_readout','natural400_readout','readout_pure_cases','readout_fraction_reference'}:
        blocked.append(frame.f_code.co_name);raise AssertionError('No scientific replay')
expanded={};fingerprints=[];sys.setprofile(guard)
try:
    for i,(name,capture) in enumerate(reader.read_captures(S/'records',protocol['capture_names'])):
        fp=typed.decoded(capture);want=expected[i];old=report['records'][i]
        check('typed:'+name,name==want['name']==old['name'] and fp==want['fingerprint']==old['expected_fingerprint']==old['actual_fingerprint'] and old['passed'] and capture['manifest']['capture_sequence']==capture['manifest']['frame_sequence']==i+1 and capture['manifest']['durability_checkpoint']==old['durability_checkpoint'])
        expanded[name]=capture;fingerprints.append({'name':name,'fingerprint':fp})
finally:sys.setprofile(None)
check('no_scientific_replay',blocked==[])
coverage={k:sum(x['fingerprint']['statistics']['class_snapshots'][k] for x in fingerprints) for k in protocol['typed_registry']}
check('four_classes',coverage==result['class_snapshot_counts'] and all(coverage.values()))
bits=max(x['fingerprint']['statistics']['maximum_integer_bits'] for x in fingerprints)
check('integer1075',bits==1075);check('exact_Fraction',sum(x['fingerprint']['statistics']['fractions'] for x in fingerprints)>0)

# The separate saved_arithmetic helper compares retained numeric words only.
sys.path.insert(0,str(ROOT))
from saved_arithmetic import compare_saved
arithmetic=compare_saved(expanded,kernel,check)
check('forbidden_imports',not any(read(S/'FORBIDDEN_IMPORTS_AFTER.json').values()))
check('environment_after',read(S/'ENVIRONMENT_AFTER.json')['all_bound_to_original_or_explicit_three'] is True)
for k in ('new_storage_qualification_calls','full_tree_calls','native_C0_calls','head_calls','foundation_calls','bank_or_target_reads','training_updates'):check('scope:'+k,result[k]==0)
for folder,files in ((SOURCE,sf),(EXEC,ef)):
    for name,want in files.items():check('source_unchanged:'+folder.name+'/'+name,rec(folder/name)==want)
answer={'schema':'natural400.learned-readout.independent-saved-original-audit.v1','passed':True,'job_id':job,'source_commit':result['published_commit'],'check_count':len(checks),'checks':checks,'RESULT':rec(S/'RESULT.json'),'frames':rec(S/'records/RETURNS.frames'),'normal_success_complete_durable':True,'cases':8,'fixed_case_checks':sum(len(c['checks']) for c in kernel['cases']),'actual_calls':kernel['counts'],'typed_records_independently_read':len(fingerprints),'typed_fingerprints':fingerprints,'class_snapshot_counts':coverage,'maximum_integer_bits':bits,'saved_arithmetic':arithmetic,'archives':archives,'audit_scope':'Complete 415613-byte frames and every referenced typed word independently read. ZIP whole hashes independently checked via h_file_info; member SHA/CRC/EOF verification inherited from source-bound producer, not a second ZIP download.','new_qualifier_calls':0,'new_forward_calls':0,'new_VJP_calls':0,'new_reference_evaluations':0,'new_model_calls':0,'new_target_reads':0,'scientific_scope':'Fixed small readout only; no full-tree NDU/tariff/natural quality claim.'}
with (ROOT/'INDEPENDENT_AUDIT.json').open('x') as f:json.dump(answer,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
print(json.dumps({'passed':True,'checks':len(checks),'typed':len(fingerprints),'audit':rec(ROOT/'INDEPENDENT_AUDIT.json')},sort_keys=True))
