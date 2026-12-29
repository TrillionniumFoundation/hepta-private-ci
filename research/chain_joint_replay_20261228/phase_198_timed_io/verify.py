"""Offline check of fixed binary, original selectors, application trace and restricted sync durations."""
import base64
from decimal import Decimal
import json
import lzma
from pathlib import Path
import re
import runpy
import zlib

D=Path(__file__).resolve().parent
P=runpy.run_path(str(D/'prior181.py'))
need,sha,table=(P[k] for k in ('need','sha','table'))
PROGRAM='6d881c8dd86aa6c6be29cc95d826ea55d6455c7ff1343cc16a3053a310967970'
ROSTER='aff7c61c74e6fd05be77b8ce28ecfb69e72ab255584fac8cf262c229f2426145'
FLAGS=['-ff','-qq','-ttt','-T','-y','-e','trace=fsync,fdatasync','-e','signal=none']
SELECTORS=['delete-test-'+str(i)for i in (10,11,12)]


def read(name):
    return (D/name).read_text()


def receipt(name):
    job=json.loads(read(name+'.receipt.json'))
    need(job['host']=='ai395' and job['job_id']==read(name+'.job').strip()and
         job['state']=='succeeded' and job['exit']==0,'wrapper receipt')
    return job['output']


def unpack(log):
    line,encoded=log.strip().splitlines()
    payload=zlib.decompress(base64.b64decode(encoded,validate=True))
    need(line==f'seal {len(encoded)} {sha(encoded.encode())} {len(payload)} {sha(payload)}','seal')
    obj=json.loads(payload)
    need(sha(obj.get('attempts',obj.get('calls')).encode())==obj['sha'],'attempt list')
    return obj


def inputs():
    stamp=read('MANIFEST195')
    need(sha(stamp.encode())=='752e6c9f190275797bf07684e30ce497fd1e8ad330302213822d8ffdbd96562b','prior manifest')
    entries={n:h for h,n in (line.split('  ')for line in stamp.splitlines())}
    for label,name in [('prior181.py','prior181.py'),('probe.py','probe.py'),('inputs.xz64','inputs.xz64'),
                       ('prior195.json','collect.receipt.json'),('earlier195.json','result.json')]:
        need(sha((D/label).read_bytes())==entries[name],'bound '+label)
    basis=json.loads(read('earlier195.json'))
    src=json.loads(lzma.decompress(base64.b64decode(read('inputs.xz64').strip(),validate=True)))
    P['source'](src)
    need(basis['tree']==P['TARGET'] and basis['binary']==PROGRAM and basis['roster']==ROSTER,'previous program')
    tests=src['raw']['traced']
    start=tests[tests.index('fn start_observed('):tests.index('fn stop(mut self) -> CellRendezvousReportV1')]
    need(start.index('CellProviderDirectoryV1::open(')<start.index('thread::spawn(')<start.index('serve_cell_rendezvous_with_ready('),
         'caller opens before serving thread')
    need('request_timeout: Duration::from_millis(250)'in start and tests.count('join("rendezvous")')>=3,'test role')
    prior=unpack(json.loads(read('prior195.json'))['output'])
    picks=[r for r in map(json.loads,prior['attempts'].splitlines())if r['label']in SELECTORS]
    need([r['label']for r in picks]==SELECTORS and all(r['sha256']==PROGRAM for r in picks),'original order')
    return prior,picks


