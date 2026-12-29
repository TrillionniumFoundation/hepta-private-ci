import json,hashlib,zlib,base64,re
from pathlib import Path
d=Path(__file__).resolve().parent
p=d.parent
f=['normal185-published.json','replica188-published.json','normalbuild185/linked185.json','bridge194/first/linked194.json','bridge194/first/checked.json','bridge194/archives194.json','bridge194/compare.py','bridge194/registry.py','bridge194/prepare.py','bridge194/first/recover.py','bridge194/first/start.py','bridge194/second/start.py','bridge194/build.py','bridge194/second.py','bridge194/pair.py','compat166/registry.json','compat166/replica-cli_only_166-raw.json','normalbuild185/pins185.json','ordinary185/plan.json','ordinary185/check.py']
f+=['bridge194/'+s+'/'+n for s in ['first','second']for n in ['built.json','exchange106.py','relay106.py','verify106.py','cli_only_194-raw.json','cli_only_194-verified.json']]
f+=[str(a.relative_to(p))for a in sorted((p/'logs').glob('rog-s194*.json'))]
data={k:(p/k).read_bytes().decode()for k in f}
assert not any(re.search(r'/(home|Users)/[A-Za-z0-9_.-]',s)for s in data.values())
raw=base64.b64encode(zlib.compress(json.dumps(data,sort_keys=True).encode(),9))
dest=d/'evidence.zb64'
if dest.exists():assert dest.read_bytes()==raw
else:dest.write_bytes(raw)
print(len(data),len(raw),hashlib.sha256(raw).hexdigest())
