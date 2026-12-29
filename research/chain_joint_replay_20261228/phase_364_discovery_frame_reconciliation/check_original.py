"""Optional read-only check against the original case362 folder."""
from pathlib import Path
from runpy import run_path
import sys,re,json
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
d=v['load']()
v['review'](d)
check=v['check']
root=Path(sys.argv[1]).resolve(strict=True)
for name in ('freeze.json','runs.jsonl'):
    check((root/name).read_bytes()==d['reports'][name].encode(),name)
for row in map(json.loads,d['reports']['runs.jsonl'].splitlines()):
    name=row['log']
    check(re.fullmatch(r'(forward|reverse)[234]\.log',name),'name')
    b=(root/name).read_bytes()
    check(v['sha'](b)==row['hash']==row['raw'],'source log')
    ids={}
    def ordinal(m):
        return 'consumer pid='+str(ids.setdefault(m[1],len(ids)+1))
    log=re.sub(r'consumer pid=(\d+)',ordinal,b.decode())
    check(log==d['logs'][name]['text']and len(b)==d['logs'][name]['bytes'],'normalized observations')
print('OK six files, six original hashes, frozen list and exit records.')
