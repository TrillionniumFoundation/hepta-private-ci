from pathlib import Path
import json,hashlib
r=Path('/home/qian-qi/hepta-cell-closure-ca1a-imported-count-native-chain-gate-20261208-v5b/actual-count-chain')
records=[]
for p in sorted(r.rglob('*')):
 if not p.is_file() or p.is_symlink():continue
 rel=p.relative_to(r).as_posix()
 if '/package/' in rel or rel.startswith(('data/','independent-control/')):continue
 b=p.read_bytes();d={'path':rel,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
 if p.name in ('TERMINAL.json','ADMITTED.json','PREPARATION.json','ABANDONED.json','CHAIN.json','LIVE-REVOCATION.json') and len(b)<8000:d['body']=b.decode()
 records.append(d)
print(json.dumps({'realm':str(r),'files':records},sort_keys=True),flush=True)

p=Path('/home/qian-qi/hepta-cell-closure-ca1a-imported-count-native-chain-gate-20261208-v5b')
for name in ['TEST-0.stderr','TEST-1.stderr']:
 print(json.dumps({'path':str(p/name),'tail':(p/name).read_text()[-15000:]},sort_keys=True),flush=True)

