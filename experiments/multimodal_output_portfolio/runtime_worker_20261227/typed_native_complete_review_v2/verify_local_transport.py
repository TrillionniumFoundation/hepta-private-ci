"""Verify saved h-read responses, compact ZIPs, exact sources and normal streams.
Standard library only. No host contact or scientific source import.
"""
import base64, hashlib, json, stat, zipfile
from pathlib import Path, PurePosixPath
BASE=Path('/workspace/scratch/29c21622cfa1')
OUT=Path(__file__).resolve().parent
PINS={
'v1':(421954,'a869275fc0ec9aa994c7589adc1dd9688dc7ae00ff1647e541d6301d4b8d04dc',25,'1a2b645b8d7-d253-3b195',1,269,7448,'568371840b472e08fc5ab1f8d9060f98cdc1a19905e695dca31c0f35e215beaa'),
'v2':(650246,'6a3459982ac2f89ca556042758aba640d2cef1b9eb0097b3d77aa17e91f15796',30,'1a2b64c2132-d253-3b20e',0,268,9167,'bbb9c01d9bd55ed77269997bb6e4e879f6dd0d1a89fe5b0ff16d103130138614')}
def identity(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():assert p.read_bytes()==b,('Existing original differs',str(p))
 else:
  with p.open('xb') as f:f.write(b)
 assert p.read_bytes()==b
def unwrap(raw):
 o=json.loads(raw)
 if 'content' in o:
  assert not o.get('isError');t=[c['text'] for c in o['content'] if c['type']=='text'];assert len(t)==1;o=json.loads(t[0])
 return o
def binary(raw):
 o=unwrap(raw);b=base64.b64decode(o['data_base64'],validate=True)
 assert hashlib.sha256(b).hexdigest()==o['chunk_sha256'] and o['next_offset']==o['offset']+len(b)
 return o,b
def run(label):
 size,sha,nmember,job,exitcode,stdout,ncheck,mfsha=PINS[label]
 src=BASE/('repo_audit_runtime_v3_typed_'+label);out=OUT/label
 remote='/home/qian-qi/work/ndu-runtime-v3-typed-readonly-29c21622-20261227-'+label
 name='first_readback_'+label+'.original.zip';chunks=sorted((src/'transport_chunks').glob('CHUNK_*.tool.json'))
 assert len(chunks)==(size+65535)//65536
 data=bytearray();version=None;chunk_rows=[]
 for i,p in enumerate(chunks):
  assert p.name=='CHUNK_%03d.tool.json'%i
  raw=p.read_bytes();o,b=binary(raw)
  assert o['path']==remote+'/'+name and o['offset']==len(data) and o['size']==size
  if version is None:version=o['version']
  assert o['version']==version;data.extend(b);assert o['eof']==(len(data)==size)
  chunk_rows.append({'path':str(p),'tool_identity':identity(raw),'offset':o['offset'],'next_offset':o['next_offset'],'chunk_sha256':o['chunk_sha256']})
 data=bytes(data);assert identity(data)=={'bytes':size,'sha256':sha};save(out/name,data)
 members=[]
 with zipfile.ZipFile(out/name) as z:
  infos=z.infolist();names=[i.filename for i in infos];assert len(names)==nmember==len(set(names))
  mf=json.loads(z.read('FILE_MANIFEST.json'))['files'];assert set(names)==set(mf)|{'FILE_MANIFEST.json'}
  for i in infos:
   n=i.filename;p=PurePosixPath(n)
   assert not p.is_absolute() and '..' not in p.parts and '\\' not in n and not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16)
   b=z.read(i);assert len(b)==i.file_size
   if n!='FILE_MANIFEST.json':assert identity(b)==mf[n]
   save(out/'originals'/n,b);members.append({'name':n,**identity(b),'CRC32':'%08x'%i.CRC})
 process=json.loads((out/'originals/PROCESS.json').read_bytes());checks=json.loads((out/'originals/ALL_CHECKS.json').read_bytes())
 assert process['audit_normal_job_id']==job and process['new_scientific_calls']==0 and len(checks['checks'])==ncheck
 status=unwrap((src/'OPERATOR_STATUS.tool.json').read_bytes());logs=unwrap((src/'OPERATOR_LOGS.tool.json').read_bytes())
 assert status['job_id']==logs['job_id']==job and status['exit_code']==exitcode
 assert status['state']==('succeeded' if exitcode==0 else 'failed')
 assert all(status[k] for k in ('output_complete','output_durable','terminal_publication_confirmed'))
 assert not any(status[k] for k in ('automatic_retry','timed_out','cancelled'))
 for k,s in [('stdout',stdout),('stderr',0)]:
  r=logs[k];b=bytes.fromhex(r['bytes_hex']);assert len(b)==r['size']==r['next_offset']==s and r['offset']==0 and r['eof']
  assert b==r['text'].encode() and status['log_bytes'][k]=={'seen':s,'stored':s}
  assert status['log_synced'][k] and not status['log_truncated'][k] and status['log_errors'][k] is None
  save(out/('NORMAL_'+k.upper()+'.original.bin'),b)
 mfraw=(src/'source/SOURCE_MANIFEST.json').read_bytes();assert hashlib.sha256(mfraw).hexdigest()==mfsha
 smf=json.loads(mfraw)['files']
 for n,pin in smf.items():assert identity((src/'source'/n).read_bytes())==pin
 if label=='v2':
  assert process['passed'] and process['error'] is None and checks['passed'] and all(c['passed'] for c in checks['checks'])
  for tool,n in [('PROCESS_READ.tool.json','PROCESS.json'),('RESULT_READ.tool.json','READBACK_RESULT.json')]:
   o,b=binary((src/tool).read_bytes());assert o['offset']==0 and o['eof'] and o['next_offset']==o['size'] and b==(out/'originals'/n).read_bytes()
  o,b=binary((src/'RECEIPT_READ.tool.json').read_bytes());r=json.loads(b)
  assert r['passed'] and r['archive']=={'path':remote+'/'+name,'bytes':size,'sha256':sha,'members':nmember}
  save(out/'RECEIPT.original.json',b)
 else:
  assert not process['passed'] and not checks['passed'] and process['error']['type']=='ValueError'
  assert process['error']['message']=='Readonly check: scalar coefficient/increment originals 2'
 report={'schema':'ndu.runtime-typed-compact-local-transport.v1','passed_transport':True,'audit_passed':label=='v2','audit_job':job,'archive':{'remote':remote+'/'+name,'local':str(out/name),**identity(data)},'remote_version':version,'chunks':chunk_rows,'members':members,'member_count':nmember,'audit_checks':ncheck,'source_manifest':identity(mfraw),'source_files_including_manifest':len(smf)+1,'normal_stdout_bytes':stdout,'normal_stderr_bytes':0,'new_scientific_or_remote_calls':0,'start_reconciliation':'V2 START is retained MCP timeout, job recovered from fixed-owned PROCESS and matched to normal terminal; no fabricated successful START.'}
 save(OUT/('LOCAL_TRANSPORT_REVIEW_'+label.upper()+'.json'),(json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
 print(json.dumps({'label':label,'transport_passed':True,'audit_passed':label=='v2','members':nmember,'checks':ncheck,'archive_sha256':sha}))
if __name__=='__main__':
 for label in ('v1','v2'):run(label)
