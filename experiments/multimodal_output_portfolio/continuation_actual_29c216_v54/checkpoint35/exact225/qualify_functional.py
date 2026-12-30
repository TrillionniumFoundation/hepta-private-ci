"""Root full byte/source/normal qualification of the actual finite run."""
from pathlib import Path
import base64, gzip, hashlib, io, json, zipfile
R=Path(__file__).resolve().parent
B=R.parent
SOURCE=B/'root_exact225_host_carrier_v1r1/source_package'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def unwrap(n):
 o=json.loads((R/n).read_text());assert not o['isError'];return json.loads(o['content'][0]['text'])
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():assert p.read_bytes()==b,str(p)
 else:p.write_bytes(b)
def main():
 chunks=[];pos=0;version=None
 for p in sorted((R/'transport').glob('*.original.json')):
  d=unwrap(p.relative_to(R));b=base64.b64decode(d['data_base64'],validate=True)
  assert d['offset']==pos and d['next_offset']==pos+len(b) and pin(b)['sha256']==d['chunk_sha256']
  version=version or d['version'];assert version==d['version'];chunks.append(b);pos+=len(b);assert d['eof']==(pos==d['size'])
 gz=b''.join(chunks);assert pin(gz)=={'bytes':526748,'sha256':'a33a81183c48b789935f5a517a7004f77837777f75e55572af3060e9f99ded85'}
 zb=gzip.decompress(gz);assert pin(zb)=={'bytes':3719032,'sha256':'ff6def3ad32a9cd1bd5ec62a4e93a95e6440d4be6440476d1978a6c9f026b46a'}
 put(R/'ORIGINALS.zip.gz',gz);put(R/'ORIGINALS.zip',zb)
 external={}
 for row in unwrap('FUNCTIONAL_ARTIFACT_READ.original.json')['files']:
  raw=row['text'].encode();assert row['eof'] and pin(raw)=={'bytes':row['size'],'sha256':row['sha256']}
  name=row['path'].split('/first_functional_v1/',1)[1];external[name]=json.loads(raw);put(R/'actual'/name,raw)
 receipt=external['RECEIPT.json'];report=external['ARCHIVE_REPORT.json']
 assert receipt['passed'] is report['passed'] is True and receipt['error'] is None and not receipt['preservation_errors']
 assert receipt['functional_call_attempts']==1 and receipt['returned'] is True
 assert {k:receipt['archive'][k] for k in ('bytes','sha256')}==pin(zb) and receipt['archive']==report['archive'] and receipt['gzip']==report['gzip']
 with zipfile.ZipFile(io.BytesIO(zb)) as z:
  assert len(z.infolist())==35 and z.testzip() is None;files={i.filename:z.read(i) for i in z.infolist()}
 assert {n:pin(b) for n,b in files.items()}==report['member_pins']
 idx=json.loads(files['FILE_INDEX.json']);assert set(files)==set(idx['files'])|{'FILE_INDEX.json'}
 for n,p in idx['files'].items():assert pin(files[n])==p['pin']
 for p in SOURCE.rglob('*'):
  if p.is_file():assert files['source/'+str(p.relative_to(SOURCE))]==p.read_bytes()
 before=json.loads(files['SOURCE_BEFORE.json']);after=json.loads(files['SOURCE_AFTER.json']);assert after==dict(before,same_as_before=True)
 result=json.loads(files['functional/RESULT.json'])
 assert result==json.loads(files['FUNCTIONAL_RETURN.json'])==external['run/functional/RESULT.json'] and result['passed'] is True
 assert result['complete_cases']==pin(files['functional/EXACT_CASES.jsonl']) and result['pair_cases']==1936 and result['exact_assertions']==71762
 assert result['complete_cases']['sha256']=='11a8aea659679a8cbf87f02417a78020d274d63422e4fd8de902a8dea229c478'
 req=json.loads((R/'NORMAL_FUNCTIONAL.original.json').read_text());start=unwrap('FUNCTIONAL_START.original.json');status=unwrap('FUNCTIONAL_STATUS.original.json');logs=unwrap('FUNCTIONAL_READ.original.json')
 assert start['job']['id']==status['job_id']==logs['job_id']=='1a2c4c33d2c-49c7-1c268' and start['reused'] is False
 for k in ['host','executable','args','cwd','idempotency_key']:assert start['job'][k]==req[k]
 assert status['exit_code']==0 and status['state']=='succeeded' and status['output_complete'] and status['output_durable']
 assert not status['timed_out'] and not status['automatic_retry'] and not status['cancelled']
 for k in ['stdout','stderr']:
  s=logs[k];b=bytes.fromhex(s['bytes_hex'])
  assert s['offset']==0 and s['eof'] and s['next_offset']==s['size']==len(b)
  assert status['log_bytes'][k]=={'seen':len(b),'stored':len(b)} and status['log_synced'][k] and not status['log_truncated'][k] and status['log_errors'][k] is None
  put(R/('FUNCTIONAL.'+k+'.original'),b)
  if k=='stdout':assert json.loads(b)==receipt
  else:assert b==b''
 assert files['ROOT_REVIEW.original.json']==req['stdin'].encode()
 process=json.loads(files['PROCESS.json']);assert process==external['run/PROCESS.json']
 assert process['passed_before_archive'] is True and process['primary_error'] is None and not process['preservation_errors'] and process['failure_prefix_is_not_full_qualification'] is False
 summary={'schema':'hepta.exact225.host-r1.actual-root-admission.v1','passed':True,'job_id':'1a2c4c33d2c-49c7-1c268','source_manifest':receipt['source_manifest'],'original_checker_calls':1,'pair_cases':1936,'assertions':71762,'cases':result['complete_cases'],'whole_archive':pin(zb),'whole_members':35,'whole_sha_crc_eof_verified':True,'independent_saved_reader_pending':True,'repeated_science_by_this_metadata_check':0}
 put(R/'ROOT_FUNCTIONAL_ADMISSION.json',(json.dumps(summary,indent=2)+'\n').encode());print(json.dumps(summary))
if __name__=='__main__':main()
