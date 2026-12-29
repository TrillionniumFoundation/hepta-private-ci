"""Independent reconstruction of both stage partitions from redacted worker intervals."""
from collections import Counter
from itertools import accumulate
import json
from pathlib import Path
import re
import sys
from replay import check,wire,sha,unpack,NUMBERS,ORDER,DRIVER,TRIAL,PROTOCOL,PROFILE

STAGES="""preparing prepared start fixture attached decision label dispatched memory observed
start fixture attached decision start fixture attached decision B label dispatched memory observed
B2 label dispatched memory observed start fixture attached decision C label dispatched memory
observed closed recovered""".split()
GROUPS={
    'fixture':'fleet copy registry actor_db trust ingress fixture',
    'attached':'preflight runner attached',
    'decision':'verify_record requested selected signed admitted decision',
    'dispatched':'witness dispatched',
    'memory':'install sensor_db source remember memory',
    'observed':'spawned bound auth_pair bad_sig_checked append observed',
}
EXPANDED=[GROUPS.get(s,s).split() for s in STAGES]
DETAIL=sum(EXPANDED,[])
SPANS=list(zip([0]+list(accumulate(map(len,EXPANDED)))[:-1],accumulate(map(len,EXPANDED)),strict=True))
TARGET=1_025_000_000
def integer(v):
    return type(v) is int and 0<=v<10**15
def hex64(v):
    return bool(re.fullmatch('[0-9a-f]{64}',v))
def group(rows,names):
    totals=Counter()
    for name,d in zip(names,rows,strict=True):totals[name]+=d
    return dict(totals)
def validate(row):
    slot=row['slot']
    arm=row['arm']
    lanes=2 if slot<2 else 16
    durations=row['lane_segments_ns']
    check(len(durations)==lanes and len(DETAIL)==131,'lane and point count')
    for v in durations:
        check(len(v)==131 and all(integer(n) for n in v) and v[0]>0,'segment')
    nums=row['costs']
    check(set(NUMBERS)==set(nums) and all(integer(v) for v in nums.values()),'counter')
    check(nums['lanes']==lanes and nums['actor_us']==nums['actor_pre_B_us']+nums['actor_post_B_us'],'usage')
    check(nums['window_ns']==nums['to_B_ns']+nums['after_B_ns']<=nums['total_ns'],'wall clock')
    check(nums['memory_peak']<=1<<31 and nums['scorer_mem_peak']<=1<<31 and
          nums['task_peak']<=256 and nums['scorer_task_peak']<=256,'cap')
    check(nums['template_builder_us']>0 and nums['builder_process_us']>0,'template required in both arms')
    for i,stage in enumerate(('B','B2','C')):
        live=row['live_ns'][i]
        index=DETAIL.index(stage)+1
        check(DETAIL[index]=='label' and sum(live)==nums['live_'+stage+'_ns'],'stage anchor')
        for series,t in zip(durations,live,strict=True):
            check(integer(t) and sum(series[:index])<=t<=sum(series[:index+1]),'barrier')
    check(len(row['live_ns'])==3,'phase count')
    sub=[sum(vals) for vals in zip(*durations,strict=True)]
    coarse=[sum(sub[a:b]) for a,b in SPANS]
    total=sum(sub)
    wait=1000*nums['collected_lane_us']
    driver=nums['driver_ns']
    builder=1000*nums['builder_process_us']
    actor=1000*nums['actor_us']
    merged=group(coarse,STAGES)
    detail=group(sub,DETAIL)
    check(total==sum(coarse)==sum(merged.values())==sum(detail.values()),'conservation')
    rt=dict(executor={'R':'two','T':'current'}[arm],template_per_batch=True,marker_count=39*lanes,
        segment_ns=coarse,merged_parent_ns=merged,terminal_parent_ns=total,
        recovered_gap_ns=wait-total,template_id=row['template_sha'],qualification=False,
        detail=dict(extra_marks=92*lanes,exclusive_parent_cpu_ns=detail,segments_ns=sub))
    check(sha(wire(rt))==row['runtime_sha'],'recovered metrics')
    phases=dict(actor_ns=actor,above_target_ns=actor-TARGET,parent_ns=total,
        wait_less_terminal_ns=wait-total,builder_ns=builder,driver_ns=driver,
        cgroup_residual_ns=actor-wait-driver-builder,window_ns=nums['window_ns'])
    check(total+phases['wait_less_terminal_ns']+builder+driver+phases['cgroup_residual_ns']==actor,'cgroup')
    split=[DETAIL.index(tag)+1 for tag in ('B','B2','C')]
    cuts=[0,*split,len(DETAIL)]
    periods={tag:sum(sub[i:j]) for tag,i,j in zip(('through_B','B_to_B2','B2_to_C','after_C'),
             cuts[:-1],cuts[1:],strict=True)}
    before=group(sub[:split[0]],DETAIL[:split[0]])
    after=group(sub[split[0]:],DETAIL[split[0]:])
    check(sum(periods.values())==sum(before.values())+sum(after.values())==total,'partitions')
    check(sum(x=='sensor_db' for x in DETAIL[split[0]:])==3 and
          sum(x=='actor_db' for x in DETAIL[split[0]:])==1,'opening counts')
    phases.update(after_B_group_ns=1000*nums['actor_post_B_us'],before_B_group_ns=1000*nums['actor_pre_B_us'],
                  after_B_parent_ns=sum(after.values()),after_B_open_ns=after['sensor_db']+after['actor_db'],
                  after_B_nonopen_ns=sum(after.values())-after['sensor_db']-after['actor_db'])
    return dict(slot=slot,lanes=lanes,arm=arm,charge=phases,periods_ns=periods,
                stages_ns=merged,intervals_ns=detail,before_B_ns=before,after_B_ns=after,
                replay_sha=row['replay_sha'])
