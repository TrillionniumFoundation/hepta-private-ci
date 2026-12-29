"""Check the binary64 profile independently of both host and worker, event by event."""
from pathlib import Path
import argparse
import json
import re
import statistics
from unittest.mock import patch

from wide_job import NAME,BOUNDS,wide_package,job
from long_job import HERE,selection,long_package
from long_inputs import inputs,Q
from attribution import attribution_check
from readonly import arithmetic
from readonly_hia import verify as native_check
from check_rows import verify as inspect_rows
from worker_test import global_bindings
from verify_precision import next_forecast,verify_link,report
from verify_live import ARTIFACT,CASES,PARENT_HOST,checked,words,qualify,compare
import verify_live as v

OUT=HERE.parents[2]/'research/hcsn_int01_wide_20261229'
LONG='79c18f1b1fe76c8e3278170e0ca982d5d340fe9a624e65f923b427115966b8a0'
need,sha,canonical=job.need,job.sha,job.canonical


def read(p):
    return json.loads(p.read_bytes())


def source_check(repo,main,assets):
    trials=read(OUT/'JOBS.json')
    need(set(trials)=={m+'_'+s for m in ('WIDE','LONG') for s in CASES},'six jobs')
    need(len(set(x['worker'] for x in trials.values()))==6,'separate runtimes')
    tree=read(OUT/'LONG_TREE.json')
    small=read(v.OUT/'TREE.json')
    need(tree['index_sha256']==LONG and small['index_sha256']==ARTIFACT,'source pins')
    need(set(tree['files'])==set(small['files']) and
         [k for k,r in tree['files'].items() if r!=small['files'][k]]==[job.LIVE],'only the test changed')
    if main:
        v.install(repo,main,small)
        with patch.object(v,'selection',selection):
            v.install(repo,main,tree)
    need(main or not assets,'assets check needs main')
    check=(OUT/'probe.log').read_text()
    need(check.count('checked global names ')==6 and check.count('actual fixture pipe ')==2,'preflight')
    evidence=read(OUT/'FIRST_FAILURE.json')
    failed=checked(OUT/'widesmall_first_failure.log',evidence['raw_log_sha256']).decode()
    need(evidence['fixed_script_sha256']==trials['WIDE_SMALL']['script'] and not evidence['production'],
         'failed attempt trace')
    need('NameError: name' in failed and 'validate' in failed and 'FAILED' in failed and 'RESULT ' not in failed,
         'initial failure')
    for key,item in trials.items():
        mode,label=key.split('_')
        size=CASES[label]
        n=4 if mode=='WIDE' else 32
        need(item['steps']==n and item['size']==size and item['tree']==(ARTIFACT if n==4 else LONG),'order')
        need(f"checked global names {size} {n} {item['script']}\n" in check,'checked program')
        if size=='0.1B':
            need(f'actual fixture pipe {size} {n} equal\n' in check,'IPC preflight')
        initial=read(v.OUT/f'{label}_INPUT.json')
        need(initial['worker']!=item['worker'],'distinct profile')
        initial['worker']=item['worker']
        if n==32:
            initial['inputs']=inputs()
            initial['encoder']=sha((HERE/'long_inputs.py').read_bytes())
        need(initial['encoder']==item['encoder'] and sha(canonical(initial))==item['plan'],'rebuild plan')
        if assets:
            assemble=wide_package if n==4 else long_package
            got,worker,plan,script=assemble(repo,main,assets,size)
            global_bindings(worker)
            if key=='WIDE_SMALL':
                # Reconstruct but do not execute the recorded name-resolution failure.
                stale=job.once(worker.decode(),'require(x.shape[:2]','validate(x.shape[:2]').encode()
                need(sha(stale)==evidence['worker_old_sha256'],'failed peer identity')
                with patch.object(job,'peer',return_value=(stale,initial['ids'])):
                    old=job.package(repo,main,assets,size)[-1].decode()
                old=job.once(old,'125 if exact else 85','260 if exact else 85')
                need(sha(old.encode())==evidence['script_sha256'],'failed script identity')
                try:
                    global_bindings(stale)
                except ValueError as e:
                    need('unbound global: validate' in str(e),'failed name')
                else:
                    raise AssertionError('stale program passed the static check')
            need(plan==canonical(initial) and sha(worker)==item['worker']
                 and sha(script)==item['script'] and len(script)==item['bytes']
                 and got==(small if n==4 else tree),'rebuild script')
    return trials


def event(row,vector):
    s=row['scores_q24']
    return dict(generation=row['generation'],index=row['index'],input=words(vector),reads=7,
                weights=row['weights'],heads=row['heads'],scores=words(s),prediction=words(row['prediction_q24']),
                forecast=words(next_forecast(s)),hidden=row['hidden'],state=row['state'],before=row['before'],
                after=row['after'])


def expected(label,sweep):
    size=CASES[label]
    x=inputs()
    ids=read(v.OUT/f'{label}_INPUT.json')['ids']
    need(sweep['size']==size and sweep['independent_layer_scan'] and not sweep['owner']
         and sweep['inputs_sha256']==sha(canonical(x)),'local decoding')
    need(x[3]==x[15]==x[16]==x[31] and len({tuple(row) for row in x})==29,'repeat probe')
    rows=sweep['records']
    need(len(rows)==32,'local size')
    before=sha(b'hcsn.frame.f32.q24.v1'+bytes(64))
    prediction=[0]*8
    hits=[]
    for i,row in enumerate(rows):
        g,j=divmod(i,16)
        need(row['generation']==g+1 and row['index']==j+1 and [row['weights'],row['heads']]==ids[g],
             'local schedule')
        need(row['before']==before and row['prediction_q24']==prediction,'local carry')
        for field in ['hidden','state','after']:
            need(re.fullmatch('[0-9a-f]{64}',row[field]) and row[field]!='0'*64,'local state')
        scores=row['scores_q24']
        before=row['after']
        prediction=next_forecast(scores)
        need(len(scores)==28 and all(type(v)==int and abs(v)<=8*Q for v in scores+prediction),'local Q24')
        hits.append(sha(canonical(event(row,x[i]))))
    return hits


