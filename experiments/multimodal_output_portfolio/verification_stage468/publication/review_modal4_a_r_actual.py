"""Close A/R actual originals before any private target transport."""
from pathlib import Path
import base64
import gzip
import hashlib
import io
import json
import zipfile

BASE = Path(__file__).resolve().parent
A = BASE/'root_modal4_A_actual_v2r1'
R = BASE/'root_modal4_R_actual_v2r1'
SOURCE = BASE/'ndu_four_modal_actuator_v2r1_runner'

def pin(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(p): return json.loads(p.read_bytes())
def tool(p):
    t=read(p); assert t['isError'] is False and len(t['content'])==1
    return json.loads(t['content'][0]['text'])
def save(n,x):
    (R/n).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n')

def normal(root,request_name,start_name,status_name,logs_name):
    request=read(root/request_name);start=tool(root/start_name);status=tool(root/status_name);logs=tool(root/logs_name)
    assert start['job']['id']==status['job_id']==logs['job_id']
    assert start['launch']['ok'] and status['state']=='succeeded' and status['exit_code']==0
    assert all(status[k] for k in ('output_complete','output_durable','terminal_publication_confirmed'))
    assert not any(status[k] for k in ('automatic_retry','timed_out','cancelled'))
    for k in ('args','cwd','executable','host','idempotency_key'):assert start['job'][k]==request[k]
    streams={}
    for name in ('stdout','stderr'):
        x=logs[name];b=bytes.fromhex(x['bytes_hex'])
        assert x['offset']==0 and x['next_offset']==x['size']==len(b) and x['eof'] and b==x['text'].encode()
        assert status['log_bytes'][name]=={'seen':len(b),'stored':len(b)}
        assert status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None
        streams[name]=pin(b)
        (root/('normal.'+name+'.original')).write_bytes(b)
    return {'passed':True,'job_id':status['job_id'],'request_digest':start['job']['request_digest'],'streams':streams}

def main():
    nr=normal(R,'NORMAL_REQUEST.actual.json','START.original.tool.json','STATUS.latest.tool.json','LOGS.latest.tool.json')
    nt=normal(R,'TRANSPORT_REQUEST.actual.json','TRANSPORT_START.tool.json','TRANSPORT_STATUS.tool.json','TRANSPORT_LOGS.tool.json')
    transport=json.loads((R/'normal.stdout.original').read_bytes())
    assert transport['passed'] and transport['scientific_calls']==transport['private_reads']==0
    normal(R,'NORMAL_REQUEST.actual.json','START.original.tool.json','STATUS.latest.tool.json','LOGS.latest.tool.json')
    parts=[];offset=0;version=None;chunk_pins=[]
    for p in sorted(R.glob('TRANSPORT_CHUNK_*.tool.json')):
        x=tool(p);b=base64.b64decode(x['data_base64'],validate=True)
        if version is None:version=x['version']
        assert x['offset']==offset and x['version']==version and x['size']==transport['transport']['bytes']
        assert x['next_offset']==offset+len(b) and hashlib.sha256(b).hexdigest()==x['chunk_sha256']
        offset=x['next_offset'];parts.append(b);chunk_pins.append({'offset':x['offset'],**pin(b)})
    assert x['eof'] and offset==x['size']
    packed=b''.join(parts);assert pin(packed)=={k:transport['transport'][k] for k in ('bytes','sha256')}
    raw=gzip.decompress(packed);assert pin(raw)==transport['original']
    info=tool(R/'INFO_ARCHIVE.tool.json');assert pin(raw)=={'bytes':info['size'],'sha256':info['sha256']}
    rt=tool(R/'RECEIPT_READ.tool.json');assert not rt['truncated'] and len(rt['files'])==1
    f=rt['files'][0];rb=f['text'].encode();assert f['eof'] and pin(rb)=={'bytes':f['size'],'sha256':f['sha256']}
    ri=tool(R/'INFO_RECEIPT.tool.json');assert pin(rb)=={'bytes':ri['size'],'sha256':ri['sha256']}
    (R/'RECEIPT.original.json').write_bytes(rb);receipt=json.loads(rb)
    assert receipt['passed'] and receipt['error'] is None and not receipt['finalization_errors']
    assert receipt['archive']['archive_record']==pin(raw) and receipt['archive']['full_member_sha_and_eof_crc_checked']
    z=zipfile.ZipFile(io.BytesIO(raw));names=z.namelist();assert len(names)==len(set(names))==27
    mfraw=z.read('FILE_MANIFEST.json');mf=json.loads(mfraw);assert not mf['inventory_errors']
    assert set(names)==set(mf['files'])|{'FILE_MANIFEST.json'}
    for name,expected in mf['files'].items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        b=z.read(name);assert pin(b)==expected,name
    assert pin(mfraw)==receipt['archive']['verification']['manifest']
    result=json.loads(z.read('RESULT.json'));result_info=tool(R/'INFO_RESULT.tool.json')
    assert pin(z.read('RESULT.json'))=={'bytes':result_info['size'],'sha256':result_info['sha256']}
    for name in ('RESULT.json','PROCESS.json','ACTUAL_TIME.json','SOURCE_AFTER.json','EXECUTOR_AFTER.json'):
        (R/(name.removesuffix('.json')+'.original.json')).write_bytes(z.read(name))
    process=read(R/'PROCESS.original.json');assert process['status']=='PASSED' and process['error'] is None and not process['finalization_errors']
    assert process['new_scientific_calls']==0
    ar=read(A/'RESULT.original.json');astudy=ar['study']
    assert result['passed'] and result['stage_A_job_id']==tool(A/'START.original.tool.json')['job']['id']
    assert result['stage_A_result_sha256']==pin((A/'RESULT.original.json').read_bytes())['sha256']
    assert result['generation_identity']==astudy['generation_identity']
    assert result['handoff_manifest_sha256']==astudy['handoff_receipt']['sha256']
    assert result['typed_192_payload_readback_passed'] and result['complete_live_saved_words_restored_and_compared']
    assert all(result[k]==0 for k in ('new_target_reads','new_model_codec_native_calls','new_owner_constructions_or_identity_replacements'))
    assert result['existing_seal_hash_integrity_checks_recomputed'] and result['operator_target_transfer_not_executed']
    prior={'request':'NORMAL_REQUEST.actual.json','start':'START.original.tool.json','status':'STATUS.latest.tool.json','logs':'LOGS.latest.tool.json'}
    for k,name in prior.items():assert z.read('PRIOR_A_NORMAL_'+k+'.original.json')==(A/name).read_bytes()
    for name,target in [('RESULT','RESULT'),('outer_receipt','OUTER_RECEIPT'),('science_receipt','SCIENCE_RECEIPT')]:
        assert z.read('PRIOR_A_'+name+'.original.json')==(A/(target+'.original.json')).read_bytes()
    source_count=0
    for dirname,aftername,mfname in [('source','SOURCE_AFTER.json','SOURCE_MANIFEST.json'),('execution','EXECUTOR_AFTER.json','EXECUTOR_MANIFEST.json')]:
        after=json.loads(z.read(aftername));assert after['unchanged']
        assert pin((SOURCE/dirname/mfname).read_bytes())['sha256']==after['manifest_sha256']
        for name,expected in after['files'].items():
            assert pin((SOURCE/dirname/name).read_bytes())==expected;source_count+=1
    assert source_count==82
    authority=result['complete_A_authority'];ad=authority['stage_admission'];assert authority['passed'] and authority['full_typed_readback_passed'] and ad['passed']
    assert ad['named_calls']==1102 and ad['new_hard_payloads']==192 and ad['native_LINEARIZE']==0
    for key,label in [('science_archive','SCIENCE_ARCHIVE'),('outer_archive','CONTROL_ARCHIVE')]:
        ai=tool(A/('INFO_'+label+'.tool.json'));assert ad[key]['archive_record']=={'bytes':ai['size'],'sha256':ai['sha256']}
        assert ad[key]['full_member_sha_and_eof_crc_checked']
    payload=authority['payload_readback'];assert payload['verified'] and payload['full_original_payloads_read']==192 and payload['payloads']==192 and not payload['target_reader_entered']
    assert len(payload['returns'])==48 and all(row['typed_readback']['passed'] for row in payload['returns'])
    restoration=result['restoration']['restoration'];words=restoration['complete_saved_word_comparison']
    assert restoration['passed'] and restoration['registry_types']==27 and words['passed'] and words['full_original_words']
    assert restoration['constructors_called']==restoration['new_model_forward_seal_sampling_calls']==restoration['new_target_reads']==0
    report={'schema':'ndu.modal4.root-actual-A-and-R-review.v1','passed':True,'A_normal':ad['normal'],'R_normal':nr,
            'transport_normal':nt,'transport_chunks':chunk_pins,'R_archive':pin(raw),'R_archive_members':27,
            'all_R_members_SHA_CRC_EOF_checked_locally':True,'source_and_executor_members_compared':82,
            'A_science_and_control_members_independently_read_by_R':[ad['science_archive']['members'],ad['outer_archive']['members']],
            'A_hard_payloads_independently_read':192,'A_named_calls':1102,'A_logical_returns':2368,'A_frames':4587,
            'complete_live_word_comparison':words,'registry_types':27,'generation_identity':result['generation_identity'],
            'A_result':pin((A/'RESULT.original.json').read_bytes()),'R_result':pin(z.read('RESULT.json')),
            'A_work_seconds':authority['A_work_seconds'],'R_wall_seconds':receipt['wall_seconds'],'R_max_rss_kib':process['max_rss_kib'],
            'existing_seal_hash_integrity_checks_recomputed':True,'new_target_body_reads':0,'new_scientific_calls_by_review':0,
            'next_authorized_action':'root operator transport of frozen 2 descriptors and 8 target files; separate B follows its completed readback'}
    save('ROOT_A_R_CLOSED_REVIEW.json',report)
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
