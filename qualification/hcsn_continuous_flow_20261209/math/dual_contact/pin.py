import hashlib,json
from pathlib import Path
H=Path(__file__).resolve().parent
D=json.loads((H.parent/'hx_sequence/SOURCE_MANIFEST.json').read_text())['files']
paths=['train.py','PROTOCOL.md','pin.py']+['../hx_sequence/'+name if not name.startswith('../') else name for name in D]
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
for k,v in D.items():assert sha(H.parent/'hx_sequence'/k)==v
f=H/'SOURCE_MANIFEST.json'
with f.open('x') as w:json.dump(dict(files={k:sha(H/k) for k in paths}),w,indent=2)
print(sha(f))
