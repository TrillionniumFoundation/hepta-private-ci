"""Compute the charge outside any collection of worker intervals, retaining signed residuals."""
from pathlib import Path
import json,sys,itertools
from statistics import mean
from audit import summarize,unpack,TARGET,check,DETAIL

GROUPS={
    'store_open':'actor_db sensor_db',
    'fixture_setup':'fleet copy registry trust ingress fixture',
    'admission':'preflight runner attached verify_record requested selected signed admitted decision',
    'memory_events':'install source remember memory',
    'witness_dispatch':'witness dispatched',
    'terminal':'spawned bound auth_pair bad_sig_checked append observed',
    'between_events':'start label B B2 C',
    'start_finish':'preparing prepared closed recovered',
}
def split(intervals):
    return {k:sum(intervals.get(name,0) for name in names.split()) for k,names in GROUPS.items()}
def one(row):
    full=split(row['intervals_ns'])
    pre=split(row['before_B_ns'])
    post=split(row['after_B_ns'])
    check(all(pre[k]+post[k]==v for k,v in full.items()),'partitions')
    charge=row['charge']
    check(sum(full.values())==charge['parent_ns'],'totals')
    outside=charge['actor_ns']-charge['parent_ns']
    return dict(slot=row['slot'],arm=row['arm'],before_B=pre,after_B=post,full=full,
        group_ns=charge['actor_ns'],excess_ns=charge['actor_ns']-TARGET,
        outside_ns=outside,after_B_outside_ns=charge['after_B_group_ns']-sum(post.values()),
        before_B_outside_ns=charge['before_B_group_ns']-sum(pre.values()),
        residual_without_pre_ns=charge['actor_ns']-sum(pre.values()),
        residual_without_post_ns=charge['actor_ns']-sum(post.values()))
def bench(rows):
    trials=[one(r) for r in rows]
    check(len(trials)==4,'full arm')
    costs={col:{k:mean(t[col][k] for t in trials) for k in GROUPS}
           for col in ('before_B','after_B','full')}
    point={k:mean(t[k] for t in trials) for k in ['group_ns','outside_ns','excess_ns',
              'residual_without_pre_ns','residual_without_post_ns']}
    # If the rest of the program held its original charge, how many of the
    # same interval families would have to shrink, and by how much?
    def required(parts):
        targets=[sum(t['full'][g] for g in parts) for t in trials]
        if min(targets)<=0:return None
        return max(t['excess_ns']/v for t,v in zip(trials,targets,strict=True))
    minima=[]
    for size in range(1,len(GROUPS)+1):
        possibilities=[(required(parts),parts) for parts in itertools.combinations(GROUPS,size)]
        items=[item for item in possibilities if item[0] is not None]
        if not items:continue
        fraction,parts=min(items)
        minima.append(dict(n=size,best_set=list(parts),worst_required_fraction=fraction,
                           fits_if_zeroed=sum(v<=1 for v,p in items)))
    return dict(trials=trials,mean=point,mean_groups=costs,counterfactual=minima)
def report(data):
    terms=sum((k.split() for k in GROUPS.values()),[])
    check(set(terms)==set(DETAIL) and len(terms)==len(set(terms)),'disjoint coverage')
    results=summarize(data)
    check(results['complete'],'incomplete diagnostic')
    return dict(qualification=False,optimistic_ns=TARGET,source=results['source'],
            arms={a:bench([r for r in results['trials'][2:] if r['arm']==a]) for a in 'RT'})
if __name__=='__main__':
    print(json.dumps(report(unpack(Path(sys.argv[1]).read_bytes())),indent=2,sort_keys=True))
