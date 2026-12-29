"""Read completed attempt errors only from own #202 run."""
import json,hashlib
from pathlib import Path
base=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step202-client'
for line in (base/'attempts.jsonl').read_text().splitlines():
    row=json.loads(line)
    if row['rc']==0: continue
    assert row['file']==row['label']+'.log' and row['label']in [f'client-test-{i}'for i in range(14)]
    p=base/row['file']
    assert p.is_file() and not p.is_symlink()
    data=p.read_bytes()
    assert hashlib.sha256(data).hexdigest()==row['output_sha256']
    print(row['file'],data.decode()[:1300])
