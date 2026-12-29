import ast,json,zlib,base64,hashlib,re
from pathlib import Path
root=Path(__file__).resolve().parent; source=root.parent/'hcsn186';parent=root.parent
def put(n,b):
 p=root/n;p.parent.mkdir(exist_ok=True,parents=True)
 if p.exists() and p.read_bytes()!=b:raise ValueError(n)
 if not p.exists():p.write_bytes(b)
raw=next(t.value for t in ast.walk(ast.parse((source/'actual.py').read_text()))if isinstance(t,ast.Constant) and isinstance(t.value,str) and len(t.value)>12000)
d=json.loads(zlib.decompress(base64.b64decode(raw)))
inputs={}
for n,(h,t) in d.items():
 b=t.encode(); assert hashlib.sha256(b).hexdigest()==h
 if n.startswith('tools/'):
  git=hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()
  rows=[v for v in json.loads((parent/'delta183.json').read_bytes())['files'] if v['filename']==n]
  if rows:assert rows[0]['sha']==git
  inputs[n]=dict(blob=git,sha256=h,in_delta183=bool(rows))
 put(n,b)
for n in ['actual186.json','colab.json','reference.py']:put(n,(source/n).read_bytes())
put('hvp186.py',(parent/'cloud/hvp186.py').read_bytes())
put('inputs.json',(json.dumps(inputs,indent=2,sort_keys=True)+'\n').encode())
for key,n in [('rog-s186hvp','dispatch'),('rog-s186receipt','collect'),('desktop-s186actual','local')]:
 b=(parent/'logs'/f'{key}-succeeded.json').read_bytes()
 assert not re.search(rb'/(home|Users)/',b)
 put(n+'.json',b)
for p in ['tests.log','reference.log']:
 b=(source/p).read_bytes()
 assert hashlib.sha256(b).hexdigest() in (root/'local.json').read_text()
