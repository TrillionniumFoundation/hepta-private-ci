import sys,json,hashlib,tarfile
from pathlib import Path
p=json.load(sys.stdin)
root=Path('/private/tmp/hepta-p15-alias-independent-review-d01ae8c518bc-v1')
tar=Path(str(root)+'.tar.gz')
if root.exists() or tar.exists(): raise RuntimeError('create-only')
def sha(b): return hashlib.sha256(b).hexdigest()
frozen=[]
for f in p['sources']:
 b=Path(f['path']).read_bytes()
 if len(b)!=f['size'] or sha(b)!=f['sha256']: raise RuntimeError('source changed '+f['path'])
 frozen.append((f,b))
root.mkdir()
def put(path,b):
 q=root/path; q.parent.mkdir(parents=True,exist_ok=True)
 with q.open('xb') as out: out.write(b)
put('P15_ALIAS_OBSERVABILITY_INDEPENDENT_REVIEW_20261221_ZH.md',p['report'].encode())
put('package_review.py',p['script'].encode())
put('SOURCE_READ_PINS.json',(json.dumps({'schema':'p15-alias-independent-source-pins-v1','sources':p['sources'],'scientific_runs':0,'alias_groups_recomputed':0,'scope':'static algebra/source review only'},ensure_ascii=False,indent=2)+'\n').encode())
for f,b in frozen: put('sources/'+f['relative_path'],b)
entries=[]
for f in sorted(root.rglob('*')):
 if f.is_file():
  b=f.read_bytes(); entries.append({'path':f.relative_to(root).as_posix(),'bytes':len(b),'sha256':sha(b)})
put('MANIFEST.json',(json.dumps({'schema':'p15-alias-independent-review-package-v1','files':entries},indent=2)+'\n').encode())
with tarfile.open(tar,'x:gz') as t:
 for f in sorted(root.rglob('*')):
  if f.is_file(): t.add(f,arcname=f.relative_to(root.parent).as_posix(),recursive=False)
with tarfile.open(tar,'r:gz') as t:
 files=t.getmembers()
 if len(files)!=len(entries)+1 or any(not f.isfile() for f in files): raise RuntimeError('tar members')
 for f in files:
  a=t.extractfile(f).read(); b=(root.parent/f.name).read_bytes()
  if a!=b: raise RuntimeError('tar mismatch')
for name in ['MANIFEST.json','SOURCE_READ_PINS.json']: json.loads((root/name).read_text())
r=(root/'P15_ALIAS_OBSERVABILITY_INDEPENDENT_REVIEW_20261221_ZH.md').read_bytes()
tb=tar.read_bytes()
result={'status':'PASS_SELECTED_INPUT_AND_PACKAGE_BYTES_ONLY','archive':str(tar),'archive_bytes':len(tb),'archive_sha256':sha(tb),'regular_members':len(files),'report_bytes':len(r),'report_sha256':sha(r),'manifest_sha256':sha((root/'MANIFEST.json').read_bytes()),'sources':len(frozen),'scientific_runs':0}
with Path(str(root)+'-receipt.json').open('x') as out: json.dump(result,out,indent=2); out.write('\n')
print(json.dumps(result,indent=2))
