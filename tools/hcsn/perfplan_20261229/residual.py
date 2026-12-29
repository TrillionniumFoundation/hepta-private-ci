"""Only signed-off pair A counters. This file never runs agents or native code."""
from pathlib import Path
import base64,hashlib,json,sys,zlib
TARGET=1025000000
SOURCE='7551a58516252ccbb81160521e6a770947aa69a6700cde8c80d8ae91d8dfb94a'
PAYLOAD='2d6824d57876b488dbe7430def78cb272ff28592854dbe376cfa868a55758f43'
PIN='9b6caa6726d8335c621ea49f60c47e9c59088420afba40499a7a170b28d5971f'
def sha(b):return hashlib.sha256(b).hexdigest()
def check(x,k):
    if not x:raise ValueError(k)
def mean(series):
    return sum(series)/len(series)
def summarize(record):
    raw=record.read_bytes()
    check(sha(raw)==SOURCE,'signed capture')
    h,enc=raw.split()
    b=zlib.decompress(base64.b64decode(enc,validate=True))
    check(h.decode()==sha(b)==PAYLOAD,'payload')
    data=json.loads(b)
    check(data['pin']==PIN and data['qualification'] is False and data['mode']=='local','scope')
    all_rows=[]
    for i,(row,arm) in enumerate(zip(data['rows'],'RTRTTRTRRT',strict=True)):
        c=row['costs']
        check(row['slot']==i and row['arm']==arm and c['lanes']==(2 if i<2 else 16) and row['mutations']==23,'diagnostic')
        check(c['window_ns']==c['to_B_ns']+c['after_B_ns'] and c['actor_us']==c['actor_pre_B_us']+c['actor_post_B_us'],'cost')
        check(c['task_peak']<=256 and c['memory_peak']<=2**31 and c['scorer_task_peak']<=256 and c['scorer_mem_peak']<=2**31,'limits')
        live=row['live_ns']
        check(all(len(a)==c['lanes'] for a in live) and
              all(a<=b<=d for a,b,d in zip(*live,strict=True)),'live cuts')
        first,second,third=map(sum,live)
        check([first,second,third]==[c['live_'+k+'_ns'] for k in ('B','B2','C')],'live sum')
        if i<2:continue
        cpu=1000*c['actor_us']
        before=1000*c['actor_pre_B_us']
        after=1000*c['actor_post_B_us']
        builder=1000*c['builder_process_us']
        driver=c['driver_ns']
        wait=1000*c['collected_lane_us']
        phase=dict(to_B_parent=first,B_to_B2=second-first,B2_to_C=third-second,
                   reap_less_C=wait-third,builder=builder,driver=driver,unassigned=cpu-builder-driver-wait)
        check(sum(phase.values())==cpu,'charge')
        check((builder>0)==(arm=='T'),'builder')
        # Hypothetical eliminations keep everything else fixed, including residual costs.
        tests=dict(no_builder=cpu-builder,no_builder_driver=cpu-builder-driver,
                   no_pre_B=after,no_post_B=before,no_parent_through_B2_or_builder=cpu-second-builder,
                   no_B_to_C=cpu-(third-first),no_reap_tail=cpu-(wait-third),
                   pre_and_post_halved=cpu//2)
        all_rows.append(dict(slot=i,arm=arm,actor=cpu,wall=c['window_ns'],scorer=1000*c['scorer_us'],
                             pre_B=before,post_B=after,wall_pre_B=c['to_B_ns'],wall_post_B=c['after_B_ns'],
                             throttle=1000*c['throttle_us'],phase=phase,excess=cpu-TARGET,
                             counterfactual=tests,usage_over_window=cpu/c['window_ns'],
                             minimum_fraction_to_remove=1-TARGET/cpu,
                             if_only_128_opens_required_per_open=(cpu-TARGET)/128,
                             minimum_post_B_even_if_pre_free_per_64=(after-TARGET)/64))
    stats={}
    for arm in 'RT':
        selected=[r for r in all_rows if r['arm']==arm]
        def average(part):
            return {k:mean([q[k] for q in part]) for k in part[0] if k not in ('slot','arm') and type(part[0][k]) in (int,float)}
        stats[arm]=dict(mean=average(selected),mean_components=average([r['phase'] for r in selected]),
            average_hypothetical=average([r['counterfactual'] for r in selected]),
            max_required_reduction=max(r['minimum_fraction_to_remove'] for r in selected),
            smallest_pre_B=min(r['pre_B'] for r in selected),smallest_post_B=min(r['post_B'] for r in selected),
            ideal_capacity_fits_after_50pct=sum(r['counterfactual']['pre_and_post_halved']<=TARGET for r in selected),
            primary_passes=sum(r['wall']<=4000000000 for r in selected))
    return dict(units='ns except ratios and counts',target=TARGET,qualification=False,source_capture=SOURCE,
                source=PAYLOAD,series='pair A',agentd_runs=0,slots=all_rows,summary=stats)
if __name__=='__main__':
    print(json.dumps(summarize(Path(sys.argv[1])),sort_keys=True,indent=2))
