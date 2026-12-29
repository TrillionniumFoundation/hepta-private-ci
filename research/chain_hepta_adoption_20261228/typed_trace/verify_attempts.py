"""Verify P399 local setup attempts without compiling or executing model code."""
from hashlib import sha256
from pathlib import Path
import json

P=Path(__file__).resolve().parent

def check(ok,label):
    if not ok:raise ValueError(label)

def h(p):
    return sha256((P/p).read_bytes()).hexdigest()

def read(name):
    return json.loads((P/name).read_bytes())

def run():
    baseline=read('native392.json')
    first=read('native399.json')
    check(first['launcher']==h('pen_owner399.py')=='842996f56b9063b2dcaa76571dea40a5992d87cd6815d841898b08b51c7b09de','original driver')
    check(first['failure']=='TypeError' and first['file']=='pen_owner399.py' and
          first['line']==45 and not first['complete'] and 'external' not in first,'initial stop')
    before=(P/'pen_owner399.py').read_text()
    after=(P/'pen_owner399b.py').read_text()
    check(before.replace('root=ws[B]','root=ws/B').replace('NAME+".py"','NAME+"b.py"')==after,
          'corrected workspace path and self name only')
    for field in ('upstream','upstream_files','upstream_plan','upstream_source','preflight','lock_after'):
        check(first[field]==baseline[field],'previous inputs '+field)
    return dict(first_attempt_sha256=h('native399.json'),stage='workspace path before building neuron',
        result=first['failure'],executed_client=False,corrected_driver_sha256=h('pen_owner399b.py'),
        common_upstream=baseline['upstream'], source_sha256=h('pen_owner399.rs'))

if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
