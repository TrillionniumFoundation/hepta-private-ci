"""Retain the completed same-binary test output and restricted, path-normalized sync records."""
import base64
import hashlib
import json
from pathlib import Path
import zlib

w=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step191a-journal'
out=w/'pair197extended'
def sha(b):
    return hashlib.sha256(b).hexdigest()
raw=(out/'calls.jsonl').read_bytes()
rows=list(map(json.loads,raw.splitlines()))
labels=[slot+'-'+('sync'if kind=='B'else'base')+'-'+str(i)for slot,kind in zip(['13','14','21','22','23','24'],'BABAAB')for i in (10,11,12)]
assert len(rows)==18 and [r['name']for r in rows]==labels[:len(rows)]
logs={}
for r in rows:
    f=out/(r['name']+'.log')
    assert f.is_file() and not f.is_symlink()
    content=f.read_bytes()
    assert sha(content)==r['log_sha256'] and len(content)==r['bytes']
    logs[r['name']]=content.decode()
    for t in r.get('syncs',[]):
        assert sha(t['calls'].encode())==t['view_sha256']
        file=out/(r['name']+'-thread.'+str(int(t['thread'])))
        assert file.is_file() and not file.is_symlink() and sha(file.read_bytes())==t['original_sha256']
assert (out/'calls.jsonl').read_bytes()==raw
data=json.dumps(dict(calls=raw.decode(),sha=sha(raw),logs=logs),sort_keys=True).encode()
assert not any(s in data for s in [b'/home/',b'/Users/'])
packed=base64.b64encode(zlib.compress(data,9))
print('seal',len(packed),sha(packed),len(data),sha(data))
print(packed.decode())
