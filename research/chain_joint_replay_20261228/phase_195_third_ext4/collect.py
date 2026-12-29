"""Read only the observed 26-attempt #181 replication, retaining exact call output."""
from pathlib import Path
import json
import base64
import zlib
import hashlib

def sha(data):
    return hashlib.sha256(data).hexdigest()

w=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step191a-journal'
before=(w/'attempts.jsonl').read_bytes()
entries=[json.loads(r)for r in before.splitlines()]
expected=[f'{arm}-test-{i}' for i in range(13)for arm in (('wal','delete')if i%2 else ('delete','wal'))]
assert [r['label']for r in entries]==expected
logs={}
for r in entries:
    p=w/(r['label']+'.log')
    assert r['file']==p.name and not p.is_symlink() and p.is_file()
    raw=p.read_bytes()
    assert len(raw)==r['bytes'] and sha(raw)==r['output_sha256']
    logs[p.name]=raw.decode()
assert (w/'attempts.jsonl').read_bytes()==before
doc=dict(attempts=before.decode(),sha=sha(before),logs=logs)
data=json.dumps(doc,sort_keys=True).encode()
assert not any(t in data for t in [b'/home/',b'/Users/'])
archive=base64.b64encode(zlib.compress(data,9))
print('seal',len(archive),sha(archive),len(data),sha(data))
print(archive.decode())
