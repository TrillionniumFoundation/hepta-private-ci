"""Cross-check sanitized receipts, bounded CPU clocks and the per-slot diagnostic summaries."""
import json
from pathlib import Path
import statistics,sys
from . import build
HERE=Path(__file__).resolve().parent
DOC=HERE.parents[2]/'research/hcsn_perf_actual_20261229'
sys.path.insert(0,str(HERE.with_name("perfcharge_20261229")))
from analyze import audit
from capture import unpack,check,PROFILE,DRIVER

def run(doc=DOC):
    check(build.sha(HERE/"build.py")=="a716c4b8217e424d606007bd87814781feb6c2758ff80fe4c196be017d8c040e","helper")
    check(build.sha(HERE.with_name('perfpath_20261229')/'diagnostic.py')==DRIVER,"launcher")
    def get(f):return json.loads((doc/f).read_bytes())
    receipts=[]
    for filename,h in [
        ("profile_a","04b10ddfcdb70813598f9305aaa7c03ab152583f63ceed2152a98aa6fceb08aa"),
        ("cli_a","8298bcb781b2ec9932818ef9dc468c3540deb493ecc0549b9f5623d02773a291"),
        ("suite_b","2af8c2e75ef0d71b3de0f990eccb986d25ca4d71c72ce1d5f5a87841ca633aba"),
        ("seal_a","d4770f938274a3fbc2b1daa725bd40c9ad9b8a8bdbe4359590536faceed4b8f9")]:
        path=filename+".json"
        check(build.sha(doc/path)==h,path)
        r=get(path)
        check(r['candidate']==build.TRIAL and r['profile']==PROFILE,'tree')
        receipts.append(r)
    profile,cli,suite,seal=receipts
    check(suite['exit']==cli['exit']==0 and seal['cli']==cli['cli']==suite['cli'],'executable')
    check(suite['junit']!=suite['before_junit'][suite['junit_relative']],'stale xml')
    check([seal[k] for k in ('binaries','tests','skipped','timed_batches')]==[25,479,13,0],'seal')
    data=unpack((doc/"CAPTURE.txt").read_text(encoding='ascii'))
    res=audit(data)
    check(res['input_digest']=='2d6824d57876b488dbe7430def78cb272ff28592854dbe376cfa868a55758f43','clock history')
    check(res['mode']=='local' and res['pin']==seal['pin'] and not res['qualification'],'identity')
    check(res['build']==dict(cases=seal['cases'],cli=cli['cli'],junit=suite['junit'],
            log=suite['log'],unit=seal['program'],profile=PROFILE),'receipt')
    rows=res['trials']
    check(len(rows)==10,'length')
    for i,row in enumerate(rows):
        item=get(f'paira/{i}.json')
        j,d=item['job'],item['diagnostic']
        check(j['checked']==j['relays']==i+1 and not j['error'] and j['exit']==0,'run')
        check(d['diagnostic'] and not d['qualification'] and d['driver']==DRIVER and
           d['pin']==seal['pin'] and d['label']==f'LocalTrial{i:02d}' and d['transport']=='local','diagnostic')
        check(all(d[k]==v for k,v in row['counters'].items()),'counters')
        check(d['within']==(d['window_ns']<=4000000000),'window')
    def collect(arm):
        trials=[r["counters"] for r in rows[2:] if r['arm']==arm]
        times=[r['window_ns'] for r in trials]
        return dict(windows_ns=times,passes=sum(t<=4000000000 for t in times),
            mean_ns=statistics.mean(times),mean_actor_us=statistics.mean(r['actor_us'] for r in trials),
            task_peak=max(r['task_peak'] for r in trials),memory_peak=max(r['memory_peak'] for r in trials))
    return dict(qualification=False,trial=build.TRIAL,seal=seal['pin'],cli_ns=cli['elapsed_ns'],
        suite_ns=suite['elapsed_ns'],slots=len(rows),lanes=sum(r['counters']['lanes'] for r in rows),
        refused=sum(r['mutations'] for r in data['rows']),two_lane_ns=[r['counters']['window_ns'] for r in rows[:2]],
        R=collect('R'),T=collect('T'),paired_T_minus_R_ns=[r['window_ns'] for r in res['four_pairs']['T_minus_R']])

if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
