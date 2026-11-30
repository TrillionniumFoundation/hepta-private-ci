"""Compare each published delta with the fixed local snapshot."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT=Path(__file__).parent
BASE='https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/9a6c6e20f16e95bdd164accd1192723dc735abff/qualification/hcsn_prospective_walls_20261130/audit/'
paths=sorted((ROOT/'out').iterdir()) + [ROOT/'main_reread.json',ROOT/'reconstruct.py',ROOT/'check_local_snapshot.py']
def check(path):
    name=path.relative_to(ROOT).as_posix()
    with urllib.request.urlopen(BASE+name,timeout=18) as response:
        public=response.read()
    if public!=path.read_bytes():
        raise ValueError(name+' byte mismatch')
    return dict(file=name,bytes=len(public),sha256=hashlib.sha256(public).hexdigest())
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    print(json.dumps(list(pool.map(check,paths)),indent=2))
