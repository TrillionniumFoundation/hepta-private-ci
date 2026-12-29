"""Recompute the earlier template experiment's aggregate charge from redacted counters."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import json,sys

PIN='9b6caa6726d8335c621ea49f60c47e9c59088420afba40499a7a170b28d5971f'
def calc(tools,record):
    sys.path.insert(0,str(tools))
    import capture,analyze
    data=capture.unpack(record.read_text())
    report=analyze.audit(data)
    capture.check(len(report['trials'])==10 and report['mode']=='local' and report['pin']==PIN,'prior series')
    table={}
    for arm in 'RT':
        use=[i for i,r in enumerate(report['trials']) if i>=2 and r['arm']==arm]
        capture.check(len(use)==4,'pairs')
        counts=Counter()
        rough=Counter()
        for i in use:
            r=report['trials'][i]
            counts.update(r['decomposition'])
            counts.update(actor_ns=r['counters']['actor_us']*1000,window_ns=r['counters']['window_ns'])
            for path in data['rows'][i]['clocks']:
                prev=0
                for key,point in zip(analyze.MARKS,path,strict=True):
                    rough[key]+=(sum(point)-prev)*analyze.TICK
                    prev=sum(point)
        mean={k:v/len(use) for k,v in counts.items()}
        ticks={k:v/len(use) for k,v in rough.items()}
        capture.check(sum(ticks.values())==sum(report['trials'][i]['last_four_clocks_ns'] for i in use)/4,'ticks')
        costs=['worker_B_ns','worker_B_to_B2_ns','worker_B2_to_C_ns','lane_reap_less_C_ns','driver_ns','builder_process_ns','cgroup_less_wait_driver_ns']
        capture.check(sum(mean[k] for k in costs)==mean['actor_ns'],'charge')
        table[arm]=dict(mean_ns=mean,raw_four_column_ticks_ns=ticks,
            zero_cost_residual_ns={k:mean['actor_ns']-mean[k] for k in costs if mean[k]>0},
            pairs=len(use),passes=sum(report['trials'][i]['counters']['window_ns']<=4_000_000_000 for i in use))
    return dict(summary=table,source_payload=report['input_digest'],prior=PIN,
                optimistic_cpu_ns=analyze.TARGET,qualification=False)
if __name__=='__main__':
    print(json.dumps(calc(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