def avg(table):
    first=table[0]
    check(all(set(row)==set(first) for row in table),'mean keys')
    return {k:sum(row[k] for row in table)/len(table) for k in first}
def summarize(data):
    check(data['mode']=='local' and data['qualification'] is False and
          (data['trial'],data['driver'],data['protocol'],data['build']['profile'])==
          (TRIAL,DRIVER,PROTOCOL,PROFILE),'identity')
    check(all(hex64(v) for v in [data['pin'],*data['build'].values()]),'digest')
    rows=data['rows']
    check(1<=len(rows)<=10 and len({r['template_sha'] for r in rows})==len(rows),'sequence')
    trials=[]
    for i,row in enumerate(rows):
        check(row['slot']==i and row['mutations']==23 and row['arm']==ORDER[i],'identity or controls')
        check(all(hex64(row[k]) for k in ('runtime_sha','template_sha','replay_sha')),'receipt')
        trials.append(validate(row))
    output=dict(qualification=False,source=sha(wire(data)),trial=data['trial'],pin=data['pin'],
                build=data['build'],trials=trials,complete=len(trials)==10)
    if len(trials)==10:
        formal=trials[2:]
        means={}
        for arm in 'RT':
            subset=[r for r in formal if r['arm']==arm]
            fields={key:avg([r[key] for r in subset]) for key in ('charge','stages_ns','intervals_ns','periods_ns','before_B_ns','after_B_ns')}
            actor=fields['charge']['actor_ns']
            ordered=sorted(fields['intervals_ns'].items(),key=lambda e:-e[1])
            fields['zero_cost_counterfactual_ns']={str(k):actor-sum(v for _,v in ordered[:k])
                                                 for k in (1,2,3,4,5,6,7,8,10)}
            fields['worst_window_ns']=max(r['charge']['window_ns'] for r in subset)
            fields['passes_window']=sum(r['charge']['window_ns']<=4_000_000_000 for r in subset)
            means[arm]=fields
        output['means']=means
        differences=[]
        for i in range(0,8,2):
            r,t=sorted(formal[i:i+2],key=lambda a:a['arm'])
            differences.append({k:t['charge'][k]-v for k,v in r['charge'].items()})
        output['T_minus_R']=differences
        output['expand_diagnostic_trial']=all(r['actor_ns']<0 for r in differences) and (
             means['T']['worst_window_ns']<=means['R']['worst_window_ns'])
    return output
if __name__=='__main__':
    print(json.dumps(summarize(unpack(Path(sys.argv[1]).read_bytes())),sort_keys=True,indent=2))
