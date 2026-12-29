"""Audit the two controlled legacy selectors separately from stock-only qualification."""
import hashlib
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
FROZEN={
    'inputs123.py':'8cd08d0180c4c785c8758b2c39231af6fabf30066b5cf270822cd4e9ae25c8ba',
    'extract123.py':'25c3fbd32d1b56543c24cb492358633a24bdbc2e8a6f100eacc10bec4cfdf77c',
    'project123.py':'77f4a0fe6de4291503b6c71abf5e50eed81c7dafe43f8d21f1744f0b5f9603fb',
    'projection123.json':'3fa8283c53ca3fceed109ba1d0e75c149a04b835fee35181f27461b526afb721',
    'inputs123.json':'d29029274a2ef636c232c0513df11df3a7196d77b3375cdfc93cfe98bae3e8ee',
    'launch123.json':'9c790e38040ee6227e4e5e190199ac2ad4a2f6b0abee75c225c661ab06a77323'
}
ORDERED={'native123fresh': 'a3ecef2b671a5e301cfec983ae059ecaa56154ecdc270b294312b011ba5e8835', 'native123revoke': 'e1751bc21c788eb425a67fd4d535d3c10790558445736983bc0b8d6b0bea7ff3'}
KEYS={'native123fresh':'fresh','native123revoke':'revoke'}
RETAINED='hepta-infer-worker-b04-retained'
STOCK='hepta-infer-worker'
CHAIN='878b8f9bbdd03b642ff9745283126232fa83210e'


def require(condition,issue):
    if not condition:
        raise ValueError(issue)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def render(value):
    return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()


def inputs():
    for name,digest in FROZEN.items():
        require(sha((HERE/name).read_bytes())==digest,'fixed source '+name)
    return tuple(json.loads((HERE/(k+'123.json')).read_bytes())for k in ('inputs','projection','launch'))


