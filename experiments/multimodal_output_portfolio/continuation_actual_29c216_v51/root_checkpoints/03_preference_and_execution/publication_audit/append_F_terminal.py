"""One authorized F terminal addition; copy bytes only, without source imports."""
from pathlib import Path
import gzip,hashlib,json,os
O=Path(__file__).resolve().parent
S=O.parent.parent/'root_fresh_encoder_placement_v2_execution'
CP='root_checkpoints/03_preference_and_execution/'
V='experiments/multimodal_output_portfolio/continuation_actual_29c216_v51/'
def enc(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def pin(x):return {'bytes':len(x),'sha256':hashlib.sha256(x).hexdigest(),'git_sha':hashlib.sha1(b'blob '+str(len(x)).encode()+b'\0'+x).hexdigest()}
def once(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():assert p.read_bytes()==b
 else:
  with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
names='''ACTUAL_STATUS04.original.json ACTUAL_STATUS05.original.json ACTUAL_LOGS02.original.json
TERMINAL_METADATA_READ.original.json TERMINAL_METADATA_READ02.original.json
TERMINAL_FILES_INFO01.original.json TERMINAL_SMALL_READ.original.json
ADMISSION_CHUNK00.original.json ADMISSION_CHUNK01.original.json
PERFORMANCE_READ_0.original.json PERFORMANCE_READ_1.original.json PERFORMANCE_SUMMARY.actual.json
terminal_decoded/INDEX.json terminal_decoded/RESULT.json
terminal_decoded/forward.DESKTOP_ADMISSION.json terminal_decoded/forward_once_v1.RECEIPT.json'''.split()
names+=['performance_decoded/SAMPLE_%04d.json'%i for i in range(21)]
rows=[]
for n in sorted(names):
 p=S/n;a=p.stat();b=p.read_bytes();c=p.stat()
 assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(c.st_dev,c.st_ino,c.st_size,c.st_mtime_ns,c.st_ctime_ns)
 assert len(b)==a.st_size
 rel=CP+'02_F_placement/actual/'+n;orig=O/'originals'/rel;once(orig,b)
 t=b.decode('utf-8');assert '\0'not in t;lines=len(t.splitlines());comp=lines>490 or len(b)>65536
 stored=gzip.compress(b,compresslevel=9,mtime=0)if comp else b
 sr=rel+'.gz'if comp else rel;dest=O/'publication_files'/sr;once(dest,stored)
 assert (gzip.decompress(stored)if comp else stored)==b
 rows.append({'publication_path':V+sr,'candidate_relative_path':sr,'local_path':str(dest),
 'original_snapshot':str(orig),'source_path':str(p),'source_stat':[a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns,a.st_mode],
 'role':'authorized_F_placement_terminal_original','original':pin(b),'stored':pin(stored),'mode':'100644',
 'is_text':not comp,'original_text_lines':lines,'added_text_lines':0 if comp else lines,
 'compression':'gzip_exact_roundtrip_mtime0'if comp else None})
once(O/'F_TERMINAL_SNAPSHOT.json',enc({'schema':'repo_audit.v51.checkpoint03.F-terminal.v1','files':rows,
 'archive_downloaded_here':False,'source_or_model_functions_executed':0,'scope':'Only the authorized terminal and complete performance-original set; prior running snapshots retained.'}))
print(json.dumps({'files':len(rows),'bytes':sum(x['stored']['bytes']for x in rows),'candidate_calls':0}))
