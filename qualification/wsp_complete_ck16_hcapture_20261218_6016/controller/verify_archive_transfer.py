"""Validate immutable H file reads and restore exact original files; no NumPy/science."""
from pathlib import Path,PurePosixPath
import base64,hashlib,io,json,zipfile,time,resource
R=Path('/tmp/wsp601614-closed16-hcapture-preparation-20261218-v1')
start=time.monotonic();cpu=time.process_time()
def sha(b):return hashlib.sha256(b).hexdigest()
def obj(r):return r.get('structuredContent') or json.loads(next(x['text'] for x in r['content'] if x['type']=='text'))
info=obj(json.loads((R/'ARCHIVE_FILE_INFO.tool_response.json').read_bytes()))
assert info['size']==1057876 and info['sha256']=='c7868951c1863349ff2f25831b39457e10ebd0a27207b33755484717877e57a9'
pieces=[];ledger=[]
for i in range(17):
 name=f'chunk_{i:03d}.json';rec=json.loads((R/'archive_transfer'/name).read_bytes())
 if rec['response'].get('isError'):
  ledger.append({'index':i,'status':'FAILED_PRESERVED','path':name})
  name=f'chunk_{i:03d}_retry1.json';rec=json.loads((R/'archive_transfer'/name).read_bytes())
 assert not rec['response'].get('isError')
 x=obj(rec['response']);b=base64.b64decode(x['data_base64'],validate=True)
 assert rec['request']['expected_version']==x['version']==info['version']
 assert x['offset']==i*65536 and x['size']==info['size'] and x['next_offset']==x['offset']+len(b)
 assert len(b)==min(65536,info['size']-i*65536) and sha(b)==x['chunk_sha256']
 assert x['eof']==(i==16);pieces.append(b)
 ledger.append({'index':i,'status':'VERIFIED','path':name,'bytes':len(b),'chunk_sha256':sha(b)})
b=b''.join(pieces);assert len(b)==info['size'] and sha(b)==info['sha256']
p=R/Path(info['path']).name
with p.open('xb') as f:f.write(b)
with zipfile.ZipFile(io.BytesIO(b)) as z:
 m=json.loads(z.read('ALL_EVIDENCE_MANIFEST.json'));assert len(m['files'])==47
 assert len(z.namelist())==len(set(z.namelist()))==48 and set(z.namelist())=={x['path'] for x in m['files']}|{'ALL_EVIDENCE_MANIFEST.json'}
 for pin in m['files']:
  name=pin['path'];rel=PurePosixPath(name);assert not rel.is_absolute() and '..' not in rel.parts
  raw=z.read(name);assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256']
  out=R/'actual_originals'/name;out.parent.mkdir(parents=True,exist_ok=True)
  if out.exists():assert out.read_bytes()==raw
  else:
   with out.open('xb') as f:f.write(raw)
 with (R/'actual_originals/ALL_EVIDENCE_MANIFEST.json').open('xb') as f:f.write(z.read('ALL_EVIDENCE_MANIFEST.json'))
result={'status':'ALL_ORIGINAL_EVIDENCE_BYTES_VERIFIED','original_archive':{'path':str(p),'bytes':len(b),'sha256':sha(b),'remote_version':info['version']},
 'original_content_members_verified':47,'file_reads':18,'successful_chunks':17,'failed_reads':1,'ledger':ledger,
 'new_Actor':0,'new_DP':0,'new_optimizer':0,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
 'restored_combined2288':str(R/'actual_originals/output/COMBINED2288_PROTECTED_INPUTS.private.npz')}
with (R/'COMPLETE_READBACK_VERIFICATION.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({k:v for k,v in result.items() if k!='ledger'}))
