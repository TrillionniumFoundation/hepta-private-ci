"""One additional paired replay per child. All ordinary journal and witness files."""
from pathlib import Path
import json
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from av_disk_check import tape,trial,GROUPS,EXPECTED_SHA


def main():
    results=[]
    exe=HERE/'target/release/examples'
    with tempfile.TemporaryDirectory(dir=HERE,prefix='children-disk-') as root:
        for k in range(1,19):
            job=tape(len(GROUPS[str(k)][1]),k)
            pair=[]
            for mode in (['group','serial'] if k%2 else ['serial','group']):
                pair.append(dict(k=k,**trial(root,exe,job,mode,True)))
            a,b=pair
            if a['committed']==b['committed']:
                assert a['correct_prefix_sha']==b['correct_prefix_sha'] and a['latest']==b['latest']
            results.extend(pair)
    summary={}
    for arm in ('serial','group'):
        rows=[x for x in results if x['arm']==arm]
        counts=[sum(x[key] for x in rows) for key in ('committed','n','elapsed_us','preinit_us')]
        confirmed,requested,total,init=counts
        assert requested==672
        timely=[x for x in rows if x['on_time_task']]
        on_time=sum(x['n'] for x in timely)
        summary[arm]=dict(trials=len(rows),confirmed=confirmed,requested=requested,
            complete=sum(x['n']==x['committed'] for x in rows),on_time_tasks=len(timely),on_time_events=on_time,
            elapsed_us=total,preinit_us=init,with_preinit_events_per_s=round(on_time*1e6/(total+init),3),
            on_time_events_per_s=round(on_time*1e6/total,3),
            pending_grants=sum(x['pending_grants'] for x in rows))
    return dict(tape=EXPECTED_SHA,preinitialized=True,service_actions=0,summary=summary,trials=results)


if __name__=='__main__':
    if not __debug__:raise SystemExit('requires assertions')
    print(json.dumps(main(),sort_keys=True,indent=2))
