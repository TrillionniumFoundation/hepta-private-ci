"""Only text/AST assembly. No candidate import or numerical execution."""
import ast,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
files={p.name:{'bytes':len(p.read_bytes()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
       for p in sorted((root/'science').glob('*.py'))}
body='''"""Closed-source GPU scientific bootstrap; independent after-image original."""
import os,sys,json,hashlib,runpy
from pathlib import Path
EXPECTED = '''+repr(files)+'''
def need(v,c):
 if not v:raise ValueError(c)
private=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
bundle=json.loads((private/'SCIENCE_SOURCES.json').read_bytes())
need(set(bundle)==set(EXPECTED),'Exact reviewed source closure')
root=Path.cwd()/'science_source';root.mkdir(mode=0o700,exist_ok=False)
for name,expected in EXPECTED.items():
 raw=bundle[name]['text'].encode('utf8')
 need(len(raw)==expected['bytes'] and hashlib.sha256(raw).hexdigest()==expected['sha256'],'Whole source bytes')
 fd=os.open(root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 need((root/name).read_bytes()==raw,'Whole installed source readback')
sys.path.insert(0,str(root))
try:runpy.run_path(str(root/'run_gpu_encoder.py'),run_name='__main__')
finally:
 after={}
 for name,expected in EXPECTED.items():
  raw=(root/name).read_bytes();after[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
 report={'schema':'ndu.gpu-encoder.source-after.v1','passed':after==EXPECTED,'files':after}
 with open(Path.cwd()/'GPU_SOURCE_AFTER.json','x') as f:
  json.dump(report,f,sort_keys=True,separators=(',',':'));f.flush();os.fsync(f.fileno())
 need(after==EXPECTED,'All source after-images')
'''
ast.parse(body)
(root/'protocol/gpu_science_bootstrap.py').write_text(body)
(root/'SCIENCE_SOURCES_MANIFEST.json').write_text(json.dumps(files,sort_keys=True,indent=2)+'\n')
print(json.dumps({'files':len(files),'bootstrap_bytes':len(body),'candidate_imported':False}))