def job(item):
    s=item['status']
    require(s['state']=='succeeded' and type(s['exit_code']) is int and s['exit_code']==0,'job exit')
    require(all(s[k] is False for k in ('cancelled','timed_out','automatic_retry')),'job interruption')
    require(all(s[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed')),'terminal job')
    for stream in ('stdout','stderr'):
        sizes=s['log_bytes'][stream]
        require(sizes['seen']==sizes['stored']>=0 and s['log_synced'][stream] is True and
                s['log_errors'][stream] is None and s['log_truncated'][stream] is False,'job logs')
    require(s['log_bytes']['stderr']['stored']==0 and item['archive_extra_newlines']==1,'complete archival match')
    return item['records']


def verify_copies(metadata,data,item):
    require(metadata['commit']=='56244dc2c8df14c08186163c7ff6854e6d2eaa86' and
            metadata['tree']==data['tree']=='042d1f5d74e785ae20323d7aff9e69cbff641935' and
            metadata['sources']['115-stock/build115.json']==data['build_sha256'],'build linkage')
    require(data['chain']==CHAIN and len(metadata['resolved'])==3 and set(metadata['resolved'].values())=={CHAIN},'resolution')
    require(data['retained_in_115'] is False and metadata['copy_starts_tests'] is False and
            metadata['only_schedule_fields_differ'] is True and metadata['controlled_stack']==8388608,'isolation')
    test=metadata['stock_program']
    names=[RETAINED,test,'codex-hepta-agentd','codex',STOCK,'hepta-cell-population']
    require(set(data['copies'])==set(names) and set(metadata['binaries'])==set(names[1:]),'copy scope')
    entries=[]
    for name in names:
        expected=metadata['retained'] if name==RETAINED else metadata['binaries'][name]
        origin='retained' if name==RETAINED else 'build115'
        require(render(data['copies'][name])==render(dict(expected,origin=origin,different_inode=True)) and
                metadata['pins'][name]==expected['sha256'],'source and copy')
        entries.append('ready '+Path(name).name+' '+expected['sha256'])
    require(entries==job(item) and metadata['pins'][RETAINED]!=metadata['pins'][STOCK],
            'six files and two separate worker roles')


def verify_case(name,record,item,meta):
    revoke=KEYS[name]=='revoke'
    new=record['caller']
    prior=record['baseline']
    held=meta['profiles'][name]
    prior_phases=held['phases']
    require(new['raw_sha256']!=prior['raw_sha256'] and
            held['previous_caller']==dict(bytes=prior['raw_bytes'],sha256=prior['raw_sha256']), 'independent caller logs')
    require(new['selector']==prior['selector']==held['selector'] and new['passed']==prior['passed']==1 and
            new['filtered']==26 and prior['filtered']==25, 'selector and denominator')
    events=new['markers']
    require(sha("\n".join(events).encode())==ORDERED[name],"complete marker sequence")
    require(len(events)==new['phase_count']==prior['phase_count']==prior_phases['marker_count']==(69 if revoke else 67),'marker count')
    require(new['stable_rows_sha256']==prior['stable_rows_sha256'] and
            new['grouped_sha256']==prior['grouped_sha256']==prior_phases['population_trace_sha256'],'same business sequence')
    require(prior_phases['rev5_replay_denied'] is (True if revoke else None),'distinct permission coverage')
    require(not any(s.startswith('B04_STOCK ') for s in events) and
            events[0]=='B04_HOST verified_sha256='+meta['pins'][STOCK]+' bytes=94845520' and
            events[1]=='B04_HISTORY verified_sha256='+meta['pins'][RETAINED]+' bytes=94541832',
            'exact role pins')
    crucial=[
       'B04_ORDINARY_HISTORY physical=2 first_capture=absent next_capture=absent',
       'B04_HISTORY fixture_home=true one_turn=true temporary=true',
       'B04_HISTORY marker_consumed=true dispatch=fixture replay=stock copy=stock',
       'B04_RECOVER dropped=true caller_exit=73 terminal=true client_receipt=false calls=8 frames=3 journal=*',
       'B04_SNAPSHOT terminal=true correlated=true same_output=true worker_exit=0',
       'B04_THREAD ready=true identity=true status=read turn=true output=true',
       'B04_REHOST reader=fresh revision=3 prefix_only=true turn_equal=true output_equal=true',
       'B04_PERMISSION revoked=true restart=true fresh=true access_denied=true prefix=false thread_read=false provider_requests=4 primary_unchanged=true',
       'B04_PERMISSION grant=explicit revision=5 restart=true fresh=true old_invalid=true prefix_only=true turn_equal=true output_equal=true',
       'B04_FIFTH stock=true rebuilt=true revision=5 previous_h2=true new_claim=true computed=true',
       'B04_FIFTH terminal_reopen=true unchanged=true provider_requests=5 deliveries=1 calls=8 frames=3']
    denied='B04_FIFTH_REVOKED prior_revision=5 restarted=true same_replay=true source_denied=true time_valid=true caller_receipt=false history_denied=true saved_unchanged=true provider_requests=5 deliveries=1'
    require(events.count(denied)==int(revoke),'only second covers rev5 denial')
    if revoke: crucial.append(denied)
    crucial.append('B04_HISTORY fixture_closed=true home_removed=true')
    require([x for x in events if x in crucial]==crucial,'permission and terminal receipts')
    require(sum(x.startswith('B04_POPULATION request=') for x in events)==8 and
            any('calls=8 frames=3' in x for x in events),'grouped journal')
    rows=job(item)
    test=meta['pins'][meta['stock_program']]
    require(rows[:2]==[f"verified {name} {new['selector']} {test} {meta['pins']['cli']}",'prefix ready'],'selected runner')
    exit_record=re.fullmatch('exit 0 ([0-9.]+) ([0-9]+) ([a-f0-9]{64})',rows[2])
    require(exit_record,'native test exit')
    seconds,length,digest=exit_record.groups()
    require(int(length)==new['raw_bytes'] and digest==new['raw_sha256'] and
            float(seconds)+0.01>=float(new['duration_seconds']),'caller bytes and timing')
    for trial in (prior,new):
        require(0<trial['cooldown_ms']<=300000 and float(trial['duration_seconds'])*1000>=trial['cooldown_ms'],'real restart budget')
    watch=[s.replace('remaining_ms=*','remaining_ms='+str(new['cooldown_ms'])) for s in events
           if s.startswith(('B04_WINDOW ','B04_FIFTH ','B04_FIFTH_REVOKED '))]
    require(rows[3:-5]==watch and rows[-5]=='test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 26 filtered out; finished in '
            +new['duration_seconds']+'s','same observed events')
    receiver=record['receiver']
    require(receiver['report_sha256']!=record['previous_report']==held['previous_report'],'distinct session reports')
    require(receiver['after']==meta['expected_after'] and receiver['commands']==meta['commands'] and
            len(receiver['commands'])==14,'calibrated receiver')
    require(render(receiver['linked'])==render(dict(meta['calibration'],relay_bindings_checked=True)) and
            receiver['linked']['hepta_exit_verified'] is False,'independent receiver scope')
    payload=render(receiver['linked'])
    require(len(payload)==receiver['linked_bytes'] and sha(payload)==receiver['linked_sha256'],'linked bytes')
    actions=['packet-status','submit']+['packet-status']*5
    require(rows[-4:]==[f'progress {actions!r} 7 True','after [1, 0]','complete '+name,
                        f'checked {name} {sha(payload)} {len(payload)}'],'target exit')
    return dict(run=name,selector=new['selector'],caller_sha256=digest,scheduler_exit=0,caller_exit=0,
                test_passes=1,excluded=26,seconds=new['duration_seconds'],cooldown_ms=new['cooldown_ms'],
                phases=len(events),same_as_108_except_remaining_ms=True,history_worker_fourth=True,
                ordinary_worker_fourth_reopen=True,retained_history_recovered_from_dispatch_copy=True,
                prior3_denied_after_withdrawal=True,revision5_granted_explicitly=True,
                fifth_by_ordinary_worker=True,fifth_completed_reopened=True,
                revision5_denied_after_withdrawal=True if revoke else None,provider_requests=5,
                deliveries=1,route_calls=8,journal_frames=3,first_capture=False,next_capture=False,
                helper_exit=0,cli_exit_count=13,after_depths=[1,0],prefix_submits=1,task_submits=1)


def verify(meta,data,jobs):
    require(set(jobs)=={'copy','fresh','revoke'} and set(data['cases'])==set(KEYS),'three jobs, two cases')
    verify_copies(meta,data,jobs['copy'])
    results=[verify_case(k,data['cases'][k],jobs[role],meta) for k,role in KEYS.items()]
    require(data['distinct_session_tags']==4 and
            len({data['cases'][k]['receiver']['report_sha256'] for k in KEYS})==2,'independent controlled origins')
    return dict(scope='controlled historical compatibility only',tree=data['tree'],commit=meta['commit'],
                chain=data['chain'],test_program_sha256=meta['pins'][meta['stock_program']],
                stock_worker_sha256=meta['pins'][STOCK],retained_worker_sha256=meta['pins'][RETAINED],
                tested=2,passed=2,copied_files=6,from_build_115=5,distinct_task_inputs=1,cli_calls=26,helpers=2,
                rev5_denial_tests=1,stock_only=False,external_adoption=False,
                production=False,independent_quality_evidence=False,cases=results)


if __name__=='__main__':
    print(render(verify(*inputs())).decode(),end='')
