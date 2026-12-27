"""Read-only local public metadata/source audit. No candidate imports/calls."""
from pathlib import Path
import ast, hashlib, json

ROOT=Path(__file__).resolve().parent
checks=[]
def pin(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def load(p): return json.loads(p.read_bytes())
def check(name,ok,detail=None):
    checks.append({'name':name,'passed':bool(ok),'detail':detail})
def put(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    with (ROOT/name).open('xb') as f:f.write(raw)
    if (ROOT/name).read_bytes()!=raw:raise ValueError('Own metadata write readback')
def unwrap(x):
    for _ in range(12):
        if type(x) is dict and x.get('status')=='fulfilled' and 'value' in x:
            x=x['value'];continue
        if type(x) is dict and type(x.get('content')) is list:
            ts=[c['text'] for c in x['content'] if c.get('type')=='text']
            if len(ts)==1:
                try:x=json.loads(ts[0]);continue
                except json.JSONDecodeError:pass
        return x
    raise ValueError('Bounded metadata wrapper depth')

def normal(label,paths,expected_exit):
    q,s,t,l=[unwrap(load(ROOT/p)) for p in paths]
    job=s['job'];jid=job['id']
    check(label+'.same_job',jid==t['job_id']==l['job_id'])
    check(label+'.same_key',job['idempotency_key']==q['idempotency_key'])
    check(label+'.same_executable_argv',job['executable']==q['executable'] and job['args']==q['args'])
    check(label+'.terminal',t['exit_code']==expected_exit and t['state']==('succeeded' if expected_exit==0 else 'failed') and t['terminal_publication_confirmed'] is True)
    check(label+'.complete',t['output_complete'] is True and t['output_durable'] is True and t['timed_out'] is False and t['cancelled'] is False and t['automatic_retry'] is False)
    streams={}
    for name in ('stdout','stderr'):
        row=l[name];raw=bytes.fromhex(row['bytes_hex']);n=len(raw)
        check(label+'.'+name+'.all_bytes',row['offset']==0 and row['size']==n and row['next_offset']==n and row['eof'] is True and row['text'].encode()==raw and t['log_bytes'][name]=={'seen':n,'stored':n})
        check(label+'.'+name+'.durable',t['log_synced'][name] is True and t['log_errors'][name] is None and t['log_truncated'][name] is False)
        streamdir=ROOT/'normal_streams';streamdir.mkdir(exist_ok=True)
        with (streamdir/(label+'.'+name+'.original')).open('xb') as f:f.write(raw)
        streams[name]=pin(raw)
    return {'job_id':jid,'key':q['idempotency_key'],'request_paths':paths,'exit_code':t['exit_code'],'streams':streams,'created_unix_ms':job['created_unix_ms'],'terminal_status_observed_unix_ms':t['at_unix_ms'],'observation_timestamp_is_not_claimed_exact_completion_time':True,'request':q}

origin=load(ROOT/'ORIGIN_INDEX.json')['files']
for r in origin:
    check('snapshot_identity.'+r['local'],pin((ROOT/r['local']).read_bytes())=={k:r[k] for k in ('bytes','sha256')})
s=ROOT/'S_snapshot';src=s/'frozen_source';mf=load(src/'SOURCE_MANIFEST.json')
check('S_MF',pin((src/'SOURCE_MANIFEST.json').read_bytes())=={'bytes':1048,'sha256':'75a77d9788bf44bcad85282fdd13b289d38905299db9afc97bd568c514b04d23'})
for n,p in mf['files'].items():
    check('S_member.'+n,pin((src/n).read_bytes())==p)
    if n.endswith('.py'):ast.parse((src/n).read_bytes(),filename=n)
freeze=load(s/'SOURCE_FREEZE.json')
check('S_freeze_same_manifest',freeze['files']==mf['files'] and freeze['source_manifest']==pin((src/'SOURCE_MANIFEST.json').read_bytes()))
check('S_freeze_no_science',freeze['S_or_target_admission_run'] is False and freeze['new_science_calls']==0 and freeze['new_target_or_public_data_reads']==0)
qual=load(s/'source_api_qualification_v1/RESULT.json')
check('S_qualification_exact',qual['passed'] is True and qual['source_manifest_sha256']==pin((src/'SOURCE_MANIFEST.json').read_bytes())['sha256'] and len(qual['checks'])==4 and qual['source_before_after_equal'] is True)
check('S_qualification_scope',qual['new_science_calls']==0 and qual['new_target_or_public_data_reads']==0 and qual['target_admission_generation_native_score_API_called'] is False)
qconvert=qual['canonical_conversion']
check('S_cohort_exact_int_conversion',len(qconvert['rows'])==7 and all(type(r['original']['numerator']) is str and type(r['original']['denominator']) is str and type(r['derived']['numerator']) is int and type(r['derived']['denominator']) is int and r['derived']['numerator']==1 and r['derived']['denominator']==(8 if i<4 else 6) for i,r in enumerate(qconvert['rows'])))
a=ROOT/'new_GR_actual';amf=load(a/'MANIFEST.json')
for n,p in amf['files'].items():check('newGR_member.'+n,pin((a/n).read_bytes())==p)
check('newGR_exact_members',set(p.relative_to(a).as_posix() for p in a.rglob('*') if p.is_file())==set(amf['files'])|{'MANIFEST.json'})
gb=load(a/'FULL_ADMISSION/stage_controls_R_v1__GENERATION_BINDING.json')
rb=load(a/'FULL_ADMISSION/G_R_FROZEN_BINDINGS_v1__READBACK_BINDING.json')
ri=load(a/'FULL_ADMISSION/stage_controls_R_v1__INPUT_BINDING.json')
check('R_actual_input_same_G',ri['generation']==gb)
r=load(a/'R/RESULT.json');rs=r['study'];final=load(a/'FULL_ADMISSION/G_R_FROZEN_BINDINGS_v1__RESULT.json')
check('GR_fixed_core',r['passed'] is True and rs['passed'] is True and r['source_manifest_sha256']=='1c91743e3f48fd4961534c294fa283623c66abc8e0aa4207be7b9c050af0dcf0' and r['registration_identity']=='5cea6f87e854ef7d316e6b9ade28d12bf77646f5db7cf89246798b031efb592c')
check('R_complete_1120',rs['payloads_read_in_full']==1120 and rs['both_candidates_all7_complete'] is True and rs['full_typed_parameters_state_policy_event_law_and_hard_bytes_read_back'] is True and rs['new_model_codec_native_target_calls']==0)
check('final_admission_fixed_counts',final['passed'] is True and tuple(final[k] for k in ('G_named','G_phases','G_bundles','G_payloads','R_payloads_read_in_full'))==(5271,21,280,1120,1120) and final['T_access_permitted'] is False and final['T_still_requires_exact_scoring_source_independent_review_and_explicit_operator_release'] is True)
check('same_closure',rs['generation_closure_identity']==final['generation_closure_identity']=='0d48a7225af0f9463e1c07b61272868c573d8c3e98241d5431d8d7cd59ea7fff')
check('final_binding_G',final['generation_normal_and_two_archives']['binding']==gb)
check('final_binding_R',final['readback_normal_and_two_archives']['binding']==rb)
episodes=['P17_01','P17_02','P17_03','P17_04','P37_101','P37_102','P37_103']
check('R_exact_rows',set(rs['rows'])==set(episodes) and len(final['rows'])==7)
for i,e in enumerate(episodes):
    row=final['rows'][i]
    check('context.'+e,row['episode_id']==e and row['participant_id']==('P17' if i<4 else 'P37') and row['alpha']['numerator']=='1' and row['alpha']['denominator']==('8' if i<4 else '6'))
    check('pair.'+e,set(rs['rows'][e])==set(row['candidates'])=={'joint','direct'})
    for n,count in [('joint',96),('direct',64)]:
        v=rs['rows'][e][n];actual=row['candidates'][n]
        check('R_row.'+e+'.'+n,v['passed'] is True and v['payload_count']==count and v['full_policy_and_event_words_equal'] is True and v['new_model_codec_target_calls']==0 and v['row_identity']==actual['row_identity'] and v==actual['readback'])
for name,b in [('G',gb),('R',rb)]:
    for k in ('request','start','status','logs'):
        check(name+'.normal_pin.'+k,pin((a/(name+'_NORMAL')/(k.upper()+'.json')).read_bytes())=={f:b['normal_originals'][k][f] for f in ('bytes','sha256')})
    receipt=load(a/name/'ARTIFACT_RECEIPT.json');process=load(a/name/'PROCESS.json')
    check(name+'.receipt_pin',pin((a/name/'ARTIFACT_RECEIPT.json').read_bytes())=={f:b['receipt'][f] for f in ('bytes','sha256')})
    check(name+'.success_receipt',receipt['passed'] is True and receipt['error'] is None and not receipt['finalization_errors'] and process['passed'] is True and process['error'] is None and not process['finalization_errors'])
    for k in ('science_archive','control_archive'):
        ar=receipt[k]
        check(name+'.archive_claim.'+k,ar['preservation_passed'] is True and ar['full_member_sha_and_eof_crc_checked'] is True and ar['archive_record']=={f:b[k][f] for f in ('bytes','sha256')} and ar['verification']['archive_record']==ar['archive_record'] and ar['verification']['full_member_sha_and_eof_crc_checked'] is True)
check('R_result_pin',pin((a/'R/RESULT.json').read_bytes())=={k:rb['result'][k] for k in ('bytes','sha256')})
records={}
for lab,folder,ext in [('new_G','G_NORMAL','.json'),('new_R','R_NORMAL','.json'),('final_admission','FINAL_ADMISSION_NORMAL','.original.json'),('R_preparation','R_PREPARATION','.original.json')]:
    paths=['new_GR_actual/'+folder+'/'+k+ext for k in ('REQUEST','START','STATUS','LOGS')]
    records[lab]=normal(lab,paths,0)
for lab,stem,ex in [('S_freeze_failed','newS_freeze',1),('S_freeze_clean','newS_freeze_v2',0),('S_source_qualification','newS_sourcequal',0)]:
    paths=['S_snapshot/normal/'+stem+s for s in ('_request.json','_start.json','_result_0.json','_result_1.json')]
    records[lab]=normal(lab,paths,ex)
fr=records['final_admission']['request']
check('actual_final_admission_exact_source',fr['args'][:3]==['-I','-B','-c'] and fr['args'][3].encode()==(a/'operator_source/FINAL_G_R_ADMISSION.py').read_bytes())
check('sourcefreeze_follows_R_confirmation',records['new_R']['terminal_status_observed_unix_ms']<records['final_admission']['created_unix_ms']<records['S_freeze_clean']['created_unix_ms'])
# Values come solely from completed public receipts, not archive replay.
report={'schema':'repo-audit.new7-existing-S-public-snapshot.v1','passed':all(x['passed'] for x in checks),'checks':checks,'normal':{k:{f:v for f,v in r.items() if f!='request'} for k,r in records.items()},'auditor_candidate_imports':0,'auditor_scientific_calls':0,'H_Git_target_media_or_weight_reads':0,'archives_independently_opened_here':False,'whole_archive_proof_scope':'Bound original successful full-admission normal and receipts only. No local read of 2.09GB scientific ZIP.','T_actual_found_in_bounded_public_snapshot':False,'S_V1_execution_admission':'HOLD: external capacity corrigendum; T chronology remains unverified','S_source_AST_count':8}
put('PUBLIC_METADATA_REVIEW.json',report)
print(json.dumps({'passed':report['passed'],'checks':len(checks),'failed':[x for x in checks if not x['passed']],'normals':len(records)},ensure_ascii=False))
