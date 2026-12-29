"""Check the reviewer on explicit synthetic counters only."""
from copy import deepcopy
import json
import score_strict as a
def test():
    r=[[1,300,120,0,5],[1,300,80,0,5],[1,200,120,0,5],[1,200,80,0,5]]
    image=dict(seed_bytes=614400,migrations=16,arms=a.ARMS,ns=a.UNITS,agentd=False,qualification=False,queries=1024,direct_checks=655,
               oracle_controls=28,per_arm_per_block=64,sql_bytes=1,series_ns=[deepcopy(r) for _ in range(4)])
    doc=dict(seed_sqlite='SQLx via Rust',qualification=False,agentd=False,source=a.SOURCE,pin=a.PIN,compile_exit=0,measure_exit=0,result=image,
             libraries=dict.fromkeys(['sha2','codex_hepta_contracts','sqlx','serde_json','rustix','tokio'],'example'))
    out=a.summarize(doc)
    assert out['propose_combined_regression'] and out['crossed_arms']['both']['total_ns']==[-140]*4
    slower=deepcopy(doc)
    slower['result']['series_ns'][2][3][-1]=180
    assert not a.summarize(slower)['propose_combined_regression']
    count=0
    for key,value in [('seed_bytes',606208),('migrations',15),('direct_checks',654),('queries',0),('oracle_controls',27),('series_ns',[r]),
                      ('qualification',True),('agentd',True),('sql_bytes',0),('arms',a.ARMS[::-1])]:
        bad=deepcopy(doc)
        bad['result'][key]=value
        try:a.summarize(bad)
        except ValueError:count+=1
        else:raise AssertionError(key)
    return dict(rejected=count,positive=1,refused_after_component_regression=1,synthetic=True,qualification=False)
if __name__=='__main__':
    if not __debug__:raise AssertionError('assertions required')
    print(json.dumps(test(),sort_keys=True,indent=2))