def hydrate():
    pre,picks=inputs()
    status=receipt('paired')
    gate='ready '+P['TARGET']+' '+PROGRAM+' '+ROSTER+' ext4 259:2'
    need(status.splitlines().count(gate)==2,'before and after')
    data=unpack(receipt('collect'))
    rows=list(map(json.loads,data['calls'].splitlines()))
    paired=len(rows)==6
    need(len(rows)in (3,6) and len(data['logs'])==len(rows),'three original cases per group')
    need('completed '+str([x['rc']for x in rows])+' prior_attempts_sha256 '+pre['sha']in status,'exits')
    if paired:
        need('instrumentation True True'in status and 'check 0 '+ROSTER in status,'trace support')
    else:
        need('instrumentation False False'in status or 'instrumentation True False'in status,'no trace group')
    for k,r in enumerate(rows):
        want=picks[k%3]
        observed=k>=3
        label=('sync-' if observed else 'base-')+str(10+k%3)
        need(r['name']==label and r['original']==want['label'] and r['argv']==want['argv'] and
             r['binary']==PROGRAM and r['device']=='ext4 259:2','same program and arguments')
        need(r['trace']==observed and (r.get('flags')==FLAGS if observed else 'flags'not in r and 'syncs'not in r),'scope')
        body=data['logs'][label]
        need(r['bytes']==len(body.encode()) and sha(body.encode())==r['log_sha256'],'full test output')
        need(r['rc']in (0,101) and f"end {label} {r['rc']} {r['invocation_ns']} {r['log_sha256']} {len(r.get('syncs',[]))} "in status,
             'per-call status')
        need('test '+r['argv'][0]+' ...' in body and
             ('test result: ok. 1 passed; 0 failed;'if r['rc']==0 else'test result: FAILED. 0 passed; 1 failed;')in body,'harness')
    return rows,data['logs']


SCHEDULE=[(str(g)+str(pos),letter)for g,word in enumerate(['ABBA','BAAB'],1)for pos,letter in enumerate(word,1)]


