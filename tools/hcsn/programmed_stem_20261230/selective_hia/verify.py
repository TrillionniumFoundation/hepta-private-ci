"""Check the public projection, without asserting issuer authentication."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import subprocess

HERE=Path(__file__).resolve().parent


def check(x):
    if not x:
        raise RuntimeError('inconsistent selective-HIA evidence')


def verify():
    def load(name):
        return json.loads((HERE/(name+'.json')).read_bytes())
    def tag(f):
        return sha256((HERE/f).read_bytes()).hexdigest()
    a=load('NATIVE')
    replay=load('REPLAY')
    for k,p in [('objective','goal'),('cost','cost'),('workload','workload')]:
        check(a[k]==tag(p+'.json'))
    check(a['native'] and not a['adopted'] and a['outcome']=='unchanged')
    check(subprocess.check_output([sys.executable,'-B',str(HERE/'workload.py')])==(HERE/'workload.json').read_bytes())
    for k,v in a['notes'].items():
        check(tag(k+'.json')==replay['pins'][k])
        check(v['completed_cases']==replay['workload']==480 and v['mismatched']==0 and v['measured_calls']==1920)
        check(v['codegen']=='hia-direct' and not v['llvm'] and not v['external_assembler'])
        statuses={key:{r['claim']:r['status'] for r in item['checks']} for key,item in v['ver'].items()}
        check(statuses['canonical_lowering']==dict(core_admission='proved',lowering_refinement='unsupported'))
        check(statuses['emitted_native']==dict(encoding_check='proved',lowering_refinement='proved'))
        if k=='fast':
            check(statuses['core_equivalence']['behavior_equivalence']=='proved')
    results=load('EMPIRICAL')
    for trace,part in zip(results,load('PARTITION'),strict=True):
        check(all(trace[key]==value for key,value in part.items()))
        check(trace['report_complete'] and trace['planned_workload_complete'])
        check(not trace['adopted'] and trace['outcome']=='unchanged')
    check(len(results)==7 and sum(r['cases'] for r in results)==replay['unique']==3391)
    check(sum(r['total'] for r in results)==replay['rows']==10200)
    check(len({r['evaluation'] for r in results})==7)
    print('consistent')


if __name__=='__main__':
    verify()
