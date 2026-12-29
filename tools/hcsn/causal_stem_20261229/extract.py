"""Extract two retrospective slices from the pinned source commit in protocol.md."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

raw = Path(sys.argv[1]).read_bytes()
assertion = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
if assertion != '55658d07b47b2de6a8119ce8d83202ea327ce2e0':
    raise ValueError('source identity')
groups = defaultdict(dict)
for repo,pages in json.loads(raw).items():
    for page in pages:
        for run,job,stamp,conclusion in page:
            if conclusion in ('success','failure'):
                record = (stamp,int(conclusion=='success'))
                stored = groups[repo,job].setdefault(run,record)
                if stored != record:
                    raise ValueError('inconsistent outcome')
used = set()
for length,name in [(16,'panel.json'),(8,'reserve.json')]:
    rows = []
    for (repo,job),g in sorted(groups.items()):
        if (repo,job) in used:
            continue
        events = sorted((t,r,y) for r,(t,y) in g.items())[-length:]
        if len(set(e[0] for e in events)) == length:
            used.add((repo,job))
            rows.append(dict(repo=repo,workflow=job,events=events))
    path=Path(name)
    expected=json.dumps(rows,separators=(',',':')).encode()
    if path.exists():
        if path.read_bytes()!=expected:
            raise ValueError('slice differs')
    else:
        with path.open('xb') as f:
            f.write(expected)
    print(name,len(rows))
