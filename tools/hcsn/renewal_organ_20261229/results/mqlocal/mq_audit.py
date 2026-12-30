"""Offline aggregate audit, no model or data needed. Optional rerun directory.
Original observations are pinned. Reruns must reproduce all non-clock outputs.
"""
from pathlib import Path
from hashlib import sha256
from statistics import median
import sys,json
ROOT=Path(__file__).resolve().parent
IDS={'mq_local_receipt.json':'de3fde280102bc5ab0c23492ca7c2fbc3a9e4e63183f2a1db2ee72677b771a1b',
     'mq_flat_receipt.json':'5dcbddcaf57e790402d387c40200e286caf2d83ae67b9f040c76c9141c84da16',
     'mq_local_end.json':'d21faac8ad0f3d6df26fc5323bcf241d9ab4660ec0eb9af33df28e7e84aa31b7',
     'mq_closed_end.json':'687ff889822b9fc6ff26f42fa07837837603bf0c254b5aa86423b9dbb6a8eba3',
     'mq_full_end.json':'b98746589f51f42433e0916c88f5044bc3704dd038eb2407682ad1961a9e5308',
     'mq_rebuild_end.json':'8c5b4e796a9b93b7e75ac96d734115fb23418e15a2bd257c2aa0d06c2c2e708b'}
def check(ok,why):
    if not ok:raise ValueError(why)
def semantic(x):
    if isinstance(x,dict):return {k:semantic(v) for k,v in x.items() if not k.endswith('_ns') and k!='python'}
    if isinstance(x,list):return list(map(semantic,x))
    return x
def load(alt=None):
    docs={}
    for name,wanted in IDS.items():
        b=(ROOT/name).read_bytes()
        check(sha256(b).hexdigest()==wanted,name)
        ref=json.loads(b)
        current=json.loads((alt/name).read_bytes()) if alt else ref
        check(semantic(current)==semantic(ref),'non-clock mismatch '+name)
        docs[name]=current
    return docs
def audit(alt=None):
    docs=load(alt)
    a=docs['mq_local_receipt.json'];b=docs['mq_flat_receipt.json']
    for x in (a,b):
        check(x['engine_calls']==sum(c['native'] for c in x['measurements'].values()),'engine totals')
    c=a['totals']['common'];direct=c['direct']
    check(c['net_changes']==direct==c['restored']==c['child_pages']==4925 and
          c['neighbors']==9*direct and c['revocations']==2*c['worlds']==4800,'write audit')
    check(a['pages']*10==a['base']+b['empty_parent_slots'],'sparse coverage')
    for name in ('english','control'):
        t=a['totals'][name]
        calls={k.split('/')[-1]:v['native'] for k,v in a['measurements'].items() if k.startswith(name+'/')}
        check(t['queries']==t['skipped']+t['parsed']==t['sealed_votes_checked']//3,'population')
        check(t['child_complete']+t['new_holes']==t['parsed'],'end states')
        check(t['changed_traces']==t['answer_changes']+t['changed_trace_same_id_or_abstain'],'impact')
        check(t['rewritten_positions']+t['unchanged_positions']==calls['full']==t['child_reads'],'records')
        check(t['parent_reads']==calls['parent_direct'],'parent')
        check(calls['memo']==calls['full']-t['shared_child_keys'],'memo')
        check(calls['memo_writes']==calls['memo']-t['verified_delta_keys'],'writes')
        check(calls['local']==calls['memo_writes']-t['parent_keys_also_child'],'local')
        check(calls['local_recheck']==calls['local']+t['verified_delta_keys'],'revalidation')
        check(calls['local_warm']==calls['memo_warm']==t['missing_after_parent_graph'],'prior')
        check(calls['reverse']==0 and t['rollback_replays']==c['worlds'],'reverse')
        check(len(set(a['evidence'][name]))==1,'path')
    expected=a['evidence']['english'][0]
    check(set(b['trajectory_sha256'])=={expected},'indexed trials')
    times={}
    for key in ('memo','rebuild','local_flat','local_persistent','warm_rebuild','warm_local',
                'closed_rebuild','closed_local','closed_only'):
        obs=[b['measurements'][str(i)+'/'+key] for i in range(3)]
        check(len({x['native'] for x in obs})==1,'matched calls')
        times[key]={field:median(o[field] for o in obs) for field in ('native','cpu_ns','wall_ns')}
    runs={};indices=set()
    for tag in ('full','local','rebuild','closed'):
        r=docs['mq_'+tag+'_end.json']
        check(r['ordered_sha256']==expected and r['mode']==tag,'pipeline digest')
        m=r['counts']
        fixed=r['base']+m['restore']+m['sibling']+m['writes']
        check(fixed==18559 and fixed+m['parent_path']+m['child_path']==r['engine_calls'],'invoice')
        indices.add(r['indices_sha256'])
        runs[tag]=[r[k] for k in ('engine_calls','cpu_ns','wall_ns')]
    check(len(indices)==1,'postings and retained values')
    return dict(total_invocations=sum(x['engine_calls'] for x in docs.values()),proof=expected,
                shared_index=next(iter(indices)),supplement_medians=times,full_pipeline=runs,
                deterministic_checks=True,dataset_required_for_rerun=True)
if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1]) if len(sys.argv)>1 else None),sort_keys=True,indent=1))
