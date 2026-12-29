"""Check public coverage and linkage without reading data or running model inference."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
from native_guard import HERE,OUT,ASSEMBLY,RESULT,check,digest
from prefix import BUDGET,PLAN,CROSS

DATA={'ett':(669,42,28098),'bike':(668,21,14028),'pm':(1726,3,4939)}


def equal(first,second):
    fields=['assembly','artifact','reference','code','fixtures','post_hoc','native_projection',
            'host_ledger','reran_network','production']
    check(all(first[k]==second[k] for k in fields),'same native artifact')
    for name,table in first['panels'].items():
        for key,s in table.items():
            target=second['panels'][name][key]
            check(all(s[k]==target[k] for k in s if k not in ('vm_calls','vm_steps')),'native linkage')
            check(target['vm_calls']==s['native_calls'] and target['vm_steps']==s['derived_steps'],'VM')


def audit(folder,full=None):
    def read(file):return json.loads((folder/file).read_bytes())
    result=read('RESULT.json')
    native=read('NATIVE.json')
    timing=read('TIMING.json')
    check(result['plan']==PLAN==digest(folder/'PLAN.md') and result['linked']==CROSS and
          result['guard']==digest(HERE/'guard.py') and result['code']==digest(HERE/'prefix.py') and
          native['reference']==RESULT==digest(folder/'RESULT.json'),'pins')
    check(native['code']==digest(HERE/'native_guard.py') and
          native['assembly']==ASSEMBLY==digest(HERE/'guard.hepta')==native['artifact']['assembly'] and
          timing['code']==digest(HERE/'cost.py') and timing['native']==digest(folder/'NATIVE.json'),'kernel')
    if full is not None:
        other=json.loads(full.read_bytes())
        equal(native,other)
        native=other
    all_steps=full is not None
    check(native['all_vm']==all_steps,'VM scope')
    counts=Counter()
    use=Counter()
    timing_totals={}
    observed=prefixes=0
    for key,(n,d,ok) in DATA.items():
        panel=result['panels'][key]
        names=['ema','cov','reset']+(['hourly','combined','surrogate'] if key=='pm' else [])
        check(panel['arms']==names+['physical'] and len(panel['counts'])==d and sum(panel['counts'])==ok,
              'arms')
        observed+=ok
        for i,kind in enumerate(['without_physical','with_physical']):
            v=panel['mixtures'][kind]['audit']
            check(v['k']==len(names)+i and v['bound']==2*math.log(v['k']) and
                  v['largest_prefix_excess']<=v['bound'] and v['valid_prefixes']==ok,'mixture')
        for name in names:
            s=native['panels'][key][name]
            r=panel['guarded'][name]
            check(r['verified_exact'] and r['issued']==n*d and r['valid_prefixes']==ok and
                  r['largest_prefix_excess']<=BUDGET and s['prediction']==r['score']['digest'],'prefix')
            prefixes+=ok
            check(len(s['breakdown'])==d and all(sum(v.values())==n for v in s['breakdown']),'lanes')
            total=Counter()
            for v in s['breakdown']:total.update(v)
            check(total==s['total'] and total['returned']==r['at_anchor_after_limit'] and
                  total['partial']+total['returned']==r['limited'],'approvals')
            use.update(total)
            check(s['native_calls']==n*d and s['vm_calls']==d*(n if all_steps else 2) and
                  s['input_output_bytes']==40*n*d and s['derived_steps']<=2236*n*d,'cost')
            for k in native['totals']:counts[k]+=s[k]
            for mode,measure in timing['measurements'][key][name].items():
                check(measure['calls']==n*d and measure['wall_ns']>0 and measure['cpu_ns']>0,'timing')
                tally=timing_totals.setdefault(mode,Counter())
                for k in ['calls','cpu_ns','wall_ns']:tally[k]+=measure[k]
    check(timing_totals==timing['totals'] and counts==native['totals'],'totals')
    return dict(verified=True,observed=observed,prefixes=prefixes,total=use,steps=counts,all_vm=all_steps)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full',type=Path)
    print(json.dumps(audit(OUT,parser.parse_args().full),indent=2,sort_keys=True))
