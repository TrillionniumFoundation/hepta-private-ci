"""Check hashes against the private source archive. No application execution."""
from pathlib import Path
from runpy import run_path
import sys,re
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
v['check'](len(sys.argv)==2,'expected original run directory')
data=v['load']()
v['review'](data)
for name,d in [('step373',data['reference']),('step376',data)]:
    p=Path(sys.argv[1])/name
    def compare(k,obs):
        v['check'](Path(k).name==k,'filename')
        raw=(p/k).read_bytes()
        v['check'](obs['bytes']==len(raw) and v['sha'](raw)==obs['sha256'],k)
        return raw
    raw=compare('run.log',d['receipt'])
    clean=re.sub(r"(thread '[^\n']*' )\(\d+\)",r'\1(thread)',raw.decode())
    v['check'](d['trace']==clean,'raw trace')
    if name=='step376':
        for isolated in d['units']['results']: compare('position-'+str(isolated['position'])+'.log',isolated)
    for item in d['logs']:compare(item['log'],item)
    print(name,'matched raw trace and',len(d['logs']),'build or test logs.')
