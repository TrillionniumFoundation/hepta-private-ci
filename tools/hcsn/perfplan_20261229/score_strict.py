"""Audit four crossed arms. Counterfactuals are arithmetic sensitivity checks only."""
from pathlib import Path
import json,sys
ARMS=['required_owned','required_borrowed','json_owned','json_borrowed']
UNITS=['copy_open_pragmas','lookup','validate','unassigned','close_remove']
SOURCE='ca471ac2dfd3e8761518ecaf34fc5be7e0e931004bd1965438e51af214abf904'
PIN='9b6caa6726d8335c621ea49f60c47e9c59088420afba40499a7a170b28d5971f'
def require(ok,detail):
    if not ok:raise ValueError(detail)
def summarize(doc):
    require(doc['source']==SOURCE and doc['pin']==PIN,'input root')
    require(doc['agentd'] is False and doc['qualification'] is False and doc['measure_exit']==doc['compile_exit']==0,'execution')
    require(set(doc['libraries'])=={'sha2','codex_hepta_contracts','sqlx','serde_json','rustix','tokio'},'libraries')
    q=doc['result']
    require(q['seed_bytes']==614400 and q['migrations']==16 and doc['seed_sqlite']=='SQLx via Rust','SQLx seed')
    require(q['queries']==1024 and q['direct_checks']==655 and q['oracle_controls']==28 and
            q['per_arm_per_block']==64 and q['sql_bytes']>0,'counts')
    require(q['arms']==ARMS and q['ns']==UNITS and q['agentd'] is False and q['qualification'] is False,'protocol')
    rows=q['series_ns']
    require(len(rows)==4 and all(len(a)==4 and all(len(r)==5 and all(type(v) is int and 0<=v<10**14 for v in r)
            and r[1]>0 and r[2]>0 for r in a) for a in rows),'clocks')
    results={}
    for key,a,b in [('borrow_required',0,1),('borrow_json',2,3),('single_binding',0,2),
                    ('single_binding_borrowed',1,3),('both',0,3)]:
        def delta(measure):
            return [measure(x[b])-measure(x[a]) for x in rows]
        d=delta(lambda r:r[1]+r[2])
        full=delta(sum)
        results[key]=dict(lookup_ns=delta(lambda r:r[1]),validation_ns=delta(lambda r:r[2]),
                        total_ns=d,component_ns=full,mean_delta_per_64_ns=sum(d)/4,
                        all_groups_reduce=max(d)<0 and max(full)<0)
    return dict(qualification=False,agentd=False,all_deltas='candidate minus reference, ns per group of 64',
                crossed_arms=results,propose_combined_regression=results['both']['all_groups_reduce'] and
                results['borrow_json']['all_groups_reduce'] and results['single_binding']['all_groups_reduce'])
if __name__=='__main__':
    print(json.dumps(summarize(json.loads(Path(sys.argv[1]).read_bytes())),indent=2,sort_keys=True))
