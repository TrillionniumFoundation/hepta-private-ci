"""Public-data-only checks of the prior charge and SQL component records."""
from pathlib import Path
from hashlib import sha256
from statistics import mean
import json,sys
from prior import calc
from lookup import check

def run(repo,docs):
    old=repo/'research/hcsn_perf_actual_20261229/CAPTURE.txt'
    require=lambda k:json.loads((docs/k).read_bytes())
    check(calc(repo/'tools/hcsn/perfcharge_20261229',old)==require('PRIOR.json'),'prior')
    a=require('ASSEMBLY.json')
    b=require('INSTALL.json')
    check(b['source']==a['public'] and b['candidate']==a['trial'] and
          b['size']<a['sizes']['restore.py']<1<<20,'installer')
    check(a['prior_build']==sha256((repo/'tools/hcsn/perf_actual_20261229/build.py').read_bytes()).hexdigest(),'builder')
    for key in ('LOOKUP','ONEBIND'):
        r=require(key+'.json')
        check(r['component']=='sqlite3' and not r['agentd'] and not r['qualification'],'scope')
        check(r['migrations']==16 and r['required_names']==131 and r['controls']['comparisons']==108,'inventory')
        check(set(r['controls']['duplicate_first_classes'])=={'trigger','table'},'duplicate')
        t=r['timings']
        check(t['per_arm_per_pair']==64 and t['opens']==512 and len(t['pairs'])==4,'count')
        deltas=[p['candidate_ns']-p['reference_ns'] for p in t['pairs']]
        check(deltas==[p['delta_ns'] for p in t['pairs']] and t['mean_delta_ns']==mean(deltas),'delta')
    check(r['controls']['classes']==dict(missing=[None,None],wrong=['view','view']),'class')
    return dict(old_cpu_ns=round(require('PRIOR.json')['summary']['T']['mean_ns']['actor_ns']),
                assembly_tree=a['trial'],standalone_opens=1024,sql_pairs=8,agentd_measurements=0,
                qualification=False)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