def costs(fwd,service,rss,peak,n,size):
    need(all(len(col)==n for col in [fwd,service,rss,peak]),'cost observations')
    need(all(0<a<=b for a,b in zip(fwd,service)) and all(0<a<=b<=BOUNDS[size]<<30 for a,b in zip(rss,peak)),
         'observations')
    need(peak==sorted(peak),'peak monotonicity')
    return dict(aggregate_forward_micros=sum(fwd),median_forward_micros=statistics.median(fwd),
                aggregate_service_micros=sum(service),peak_process_bytes=max(peak))


def long_check(label,observed):
    need(observed['readbacks']==observed['replays']==224,'all readbacks')
    stamps=observed['journal_witness']
    need(len(stamps)==len(set(stamps))==32 and stamps[-1]==observed['finish']['anchor']
         and all(re.fullmatch('[0-9a-f]{64}',s) and s!='0'*64 for s in stamps),'witness chain')
    sweep=read(OUT/f'SWEEP_{label}.json')
    target=expected(label,sweep)
    events=observed['events']
    need(len(events)==32 and all(re.fullmatch('[0-9a-f]{64}',s) for s in events),'event stamps')
    rows=sweep['records']
    result=costs(*[observed[k] for k in ['forward_micros','latency_micros','observed_memory_bytes','process_peak_bytes']],
                 32,CASES[label])
    result.update(matched_events=sum(a==b for a,b in zip(events,target)),
                  differing_events=[i+1 for i,(a,b) in enumerate(zip(events,target)) if a!=b],
                  first_pred_at_repeated_inputs=[rows[i]['scores_q24'][8] for i in [3,15,16,31]],
                  local_distinct_state_count=len({r['state'] for r in rows}),
                  local_peak_bytes=sweep['peak_bytes'],local_seconds=sweep['elapsed_micros']/1e6)
    return result


def short_check(repo,label,observed):
    size=CASES[label]
    original=json.loads(checked(repo/f'research/hcsn_physical_frames_20261229/{size}.json',v.FRAMES[size]))
    compare(observed,original)
    rows=observed['records']
    local=read(v.OUT/f'WIDE_{label}.json')['wide']
    verify_link(local,rows)
    result=costs(*[[r[k] for r in rows] for k in
                   ['forward_micros','latency_micros','observed_memory_bytes','process_peak_bytes']],4,size)
    first=read(v.OUT/f'{label}.json')['diagnostics']['observed']['records']
    prior=sum(row['forward_micros'] for row in first)
    result.update(matched_events=4,differing_events=[],original_forward_micros=prior,
                  ratio_to_original=result['aggregate_forward_micros']/prior)
    return result


def inspect(repo,key,item,log):
    need(log.count('RESULT ')==1,'one log')
    result=json.loads(log.split('RESULT ')[1])
    base=json.loads(checked(repo/'research/hcsn_int01_host_main_20261229/HOST.json',PARENT_HOST))
    mode,label=key.split('_')
    long=mode=='LONG'
    tree=read(OUT/'LONG_TREE.json' if long else v.OUT/'TREE.json')
    qualify(result,tree,base,artifact=LONG if long else ARTIFACT)
    data=result['diagnostics']['observed']
    n=item['steps']
    need(data['starts']==1 and data['size']==item['size']==CASES[label] and data['worker']==item['worker']
         and data['plan']==item['plan'] and data['finish']['ok']
         and data['finish']['calls']==data['finish']['commits']==n,'actual worker and schedule')
    totals=long_check(label,data) if long else short_check(repo,label,data)
    return dict(size=item['size'],forwards=n,committed_reads=n*7,replays=n*7,readbacks=n*7,
                negative_ipc_checks=n*4,crossed_open_rejections=2,
                test_seconds=result['diagnostics']['exact']['elapsed'],job_seconds=result['elapsed_seconds'],**totals)


def check(repo,main=None,assets=None):
    report(repo)
    trials=source_check(repo,main,assets)
    results={k:inspect(repo,k,item,(OUT/(k+'.log')).read_text()) for k,item in trials.items()}
    totals={k:sum(row[k] for row in results.values()) for k in
            ['forwards','matched_events','committed_reads','readbacks','replays','negative_ipc_checks',
             'crossed_open_rejections']}
    attrs={label:attribution_check(read(OUT/f'ATTR_{label}.json'),read(OUT/f'SWEEP_{label}.json')) for label in CASES}
    corrected={k:arithmetic(read(OUT/f'READ_{k}.json'),read(OUT/f'SWEEP_{k}.json'),read(OUT/f'ATTR_{k}.json'))
               for k in CASES}
    native=read(OUT/'NATIVE.json')
    rows=inspect_rows(repo,native)
    need(rows==read(OUT/'ROWS.json'),'candidate table')
    return dict(profile=NAME,results=results,totals=totals,attribution=attrs,read_only=corrected,
                native=native_check(native),physical_rows=sum(len(x['checked']) for x in rows.values()),
                production=False,universal_float_reproducibility=False,
                power_failure=False,policy_gain=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('--main',type=Path)
    p.add_argument('--assets',type=Path)
    a=p.parse_args()
    print(json.dumps(check(a.repo,a.main,a.assets),indent=2))
