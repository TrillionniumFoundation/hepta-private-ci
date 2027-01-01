from pathlib import Path
import hashlib,json,zipfile,time
root=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/progress_tail_actual_rog_v1')
review=json.loads((root/'ARTIFACT_REVIEW.json').read_bytes())
def ident(p):
 b=p.read_bytes();return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
candidates=[]
for base in [root,*[p for p in root.iterdir() if p.is_dir()]]:
 p=base/'progress_tail_public_results.zip'
 if p.is_file():candidates.append(p)
assert len(candidates)==1, [str(p) for p in candidates]
archive=candidates[0];assert ident(archive)==review['public_archive']
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 names=z.namelist();assert len(names)==len(set(names))
 actual={}
 for name in names:
  b=z.read(name);v=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
  assert v==ident(root/'public_review'/name)==review['public_members'][name]
  actual[name]=v
assert actual==review['public_members']
out=root.parents[1]/'natural_inputs/progress_tail_actual_review_v1'
out.mkdir(parents=True,exist_ok=True)
result=dict(schema='hepta.independent-progress-tail-archive-readback.v1',passed=True,archive_path=str(archive),archive=ident(archive),members=actual,crc_passed=True,scientific_reexecution=False,model_calls=0,native_calls=0)
p=out/'ARCHIVE_READBACK_V1.json'
with p.open('xb') as f:f.write((json.dumps(result,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps(dict(path=str(p),**ident(p))))