def combined():
    b=read('paired.py')
    e=read('extend.py')
    need(b[b.index('def trial('):b.index('codes=[trial')].replace('def trial(case,tracer):','def trial(case,tracer,slot):').replace(
         "name=('sync-' if tracer else 'base-')+index","name=slot+'-'+('sync-' if tracer else 'base-')+index").strip()
         ==e[e.index('def trial('):e.index("tracer=shutil.which")].strip(),'same native execution')
    for launcher in (b,e):
        need(all(q in launcher for q in ["TC_LAB_JOURNAL='delete'","TRNM_TRACE_DISCOVERY_BUDGET='1'",
            "TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp)","'trace=fsync,fdatasync'","'signal=none'",
            'original=case','placement()==fs','before==(w/','timeout=560']),'same profile')
    original,picks=inputs()
    first,logs=hydrate()
    need(len(first)==6,'initial AB')
    status=receipt('extend')
    gate='ready '+P['TARGET']+' '+PROGRAM+' '+ROSTER+' ext4 259:2'
    need(status.splitlines().count(gate)==4 and 'instrumentation True True'in status and 'check 0 '+ROSTER in status,'extension gates')
    need(re.findall(r'^slot (\d+) (\w)$',status,re.M)==SCHEDULE[2:],'slot control')
    extra=unpack(receipt('collectx'))
    more=list(map(json.loads,extra['calls'].splitlines()))
    need(len(more)==len(extra['logs'])==18 and 'completed '+str([r['rc']for r in more])+' prior_attempts_sha256 '+original['sha']in status,'18 calls')
    joined={**logs,**extra['logs']}
    need(len(joined)==24,'24 different records')
    for pos,r in enumerate(first+more):
        slot,letter=SCHEDULE[pos//3]
        i=pos%3
        expected=picks[i]
        suffix=('sync'if letter=='B'else'base')+'-'+str(10+i)
        label=(slot+'-' if pos>=6 else '')+suffix
        need(r['name']==label and r['original']==expected['label'] and r['argv']==expected['argv'] and
             r['binary']==PROGRAM and r['device']=='ext4 259:2','same device/program/selector')
        need(r['trace']==(letter=='B') and (r.get('flags')==FLAGS if letter=='B' else 'flags'not in r and 'syncs'not in r),'event scope')
        body=joined[label]
        need(r['bytes']==len(body.encode()) and sha(body.encode())==r['log_sha256'],'test log')
        if pos>=6:
            need(f"end {label} {r['rc']} {r['invocation_ns']} {r['log_sha256']} {len(r.get('syncs',[]))} "in status,'job log')
        r.update(slot=slot,arm=letter,index=i+10)
    return first+more,joined


def captures(log):
    blocks=[]
    for part in re.split(r'(?=^cell_rendezvous_timing schema=)',log,flags=re.M)[1:]:
        panicking=bool(re.search(r'^cell_rendezvous_timing_buffer role=caller .* panicking=true$',part,re.M))
        blocks.extend(P['V']['captures'](part,panicking))
    return blocks


def application(record,log):
    label=record['name']
    need(record['rc']in (0,101) and 'test '+record['argv'][0]+' ...'in log,'case label')
    results=re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;',log)
    need(results and results[-1]==(('ok','1','0','0') if not record['rc'] else ('FAILED','0','1','0')),'outer result')
    if record['index']==11 and not record['rc']:
        kids=re.findall(r'consumer pid=(\d+) sequence=(\d+) case=(\w+) retained=1',log)
        need(len(results)==3 and len(set(pid for pid,s,c in kids))==2 and sorted((s,c)for pid,s,c in kids)==
             [(s,c)for s in ('1','2')for c in ('byte','connection')],'consumer process replay')
    failures=re.findall(r'discovery/tests.rs:(\d+:\d+):',log)
    contexts=captures(log)
    radio=re.findall(r'cell_discovery phase=exchange ordinal=(\d+) kind=([12]) last_stage=(\w+) elapsed_ns=(\d+) received_bytes=(\d+) failure=(.+)$',log,re.M)
    service=[]
    local_requests=[]
    for group,block in enumerate(contexts):
        roles=block['server']
        clocks=[e for e in block['caller']if e['stage']=='request_deadline']
        finishes=[e for e in block['caller']if e['stage']=='client_exchange']
        for first,end in zip(clocks,finishes,strict=True):
            need(first['kind']==end['kind'] and first['ordinal']==end['ordinal'] and first['sequence']<end['sequence']
                 and 0<first['deadline_ns']-first['at_ns']<=200000000,'client limits')
            local_requests.append((group,first,end))
        for ordinal in sorted(set(x['ordinal']for x in roles)):
            events=[x for x in roles if x['ordinal']==ordinal]
            if not any(x['stage']=='request_deadline'for x in events):
                continue
            kinds=set(x['kind']for x in events if x['kind']is not None)
            need(len(kinds)<=1,'server kind')
            kind=next(iter(kinds),None)
            def stage(tag,ignore_begin=True):
                hits=[x for x in events if x['stage']==tag and (not ignore_begin or x['outcome']!='begin')]
                need(len(hits)<=1,tag)
                return hits[0]if hits else None
            clock=stage('request_deadline')
            limit=clock['deadline_ns']
            need(0<limit-clock['at_ns']<=250000000,'original server limit')
            tx=stage('directory_write_commit')
            op=stage('server_directory_accept') if kind==2 else stage('server_directory_records')
            changed=stage('directory_clock_cas')
            reuse=stage('directory_reuse_floor')
            read=stage('directory_readback_commit')
            writer=stage('server_final_write')
            frame=stage('server_frame_ready')
            commit_start,commit_end=P['V']['interval'](events,'directory_write_commit',tx['outcome']) if tx else (None,None)
            if tx:
                need((changed is None)!=(reuse is None) and (reuse is None or kind==1),'clock and reuse')
            service.append(dict(group=group,server_ordinal=ordinal,server_kind=kind,clock_cas=bool(changed),floor_reuse=bool(reuse),
                server_request_at=clock['at_ns'],
                commit_observed=bool(tx),commit_result=tx['outcome']if tx else None,
                commit_start_at=commit_start,commit_end_at=commit_end,server_limit_at=limit,
                commit_ns=commit_end-commit_start if tx else None,commit_minus_server_limit_ns=commit_end-limit if tx else None,
                directory_result=op['outcome']if op else None,readback_completed=bool(read and read['outcome']=='ok'),
                server_frame_bytes=frame['value']if frame else None,final_write_result=writer['outcome']if writer else None))
    # Single-thread rendezvous accepts connections sequentially. If a timeout prevented
    # a connection from being served, retain unpaired events rather than filling gaps.
    aligned=len(service)==len(radio) and all(s['server_kind']==int(c[1]) for s,c in zip(service,radio))
    events=[]
    current=iter(local_requests)
    for i,(local,kind,last,ns,size,error)in enumerate(radio):
        row=dict(name=label,slot=record['slot'],arm=record['arm'],index=record['index'],exchange=i+1,kind=int(kind),
                 ordinal=int(local),last_stage=last,exchange_ns=int(ns),received=int(size),error=error,
                 process='consumer' if record['index']==11 and kind=='1' else 'parent',ordered_match=aligned)
        if aligned:
            row.update(service[i])
        if row['process']=='parent':
            group,first,end=next(current)
            need(first['kind']==int(kind) and first['ordinal']==int(local) and
                 (not aligned or group==row['group']),'caller chronology')
            row.update(caller_start_at=first['at_ns'],caller_limit_at=first['deadline_ns'],
                       caller_end_at=end['at_ns'],caller_result=end['outcome'])
            if aligned:
                row['server_start_minus_caller_limit_ns']=row['server_request_at']-first['deadline_ns']
                if i and service[i-1]['group']==group and service[i-1]['commit_observed']:
                    prev=service[i-1]
                    row['previous_commit_overlap_ns']=P['V']['overlap']((first['at_ns'],first['deadline_ns']),
                        (prev['commit_start_at'],prev['commit_end_at']))
                    row['previous_commit_to_server_request_ns']=row['server_request_at']-prev['commit_end_at']
            if row.get('commit_observed'):
                row.update(commit_minus_caller_limit_ns=row['commit_end_at']-first['deadline_ns'],
                           caller_room_at_commit_ns=first['deadline_ns']-row['commit_start_at'])
        events.append(row)
    need(next(current,None)is None,'caller sequence complete')
    if not aligned:
        for event in service:
            events.append(dict(name=label,slot=record['slot'],arm=record['arm'],index=record['index'],
                               exchange=None,ordered_match=False,**event))
    failed=[x for x in events if x.get('last_stage') not in (None,'complete')]
    result=dict(name=label,slot=record['slot'],arm=record['arm'],index=record['index'],exit=record['rc'],
        duration_ns=record['invocation_ns'],output_sha256=record['log_sha256'],child_runs=len(results)-1,
        failure_location='/'.join(failures),attempted=len(radio),service_events=len(service),order_matches=aligned,
        first_failed_kind=failed[0]['kind'] if failed else None,
        first_failed_stage=failed[0]['last_stage'] if failed else None,
        rejected_bootstraps=sum(int(x)for x in re.findall(r'^cell_discovery phase=selection .*?rejected_bootstraps: (\d+)',log,re.M)),
        completed_announcements=sum(e.get('kind')==2 and e.get('last_stage')=='complete'for e in events),
        completed_queries=sum(e.get('kind')==1 and e.get('last_stage')=='complete'for e in events))
    return result,events


def trace_calls(record):
    threads=[]
    for item in record.get('syncs',[]):
        need(sha(item['calls'].encode())==item['view_sha256'] and P['valid'](item['original_sha256']),'sync hashes')
        calls=[]
        for line in item['calls'].splitlines():
            x=re.fullmatch(r'(\d+\.\d+) (f(?:data)?sync)\((\d+)<\$TMP/([^>]+)>\)\s+= 0 <(\d+\.\d+)>',line)
            need(x,'successful file sync of own temporary fixture')
            rest=x[4].split('/',1)
            name='' if len(rest)==1 else rest[1]
            role={'':'dir','rendezvous':'main','rendezvous-journal':'journal'}.get(name,'other')
            calls.append(dict(start_ns=int(Decimal(x[1])*10**9),kind=x[2],fd=int(x[3]),duration_ns=int(Decimal(x[5])*10**9),role=role))
        need(calls and all(a['start_ns']<=b['start_ns']for a,b in zip(calls,calls[1:])),'thread order')
        threads.append((item['thread'],calls))
    return sorted(threads,key=lambda t:t[1][0]['start_ns'])


def syncs(record,events):
    if record['arm']=='A':
        return [],[]
    threads=trace_calls(record)
    batches=[]
    roles=[]
    for tid,calls in threads:
        kinds=[x['role']for x in calls]
        exclusively=all(t!='other'for t in kinds)
        if 'main' in kinds and exclusively:
            n=len(calls)//4
            need(n>0 and kinds==['journal','dir','journal','main']*n,'serving thread pattern')
            for first in range(0,len(calls),4):
                chunk=calls[first:first+4]
                need(chunk[0]['fd']==chunk[2]['fd'],'same journal within group')
                batches.append((tid,chunk))
            role='server'
        elif 'main' in kinds:
            role='fixture_open'
        else:
            role='other_fixture_work'
        roles.append(dict(name=record['name'],thread=tid,role=role,syncs=len(calls),
            journal=kinds.count('journal'),main=kinds.count('main'),dir=kinds.count('dir'),other=kinds.count('other'),
            total_sync_ns=sum(x['duration_ns']for x in calls)))
    changes=[r for r in events if r.get('clock_cas') and r.get('commit_result')=='ok']
    need(len(batches)==len(changes),'one synchronous batch per changed directory commit')
    applied=[]
    group_thread={}
    for (tid,chunk),row in zip(batches,changes):
        prior=group_thread.setdefault(row['group'],tid)
        need(prior==tid and len(set(group_thread.values()))==len(group_thread),'one serving thread per capture')
        durations=[c['duration_ns']for c in chunk]
        total=sum(durations)
        nested=chunk[-1]['start_ns']+durations[-1]-chunk[0]['start_ns']
        need(total<=nested+4000 and nested<=row['commit_ns']+4000,'timing consistency')
        maximum=max(durations)
        largest=('journal_first','dir','journal_second','db')[durations.index(maximum)]
        applied.append(dict(name=record['name'],slot=record['slot'],index=record['index'],group=row['group'],
            server_ordinal=row['server_ordinal'],kind=row['server_kind'],thread=tid,journal_first_ns=durations[0],dir_ns=durations[1],
            journal_second_ns=durations[2],db_ns=durations[3],sum_ns=total,first_to_last_ns=nested,
            commit_ns=row['commit_ns'],residual_ns=row['commit_ns']-total,
            sync_share_ppm=total*1000000//row['commit_ns'],sum_over_200ms=total>200000000,max_sync_ns=maximum,
            longest=largest,individual_over_200ms=sum(n>200000000 for n in durations),
            commit_minus_server_limit_ns=row['commit_minus_server_limit_ns'],directory_result=row['directory_result']))
    return roles,applied


def summary(values):
    if not values:
        return dict(count=0)
    return P['stats'](values)


def analyse(rows,logs):
    outer=[]
    all_events=[]
    all_threads=[]
    all_flush=[]
    for item in rows:
        row,events=application(item,logs[item['name']])
        threads,flush=syncs(item,events)
        row['trace_sync_batches']=len(flush)if item['trace']else None
        row['missing_commit']=sum(e.get('commit_observed') is False for e in events)
        row['never_reached_query']=not any(e.get('kind')==1 for e in events)
        outer.append(row)
        all_events.extend(events)
        all_threads.extend(threads)
        all_flush.extend(flush)
    return outer,all_events,all_threads,all_flush


def compute():
    cases,events,threads,batches=analyse(*combined())
    need(len(cases)==24,'complete design')
    summary_rows=[]
    for slot,arm in SCHEDULE:
        group=[x for x in cases if x['slot']==slot]
        need([x['index']for x in group]==[10,11,12] and all(x['arm']==arm for x in group),'three per slot')
        summary_rows.append(dict(group=slot[0],position=slot[1],slot=slot,arm=arm,total=3,
             passed=sum(x['exit']==0 for x in group),results=[x['exit']for x in group],
             first_failure_kind=[x['first_failed_kind']for x in group]))
    arms={}
    for arm in ('A','B'):
        g=[x for x in cases if x['arm']==arm]
        items=[e for e in events if e['arm']==arm]
        need(len(g)==12,'balanced arms')
        arms[arm]=dict(cases=len(g),passed=sum(x['exit']==0 for x in g),
            first_failed_announcement=sum(x['first_failed_kind']==2 for x in g),
            first_failed_query=sum(x['first_failed_kind']==1 for x in g),
            failed_other=sum(x['exit']!=0 and x['first_failed_kind']is None for x in g),
            no_query_attempted=sum(x['never_reached_query']for x in g),
            absent_commit=sum(x['missing_commit']for x in g),unaligned=sum(not x['order_matches']for x in g),
            expired_before_server=sum(e.get('server_start_minus_caller_limit_ns',0)>0 for e in items),
            expired_before_commit=sum(e.get('caller_room_at_commit_ns',0)<0 for e in items),
            header_timeouts=sum(e.get('last_stage')=='reply_header' and 'WouldBlock' in e.get('error','') for e in items),
            server_refusals=sum(e.get('directory_result')=='absolute_deadline'for e in items),
            readbacks=sum(bool(e.get('readback_completed')) for e in items),
            announcements=sum(e.get('kind')==2 for e in items),queries=sum(e.get('kind')==1 for e in items),
            changed_commit_ns=summary([e['commit_ns']for e in items if e.get('clock_cas') and e.get('commit_observed')]),
            reuse_commit_ns=summary([e['commit_ns']for e in items if e.get('floor_reuse')and e.get('commit_observed')]),
            per_selector={i:sum(x['index']==i and x['exit']==0 for x in g)for i in (10,11,12)})
    sync_report={}
    for outcome in sorted(set(q['directory_result']for q in batches),key=str):
        group=[q for q in batches if q['directory_result']==outcome]
        sync_report[outcome or 'unknown']=dict(over_200ms=sum(x['sum_over_200ms']for x in group),
            residual_over_200ms=sum(x['residual_ns']>200000000 for x in group),
            over_250ms=sum(x['sum_ns']>250000000 for x in group),
            any_individual_over_200ms=sum(x['individual_over_200ms']>0 for x in group),
            longest_count={k:sum(x['longest']==k for x in group)for k in ('journal_first','dir','journal_second','db')},**{
          k:summary([x[k]for x in group])for k in ('sum_ns','commit_ns','residual_ns','sync_share_ppm',
                       'journal_first_ns','dir_ns','journal_second_ns','db_ns')})
    result=dict(program=PROGRAM,tree=P['TARGET'],roster=ROSTER,storage='ext4 259:2',sequence=['ABBA','BAAB'],
        positions=summary_rows,arms=arms,serving_sync_B=sync_report,
        measured_unrelated_processes=False,causal_effect_identified=False,production_activation=False)
    return {'tests.csv':table(cases),'exchanges.csv':table(events),'threads.csv':table(threads),
            'syncs.csv':table(batches),'result.json':json.dumps(result,sort_keys=True,indent=2)+'\n'}


def verify_files():
    files={'MANIFEST195','prior181.py','prior195.json','earlier195.json','probe.py','inputs.xz64','verify.py','tests.py',
           'tests.csv','exchanges.csv','threads.csv','syncs.csv','result.json','README.md'}
    files.update(s+suffix for s in ('paired','collect','extend','collectx')for suffix in ('.job','.py','.receipt.json'))
    seen=set()
    for line in read('SHA256SUMS').splitlines():
        h,n=line.split('  ')
        need(n in files and n not in seen and not (D/n).is_symlink() and sha((D/n).read_bytes())==h,'manifest')
        seen.add(n)
    need(seen==files,'complete packet')


if __name__=='__main__':
    verify_files()
    records=compute()
    need(all(read(k)==v for k,v in records.items()),'computed output')
    print('PASS retained calls',[(r['slot'],r['arm'],r['passed'])for r in json.loads(records['result.json'])['positions']])
