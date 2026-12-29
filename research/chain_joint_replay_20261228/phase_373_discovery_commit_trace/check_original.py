"""Check hashes against the private source archive. No application execution."""
from pathlib import Path
from runpy import run_path
import sys,re
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
v['check'](len(sys.argv)==2,'expected original run directory')
parent=Path(sys.argv[1])
d=v['load']()
v['review'](d)
def compare(k,obs):
    v['check'](Path(k).name==k,'name')
    raw=(parent/k).read_bytes()
    v['check'](obs['bytes']==len(raw) and v['sha'](raw)==obs['sha256'],k)
    return raw
raw=compare('run.log',d['receipt'])
norm=re.sub(r"(thread '[^\n']*' )\(\d+\)",r'\1(thread)',raw.decode())
v['check'](d['trace']==norm,'original trace')
for item in d['logs']:compare(item['log'],item)
print('OK matched',len(d['logs']),'build/preflight logs and raw transcript.')
