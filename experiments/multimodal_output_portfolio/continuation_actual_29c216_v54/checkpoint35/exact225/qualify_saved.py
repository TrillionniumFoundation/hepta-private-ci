"""Full byte and normal qualification; never import or replay either candidate."""
from pathlib import Path
import base64,gzip,hashlib,io,json,zipfile
R=Path(__file__).resolve().parent
SOURCE=R.parent/'root_exact225_host_carrier_v1r1/source_package'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def unwrap(name):
    o=json.loads((R/name).read_bytes());assert not o['isError']
    return json.loads(next(x['text'] for x in o['content'] if x['type']=='text'))
def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():assert p.read_bytes()==b,str(p)
    else:p.write_bytes(b)
d=unwrap('SAVED_GZIP_READ.original.json');gz=base64.b64decode(d['data_base64'],validate=True)
assert d['offset']==0 and d['eof'] and d['size']==d['next_offset']==len(gz)
assert d['chunk_sha256']==pin(gz)['sha256']
assert pin(gz)=={'bytes':42805,'sha256':'168cae987d692a7549653fb58a6265aad8c9846f4369e12e01b91cfcbef5df4a'}
zb=gzip.decompress(gz)
assert pin(zb)=={'bytes':129479,'sha256':'09e45896470f0f02629c6e2ec744bd7352cd5a5bef4c9369246749dca450e835'}
put(R/'SAVED_ORIGINALS.zip.gz',gz);put(R/'SAVED_ORIGINALS.zip',zb)
external={};external_raw={}
a=unwrap('SAVED_ARTIFACT_READ.original.json');assert not a['truncated']
for row in a['files']:
    raw=row['text'].encode();assert row['eof'] and pin(raw)=={'bytes':row['size'],'sha256':row['sha256']}
    name=row['path'].split('/first_saved_v1/',1)[1]
    external[name]=json.loads(raw);external_raw[name]=raw;put(R/'saved_actual'/name,raw)
receipt=external['RECEIPT.json'];report=external['ARCHIVE_REPORT.json']
assert receipt['passed'] is report['passed'] is True and receipt['error'] is None and not receipt['preservation_errors']
assert receipt['new_scientific_calls']==receipt['sampler_checker_or_reference_calls']==0 and receipt['HIA_execution'] is False
assert receipt['archive']==report['archive'] and receipt['gzip']==report['gzip']
assert {k:receipt['archive'][k] for k in ('bytes','sha256')}==pin(zb)
assert {k:receipt['gzip'][k] for k in ('bytes','sha256')}==pin(gz)
with zipfile.ZipFile(io.BytesIO(zb)) as z:
    assert len(z.infolist())==30 and len(set(z.namelist()))==30 and z.testzip() is None
    files={i.filename:z.read(i) for i in z.infolist()}
assert {n:pin(raw) for n,raw in files.items()}==report['member_pins']
idx=json.loads(files['FILE_INDEX.json']);assert set(files)==set(idx['files'])|{'FILE_INDEX.json'}
for n,p in idx['files'].items():assert pin(files[n])==p['pin']
for p in SOURCE.rglob('*'):
    if p.is_file():assert files['source/'+p.relative_to(SOURCE).as_posix()]==p.read_bytes()
assert json.loads(files['SOURCE_BEFORE.json'])==json.loads(files['SOURCE_AFTER.json'])
assert files['RESULT.json']==external_raw['run/RESULT.json'] and files['PROCESS.json']==external_raw['run/PROCESS.json']
result=external['run/RESULT.json'];process=external['run/PROCESS.json']
assert result['passed'] and result['transport_and_source_verified'] and result['full_archive_SHA_CRC_EOF'] and result['independent_saved_integer_joins']
assert result['new_scientific_calls']==result['model_or_HIA_calls']==0 and result['cloud_attestation'] is None
detail=result['detail'];assert detail['pair_cases']==1936 and detail['anchor_words']==44 and detail['exact_assertions']==71762
assert detail['saved_integer_relations_only'] and not detail['regenerated_anchors'] and not detail['replayed_probability_polynomial']
assert detail['sampler_checker_or_reference_calls']==0
functional=json.loads((R/'ROOT_FUNCTIONAL_ADMISSION.json').read_bytes())
assert functional['passed'] and detail['cases']==functional['cases']
assert {k:result['original_archive'][k] for k in ('bytes','sha256')}==functional['whole_archive']
assert result['actual_normal']['job_id']==functional['job_id'] and result['actual_normal']['normal_completed']
assert process['error'] is None and not process['preservation_errors'] and process['new_scientific_calls']==process['sampler_checker_or_reference_calls']==0
assert process['automatic_retry'] is process['HIA_execution'] is False
req=json.loads((R/'NORMAL_SAVED.actual.json').read_bytes())
start=unwrap('SAVED_START.original.json');status=unwrap('SAVED_STATUS.original.json');logs=unwrap('SAVED_READ.original.json')
assert start['job']['id']==status['job_id']==logs['job_id']=='1a2c4cb62a2-49c7-1c38b' and start['reused'] is False
for k in ('host','executable','args','cwd','idempotency_key'):assert start['job'][k]==req[k]
assert status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable']
assert not status['timed_out'] and not status['automatic_retry'] and not status['cancelled']
for name in ('stdout','stderr'):
    s=logs[name];raw=bytes.fromhex(s['bytes_hex'])
    assert s['offset']==0 and s['eof'] and s['next_offset']==s['size']==len(raw)
    assert status['log_bytes'][name]=={'seen':len(raw),'stored':len(raw)}
    assert status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None
    put(R/('SAVED.'+name+'.original'),raw)
    assert raw==(external_raw['RECEIPT.json'] if name=='stdout' else b'')
assert files['INPUT.original.json']==req['stdin'].encode()==(R/'SAVED_INPUT.actual.json').read_bytes()
for role,local in [('request','NORMAL_FUNCTIONAL.original.json'),('start','FUNCTIONAL_START.original.json'),('status','FUNCTIONAL_STATUS.original.json'),('logs','FUNCTIONAL_READ.original.json')]:
    assert files['originals/NORMAL_'+role+'.original.json']==(R/local).read_bytes()
assert files['originals/RECEIPT.json']==(R/'actual/RECEIPT.json').read_bytes()
assert files['originals/ARCHIVE_REPORT.json']==(R/'actual/ARCHIVE_REPORT.json').read_bytes()
summary={'schema':'hepta.exact225.host-r1.complete-functional-and-saved-root-admission.v1','passed':True,'functional_job_id':functional['job_id'],'saved_reader_job_id':status['job_id'],'source_manifest':functional['source_manifest'],'pair_cases':1936,'exact_assertions':71762,'cases':detail['cases'],'functional_archive':functional['whole_archive'],'saved_archive':pin(zb),'saved_members':30,'all_source_normal_input_member_SHA_CRC_EOF_verified':True,'saved_reader_no_candidate_import_or_replay':True,'old_failed_wrapper_kept_failed':True,'actual_HIA_native_execution':False,'full_model_quality_or_training_claim':False,'new_scientific_calls_by_metadata_or_saved_reader':0}
put(R/'ROOT_COMPLETE_ADMISSION.json',(json.dumps(summary,indent=2)+'\n').encode())
print(json.dumps(summary))
