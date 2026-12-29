"""Append the one authorized completed QP result set; source-free byte metadata only."""
from pathlib import Path
import base64,gzip,hashlib,json,os,zipfile
O=Path(__file__).resolve().parent
B=O.parent.parent
S=B/'root_joint_allocation_exact_execution_v1'
CP='root_checkpoints/03_preference_and_execution/'
V='experiments/multimodal_output_portfolio/continuation_actual_29c216_v51/'

def enc(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def pin(x):return {'bytes':len(x),'sha256':hashlib.sha256(x).hexdigest(),'git_sha':hashlib.sha1(b'blob '+str(len(x)).encode()+b'\0'+x).hexdigest()}
def once(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():assert p.read_bytes()==b
 else:
  with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def unwrap(x):
 if isinstance(x,dict) and x.get('status')=='fulfilled' and 'value'in x:return unwrap(x['value'])
 if isinstance(x,dict) and 'content'in x:
  assert x.get('isError') is not True
  t=[a['text'] for a in x['content'] if a.get('type')=='text'];assert len(t)==1
  return json.loads(t[0])
 return x
rows=[];chunks=[];version=None;transport=[]
for p in sorted((S/'archive_chunks').glob('*.json')):
 raw=p.read_bytes();v=unwrap(json.loads(raw));b=base64.b64decode(v['data_base64'],validate=True)
 assert hashlib.sha256(b).hexdigest()==v['chunk_sha256']
 assert v['offset']==sum(map(len,chunks)) and v['next_offset']==v['offset']+len(b)
 if version is None:version=v['version']
 assert v['version']==version and v['size']==1193983
 chunks.append(b);transport.append({'source_path':str(p),'original':pin(raw),'offset':v['offset'],
 'next_offset':v['next_offset'],'version':v['version'],'chunk_sha256':v['chunk_sha256'],'eof':v['eof']})
assert len(chunks)==19 and all(not x['eof'] for x in transport[:-1]) and transport[-1]['eof'] is True
archive=(S/'ACTUAL_ORIGINALS.zip').read_bytes()
assert b''.join(chunks)==archive
assert pin(archive)['sha256']=='c6c2edd634c78db0044dac18480b022491e521922cbd10aee6af5f9339e12b61'
inventory=[]
with zipfile.ZipFile(S/'ACTUAL_ORIGINALS.zip') as z:
 assert len(z.infolist())==42 and len(z.namelist())==len(set(z.namelist()))
 for i in z.infolist():
  with z.open(i) as f:raw=f.read(i.file_size+1);assert f.read(1)==b''
  assert len(raw)==i.file_size
  inventory.append({'name':i.filename,**pin(raw),'CRC32':i.CRC})
review=json.loads((S/'ROOT_READBACK_REVIEW.json').read_bytes())
assert review['passed'] is True and review['complete_members']==42 and review['complete_records']==34
assert review['archive']=={k:pin(archive)[k] for k in ('bytes','sha256')}
assert review['saved_reader_source_imports_or_solver_calls']==0
names=['ACTUAL_STATUS01.original.json','ACTUAL_LOGS01.original.json','ACTUAL_ORIGINALS.zip',
 'ARCHIVE_INFO01.original.json','ROOT_READBACK_REVIEW.json','TERMINAL_READ.original.json','VERIFY_SAVED_ORIGINALS.py',
 'terminal_decoded/RESULT.json','terminal_decoded/RECEIPT.json','terminal_decoded/PROCESS.json','terminal_decoded/ARCHIVE_REPORT.json']
for n in names:
 p=S/n;a=p.stat();raw=p.read_bytes();b=p.stat()
 assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns)
 assert len(raw)==a.st_size
 rel=CP+'05_exact_allocation/actual/'+n;original=O/'originals'/rel;once(original,raw)
 try:t=raw.decode('utf-8');ist='\0'not in t
 except UnicodeDecodeError:t='';ist=False
 lines=len(t.splitlines()) if ist else None;compressed=ist and (lines>490 or len(raw)>65536)
 saved=gzip.compress(raw,compresslevel=9,mtime=0) if compressed else raw
 sr=rel+'.gz'if compressed else rel;dest=O/'publication_files'/sr;once(dest,saved)
 assert (gzip.decompress(saved)if compressed else saved)==raw
 rows.append({'publication_path':V+sr,'candidate_relative_path':sr,'local_path':str(dest),
 'original_snapshot':str(original),'source_path':str(p),'source_stat':[a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns,a.st_mode],
 'role':'completed_QP_actual_original','original':pin(raw),'stored':pin(saved),'mode':'100644','is_text':ist and not compressed,
 'original_text_lines':lines,'added_text_lines':lines if ist and not compressed else 0,
 'compression':'gzip_exact_roundtrip_mtime0'if compressed else None})
out={'schema':'repo_audit.v51.checkpoint03.QP-completed-snapshot.v1','files':rows,
 'full_archive':pin(archive),'members':inventory,'transport_chunks':transport,
 'transport_chunks_published':False,'transport_scope':'19 exact transport envelopes omitted as redundant after complete archive byte equality and fixed-version SHA/EOF verification; local originals retained.',
 'root_saved_semantic_review':pin((S/'ROOT_READBACK_REVIEW.json').read_bytes()),
 'this_task_solver_or_verifier_calls':0,'this_task_H_ref_calls':0}
once(O/'QP_TERMINAL_SNAPSHOT.json',enc(out))
print(json.dumps({'files':len(rows),'members':len(inventory),'transport_chunks':len(chunks),'root_saved_review_passed':review['passed']},sort_keys=True))
