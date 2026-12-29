"""Offline recomputation of each host's recorded SQLite journal comparison."""
import argparse
import base64
import difflib
import json
import lzma
from pathlib import Path
import re
import runpy
import zlib

D=Path(__file__).resolve().parent
V=runpy.run_path(str(D/'probe.py'))
need,sha,oid,tree,stats,table,valid=(V[k]for k in ('need','sha','oid','tree','stats','table','valid'))
P='trillionnium/crates/trnm-data-availability/src/cell/'
DISC=P+'discovery/'
BATCH=P+'version_retention/tests/shard_plan_capacity.rs'
DIR=DISC+'directory.rs'
TESTS=DISC+'tests.rs'
A='573c14646c086c0c1eae169bc01ffb5ffc0a5ff0'
PARENT='bfe65a15dbffd956c818c689b3d6ba99cdd0276f'
TARGET='1ce7a71f52cb8c0de194a5fa8e92a5875d2df254'
STORED='451c837f089f2612f12004490f88cbedc87a1718'
NAMES=['cell::discovery::directory::'+s for s in ['scratch_journal_reopen_and_first_two_updates',
   'first_publication_rebinds_reads_and_reopens_without_metadata_writes',
   *['deadline_tests::'+op+'_'+step+'_contention_keeps_original_deadline'
       for op in ['lookup','publish'] for step in ['commit','owner','writer']],
   'same_clock_tests::server_lookup_reuses_only_a_confirmed_clock_and_rechecks_after_reopen',
   'same_clock_tests::server_lookup_still_waits_for_commit_and_preserves_the_original_deadline']]+V['NAMES']
ARMS=('delete','wal')
ORDER=[(i,arm) for i in range(13)for arm in (ARMS[::-1] if i%2 else ARMS)]
RAW={'desktop':'ae9c5033bb4080eca7c2535db93e747950a120fbccd5718fc883aa9760a80801',
     'rog':'96cf41777583b08036c000a2285a15b0cf2a59ddc3e879fea993d2af6846e17e'}


def patch(p,before,after):
    return ''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/'+p,tofile='b/'+p))


def source(src):
    idx=dict(src['index'])
    raw=src['raw']
    need(tree(idx)==A and sum(x[2]for x in idx.values())==41916,'published 174 tree')
    for path,txt in raw.items():
        if path.startswith(P):
            need(idx[path]==['100644',oid('blob',txt.encode()),1],path)
    a=src['release']['resume174']
    b=src['release']['busy176']
    need(a['tree']==A and a['dest']==a['after']==b['parent'] and b['ancestor']==A and b['tree']==PARENT and
         b['dest']==b['after']=='db73cd192f57f1ed6e9f98d14e9fa1b15deb5087','release')
    need(a['files']==[[BATCH,idx[BATCH][1]]] and b['files']==[[BATCH,'1f51a64ec235ec4334cac4b419d911b83ee66357']],'single parent edit')
    idx[BATCH]=['100644',b['files'][0][1],1]
    need(tree(idx)==PARENT,'176 tree')
    need(patch(DIR,raw[DIR],raw['draft'])==src['journal_patch'] and patch(TESTS,raw[TESTS],raw['traced'])==src['tests_patch'],'inputs')
    need(sha(src['tests_patch'].encode())=='b97776cc9bf4622a7fc9e0875bfdbbaaa02e423149215b5a22442dec9eb9cbee','same instrumentation')
    for path,name in [(DIR,'formatted'),(TESTS,'traced')]:
        idx[path]=['100644',oid('blob',raw[name].encode()),1]
    need(tree(idx)==TARGET and idx[DIR][1]==STORED and idx[TESTS][1]=='7159c5a6fb7e5a08669811099185c34dcceb7f0f','tested tree')
    text=raw['formatted']
    start='    pub(super) fn accept_verified('
    end='fn validate_schema('
    need(text[text.index(start):text.index(end)]==raw[DIR][raw[DIR].index(start):raw[DIR].index(end)],'admission and records')
    requires=['return (0x4344_5832, 2, "wal")','(APPLICATION, 1, "delete")',
              '(app, version) == (0, 0) || (app, version) == (format, revision)',
              'db.pragma_update(None, "synchronous", "FULL")?;', '&& sync == 2','&& journal == mode',
              'CellProviderDirectoryV1::open(&foreign, context).is_err()', 'assert_eq!(fs::read(&foreign).unwrap(), before)',
              '["lab", "lab-wal", "lab-shm", "lab-journal"]',
              'std::io::ErrorKind::NotFound => 0', 'assert_eq!(fresh.state.lock().unwrap().observed_revision, 2)',
              'maximum_database_bytes: MAX_PAGES * 4096', 'database_bound_includes_journal_or_rss: false',
              'const MAX_PAGES: u64 = 4096;', 'assert_eq!(n, expect);','measure("new", 0);','measure("written", n);','measure("reopened", 2);',
              'Duration::from_millis(50)','reader must still block COMMIT']
    need(all(x in text for x in requires),'journal semantics')
    checks=raw[DISC+'directory_deadline_tests.rs']
    need(all(x in checks for x in ['REQUEST_BUDGET: Duration = Duration::from_millis(100)',
         'TransactionBehavior::Deferred','TransactionBehavior::Immediate','SELECT count(*) FROM {META_TABLE}',
         'sqlite_contention(Operation::Lookup, true)','sqlite_contention(Operation::Publish, true)',
         'expect_err("contended operation succeeded after its deadline")']),'reader contract')
    need(checks.index('let result = action(Instant::now() + REQUEST_BUDGET);') < checks.index('done_tx.send(result)')
         < checks.index('done_rx.recv_timeout(HANDSHAKE_BUDGET)') < checks.index('release();') < checks.index('.expect_err('),'held reader order')
    contention=checks[checks.index('fn sqlite_contention('):checks.index('fn lookup_owner_contention_')]
    need(contention.index('let before = snapshot(&directory);') < contention.index('let error = refusal_while_held(')
         < contention.index('require_budget_refusal(error);') < contention.index('assert_eq!(snapshot(&directory), before);')
         < contention.index('drop(directory);'),'same open directory after refusal')
    need('Invalid("discovery absolute deadline")' in checks and 'ErrorCode::DatabaseBusy' in checks,'refusal types')
    need('declare_tests!()' in text.splitlines()[711] and 'reader must still block COMMIT' in text.splitlines()[800],'test locations')
    return patch(DIR,raw[DIR],text)+src['tests_patch']


def control(src,r):
    need(r['roots']==[PARENT]+[TARGET]*4 and r['final']==r['tree']==TARGET,'checkpoints')
    need(r['blob']==STORED and r['digest']==sha(src['raw']['formatted'].encode()) and
         r['patch_sha256']==sha((src['journal_patch']+src['tests_patch']).encode()),'source binding')
    need((r['state'],r['outer_exit'],r['selected'],r['size'])==('succeeded',0,13,1002),'wrapper and list')
    need(len(r['calls'])==len(r['codes'])==26 and r['terminal']==max(r['codes']),'terminal')
    gates=r['stages']
    need(set(gates)=={'first-dev','first-rustfmt','first-format','staged-first','build-first','first-lint'}
         and all(rc==0 and n>=0 and valid(h)for rc,n,h in gates.values()),'build and lint')
    required=["args=['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']",
              "execute('build-'+label,lib+['--no-run'])","execute(label+'-lint',['cargo','clippy',*args,'--lib','--tests','--','-D','warnings'])",
              "os.environ['TRNM_TRACE_DISCOVERY_BUDGET']='1'",
              "for arm in (['wal','delete']if i%2 else ['delete','wal']):",
              "os.environ['TC_LAB_JOURNAL']='isolated-wal-2'if arm=='wal'else 'delete'","os.nice(10)"]
    need(all(x in r['controls'] for x in required),'arm configuration')


def unpack(host,raw,seal):
    need(sha(raw)==RAW[host],'fixed archive')
    payload=zlib.decompress(base64.b64decode(raw,validate=True))
    need(seal==f'seal {len(raw)} {sha(raw)} {len(payload)} {sha(payload)}\n','seal')
    j=json.loads(payload)
    need(sha(j['attempts'].encode())==j['sha'],'attempt journal')
    rows=list(map(json.loads,j['attempts'].splitlines()))
    need(len(j['logs'])==len(rows)==len(set(x['file'] for x in rows))==26,'calls')
    return rows,j['logs']


def snapshot_detail(output):
    # The Rust assertion at the macro expansion compares the fresh state on the
    # left against the previously captured metadata and provider on the right.
    found=re.findall(r'^\s*(left|right): (\[\[Integer\(1\).*)$',output,re.M)
    need([side for side,_ in found]==['left','right'],'snapshot sides')
    columns=('context','clock','revision','manifest','owner','sequence','wire','digest','source','prefix')
    snapshots={}
    for side,value in found:
        data=[bytes(json.loads(x)) for x in re.findall(r'Blob\((\[[0-9, ]+\])\)',value)]
        need([len(x) for x in data]==[128,8,8,32,32,8,335,32,17,17],'snapshot columns')
        snapshots[side]=dict(zip(columns,data))
    def numeric(side,name):
        return int.from_bytes(snapshots[side][name],'big')
    changed=[k for k in columns if snapshots['left'][k]!=snapshots['right'][k]]
    return dict(before_revision=numeric('right','revision'),observed_revision=numeric('left','revision'),
                before_sequence=numeric('right','sequence'),observed_sequence=numeric('left','sequence'),
                clock_delta=numeric('left','clock')-numeric('right','clock'),changed_columns=changed,
                refusal_category='absolute_deadline_or_database_busy',independent_reopen=None)


def asymmetric_timeout(block):
    """Caller timed out yet this server completed its publication and final write."""
    one,window,overlap=(V[k]for k in ('single','interval','overlap'))
    c,s=block['caller'],block['server']
    request=one(c,'request_deadline','fixed')
    marker=one(c,'fixture_announce','observed')
    need(marker['value']==1 and marker['sequence']+1==request['sequence'],'first endpoint')
    end=one(c,'client_exchange','io')
    hdr=window(c,'client_reply_header','io')
    need(request['kind']==2 and end['io_kind']=='Some(WouldBlock)' and end['os_error']=='Some(11)','caller ended')
    final=one(s,'server_final_write','ok')
    timer=one(s,'request_deadline','fixed')
    need(0<request['deadline_ns']-request['at_ns']<=200000000 and
         0<timer['deadline_ns']-timer['at_ns']<=250000000,'asymmetric timing windows')
    ready=one(s,'server_frame_ready','observed')
    read=window(s,'server_header_read')
    op=window(s,'server_directory_accept')
    tx=window(s,'directory_write_commit')
    rb=window(s,'directory_readback_begin')
    rc=window(s,'directory_readback_commit')
    writer=window(s,'server_final_write')
    idle=(one(s,'last_idle_start','observed')['at_ns'],one(s,'last_idle_end','observed')['at_ns'])
    need(tx[0]<request['deadline_ns']<=hdr[1]<=end['at_ns']<tx[1]<=rb[0]<=rb[1]<=rc[0]<=rc[1]<=op[1]<=writer[0]
         <=writer[1]<=timer['deadline_ns'],'asymmetric deadlines')
    need(final['kind']==2 and final['ordinal']==1 and final['service']==0 and ready['value']==41,'complete frame')
    return dict(caller_seq_begin=request['sequence'],caller_seq_end=end['sequence'],caller_deadline_at=request['deadline_ns'],
        caller_fixed_at=request['at_ns'],caller_end_at=end['at_ns'],caller_remaining_ns=end['remaining_ns'],
        server_service=0,server_ordinal=1,server_seq_first=next(x['sequence']for x in s if x['ordinal']==1),
        server_seq_last=final['sequence'],server_deadline_at=timer['deadline_ns'],last_idle_ns=idle[1]-idle[0],
        accept_observed_at=one(s,'accept_after_deadline','observed')['at_ns'],
        header_start_at=hdr[0],header_end_at=hdr[1],header_ns=hdr[1]-hdr[0],request_header_ns=read[1]-read[0],
        directory_start_at=op[0],directory_end_at=op[1],directory_ns=op[1]-op[0],before_commit_ns=tx[0]-op[0],
        commit_start_at=tx[0],commit_end_at=tx[1],commit_ns=tx[1]-tx[0],commit_minus_caller_limit_ns=tx[1]-request['deadline_ns'],
        commit_minus_server_limit_ns=tx[1]-timer['deadline_ns'],header_commit_overlap_ns=overlap(hdr,tx),
        header_idle_overlap_ns=overlap(hdr,idle),commit_after_header_ns=tx[1]-hdr[1],frame_bytes=ready['value'],
        final_write_ns=writer[1]-writer[0],final_write_result='ok',final_write_remaining_ns=timer['deadline_ns']-writer[1],
        readback_start_at=rb[0],readback_end_at=rc[1],readback_ns=rc[1]-rb[0],readback_begin_ns=rb[1]-rb[0],
        readback_body_ns=rc[0]-rb[1],readback_commit_ns=rc[1]-rc[0],commit_to_readback_ns=rb[0]-tx[1],
        fixture_value=1,fixture_at=marker['at_ns'],fixture_sequence=marker['sequence'],fixture_ordinal=marker['ordinal'],
        fixture_to_deadline_ns=request['at_ns']-marker['at_ns'])


def followup_query(host,i,text):
    one,window=(V[k]for k in ('single','interval'))
    found=re.findall(r'cell_discovery phase=exchange ordinal=(\d+) kind=1 last_stage=(\w+) elapsed_ns=(\d+) received_bytes=(\d+) failure=(.+)$',text,re.M)
    exchanges=[dict(local=int(n),last_stage=stage,exchange_ns=int(ns),response_bytes=int(size),error=e)
               for n,stage,ns,size,e in found]
    need(len(exchanges)==1 and exchanges[0]['response_bytes']==0 and exchanges[0]['last_stage']=='reply_header'
         and exchanges[0]['error']=='Some(("io", Some(WouldBlock), Some(11)))','query failed')
    blocks=V['captures'](text,True)
    need(len(blocks)==1,'one active cycle')
    server=[x for x in blocks[0]['server'] if x['ordinal']==2]
    caller=[x for x in blocks[0]['caller'] if x['kind']==1]
    timer=one(server,'request_deadline','fixed')
    d=timer['deadline_ns']
    need(0<d-timer['at_ns']<=250000000,'query server window')
    op=window(server,'server_directory_records','absolute_deadline')
    clock=window(server,'directory_clock_cas')
    tx=window(server,'directory_write_commit')
    frame=one(server,'server_frame_ready','observed')
    write=one(server,'server_final_write','io')
    need(write['io_kind']=='Some(TimedOut)' and frame['value']==9 and frame['kind']==1 and
         op[0]<=clock[0]<=clock[1]<=tx[0]<d<tx[1]<=op[1] and not any('readback' in x['stage'] for x in server),'late query')
    need('phase=selection candidates=0' in text and 'record_validation_attempts: 0' in text,'empty selection')
    record=dict(host=host,mode='wal',index=i,kind=1,**exchanges[0],server_ordinal=2,
         caller_process='same' if i==10 else 'child',server_request_deadline_at=d,server_commit_begin_at=tx[0],
         server_commit_end_at=tx[1],server_commit_ns=tx[1]-tx[0],commit_minus_server_limit_ns=tx[1]-d,
         server_readback_ns=None,server_write='TimedOut',server_frame_bytes=frame['value'],
         clock_cas_ns=clock[1]-clock[0],caller_deadline_at=None,commit_minus_caller_limit_ns=None,
         caller_header_ns=None,header_commit_overlap_ns=None)
    if i==10:
        need('discovery/tests.rs:462:9:' in text and 'left: 0' in text and 'right: 1' in text,'retained assertion')
        need(one(blocks[0]['caller'],'budget_retained','observed')['value']==0,'local retained identities')
        hdr=window(caller,'client_reply_header','io')
        request=one(caller,'request_deadline','fixed')
        limit=request['deadline_ns']
        need(0<limit-request['at_ns']<=200000000 and tx[0]<limit<=hdr[1]<tx[1],'same-clock intersection')
        record.update(caller_deadline_at=limit,commit_minus_caller_limit_ns=tx[1]-limit,
                      caller_header_ns=hdr[1]-hdr[0],header_commit_overlap_ns=V['overlap'](hdr,tx),retained_identities=0)
    else:
        need(i==11 and not caller and 'discovery/tests.rs:1394:13:' in text and 'discovery/tests.rs:1490:9:' in text and
             'assertion failed: status.success()' in text and 'received_response_bytes: 345' in text,'separate child')
        record.update(expected_bytes=345,expected_validations=1,actual_validations=0)
    return record


def observed(host,info,rows,logs):
    cases=[]
    for k,((i,arm),r,meta) in enumerate(zip(ORDER,rows,info['calls'],strict=True)):
        label=f'{arm}-test-{i}'
        flags=['--exact','--nocapture','--test-threads=1']+(['--ignored']if i==11 else [])
        need(r['label']==meta['label']==label and r['file']==label+'.log' and r['argv']==[NAMES[i],*flags],'schedule')
        need(r['binary']==info['executable'] and r['sha256']==info['binary'],'executable')
        s=logs[r['file']]
        need(len(s.encode())==r['bytes'] and sha(s.encode())==r['output_sha256']==meta['sha256'],'log')
        need(info['codes'][k]==r['rc']==meta['rc'] and r['rc'] in [0,101],'outcome')
        need('test '+NAMES[i]+' ...' in s,'selector')
        h=re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; .*?finished in ([0-9.]+)s',s)
        need(h and h[-1][:4]==(('ok','1','0','0')if not r['rc']else ('FAILED','0','1','0')),'outer harness')
        need(i==11 or len(h)==1,'no unexpected children')
        if i==11 and not r['rc']:
            kids=re.findall(r'consumer pid=(\d+) sequence=(\d+) case=(\w+) retained=1',s)
            need(len(h)==3 and len({x[0]for x in kids})==2 and sorted((s,k)for _,s,k in kids)==
                 [(s,k)for s in ('1','2')for k in ('byte','connection')],'actual restart')
        failure=None
        if r['rc']:
            sites=re.findall(r'/discovery/([a-z_]+.rs:\d+:\d+):',s)
            failure=sites[-1] if sites else 'unlocated'
        row=dict(host=host,order=k,mode=arm,index=i,selector=NAMES[i],label=label,exit=r['rc'],
                 harness_seconds=h[-1][-1],invocation_ns=r['elapsed_ns'],child_runs=len(h)-1,failure_location=failure,
                 log_sha256=r['output_sha256'])
        if i in (2,5,9):
            budget=50000000 if i==9 else 100000000
            phrase='reader must still block COMMIT: Ok(' if i==9 else 'contended operation succeeded after its deadline: ()'
            row.update(reader_test_budget_ns=budget,invocation_shorter_than_budget=r['elapsed_ns']<budget,
                       returned_ok_under_reader_assertion=phrase in s)
            if 'left: [[Integer(1)' in s:
                need(i==2 and host=='desktop' and arm=='wal' and failure=='directory.rs:712:5','snapshot case')
                row.update(**snapshot_detail(s))
            if phrase in s:
                need(r['rc']==101 and failure==('directory.rs:801:22'if i==9 else 'directory.rs:712:5'),'actual reader failure')
        cases.append(row)
    return cases


def sizes(host,arm,output):
    snapshots=re.findall(r'JOURNAL_SAMPLE (\w+) (\w+) (\d+) (\[[0-9 ,]+\])',output)
    need([(phase,m,int(v))for phase,m,v,_ in snapshots]==[('new',arm,0),('written',arm,1),('written',arm,2),('reopened',arm,2)],'journal captures')
    results=[]
    for phase,m,n,s in snapshots:
        main,wal,shm,journal=json.loads(s)
        need(all(isinstance(x,int)and x>=0 for x in (main,wal,shm,journal)) and main>0,'sizes')
        need(wal==0 or (wal>=32 and (wal-32)%4120==0),'WAL size geometry')
        results.append(dict(host=host,mode=m,phase=phase,revision=int(n),db_bytes=main,wal_bytes=wal,
             shm_bytes=shm,journal_bytes=journal,sidecar_bytes=wal+shm+journal,total_bytes=main+wal+shm+journal,
             wal_frame_slots=(wal-32)//4120 if wal else None))
    return results


def network(host,entries,logs):
    observations=[]
    for row in entries:
        i=row['index']
        if i<10:
            continue
        path=i-10
        output=logs[row['label']+'.log']
        if row['exit']==0:
            values=V['success_path'](output,path,True)
        else:
            values=failed_network(output,path)
        for value in values:
            observations.append(dict(host=host,mode=row['mode'],index=i,label=row['label'],outer_exit=row['exit'],**value))
    return observations


def contrast(obs):
    left={(x['index'],x['announcement']):x for x in obs if x['mode']=='delete' and x['last_stage']=='complete'}
    right={(x['index'],x['announcement']):x for x in obs if x['mode']=='wal' and x['last_stage']=='complete'}
    pairs=[]
    metrics=('exchange_ns','header_ns','commit_ns','readback_ns')
    for k in sorted(left.keys()&right.keys()):
        a,b=left[k],right[k]
        need(a['source_phase']==b['source_phase'],'paired fixture')
        pairs.append(dict(host=a['host'],index=k[0],announcement=k[1],phase=a['source_phase'],
            **{key:b[key]-a[key]for key in metrics}))
    return pairs


def assess(src,recs,archives,seals):
    actual=source(src)
    need(set(recs)==set(archives)==set(seals)==set(RAW),'host set')
    tests=[]
    footprint=[]
    timings=[]
    results={}
    differences=[]
    queries=[]
    for host,r in sorted(recs.items()):
        control(src,r)
        rows,logs=unpack(host,archives[host],seals[host])
        group=observed(host,r,rows,logs)
        tests.extend(group)
        network_rows=network(host,group,logs)
        for item in group:
            if item['index']>=10 and item['exit'] and 'kind=1 last_stage=reply_header' in logs[item['label']+'.log']:
                need(item['mode']=='wal','follow-up mode')
                queries.append(followup_query(host,item['index'],logs[item['label']+'.log']))
        timings.extend(network_rows)
        paired=contrast(network_rows)
        differences.extend(paired)
        outcome=dict(total=len(group),passed=sum(not x['exit']for x in group),terminal=r['terminal'],modes={},
                     complete_pair_count=len(paired),physical_sha256=r['binary'])
        if paired:
            outcome['wal_minus_delete_shared_success']={f:dict(**stats([p[f]for p in paired]),negative=sum(p[f]<0 for p in paired))
                for f in ('exchange_ns','header_ns','commit_ns','readback_ns')}
        for arm in ARMS:
            calls=[x for x in group if x['mode']==arm]
            observed_sizes=sizes(host,arm,logs[arm+'-test-0.log'])
            footprint.extend(observed_sizes)
            complete=[x for x in network_rows if x['mode']==arm and x['last_stage']=='complete']
            failed=[x for x in network_rows if x['mode']==arm and x['last_stage']!='complete']
            categories={'isolated_files':[0,1],'deferred_reader':[2,5,9],'owner':[3,6],
                        'other_writer':[4,7],'confirmed_clock':[8],'network':[10,11,12]}
            subsets={label:dict(cases=ids,passed=sum(x['exit']==0 for x in calls if x['index']in ids))
                     for label,ids in categories.items()}
            outcome['modes'][arm]=dict(categories=subsets,calls=len(calls),passed=sum(not x['exit']for x in calls),
                 failures=[x['index']for x in calls if x['exit']],
                 reader_assertions=[dict(index=x['index'],invocation_ns=x['invocation_ns'],
                    budget_ns=x['reader_test_budget_ns'],outer_duration_below_budget=x['invocation_shorter_than_budget'])
                    for x in calls if x.get('returned_ok_under_reader_assertion')],peak_sample_bytes=max(s['total_bytes']for s in observed_sizes),
                 successful_announcements=len(complete),failed_announcements=len(failed),
                 completed_stats={k:stats([x[k]for x in complete])for k in ('exchange_ns','header_ns','commit_ns','readback_ns')} if complete else None)
        results[host]=outcome
    need(len(set(r['roster']for r in recs.values()))==1,'same test roster')
    report=dict(parent_tree=PARENT,scratch_tree=TARGET,production_activation=False,hosts=results,
          followup_failures=queries,
          snapshots=[x for x in tests if 'observed_revision' in x],
          comparable_units='same host, case and announcement, successful exchanges only',
          main_file_bound_bytes=4096*4096,main_file_limit_includes_sidecars=False,sidecar_peak_upper_bound=None)
    return {'results.json':json.dumps(report,indent=1,sort_keys=True)+'\n','tests.csv':table(tests),
            'queries.csv':table(queries),'sizes.csv':table(footprint),'announcements.csv':table(timings),'paired.csv':table(differences),
            'experiment.patch':actual}


def failed_network(output,path):
    values=V['exchanges'](output)
    parts=re.split(r'(?=^cell_rendezvous_timing schema=)',output,flags=re.M)[1:]
    groups=[]
    for part in parts:
        panicking=bool(re.search(r'^cell_rendezvous_timing_buffer role=caller .* panicking=true$',part,re.M))
        groups.extend(V['captures'](part,panicking))
    for i,x in enumerate(values):
        group=i if path==1 else 0
        ordinal=i if path==2 else 0
        marker=i+1 if path else None
        phase=[['before_budget'],['sequence_1','sequence_2'],['unavailable','provider']][path][i]
        x.update(path=path,announcement=i+1,source_phase=phase)
        need(group<len(groups),'observed group')
        block=groups[group]
        x['capture']=group
        if x['last_stage']=='complete':
            need(x['error']=='None' and x['response_bytes']==41,'completed exchange')
            x.update(V['trace_budgets'](block,ordinal,marker))
        else:
            need(x['last_stage']=='reply_header' and x['response_bytes']==0 and
                 x['error']=='Some(("io", Some(WouldBlock), Some(11)))','error evidence')
            if any(e['stage']=='server_final_write' and e['outcome']=='ok' for e in block['server']):
                need(path==2 and ordinal==0,'separate asymmetric case')
                x.update(asymmetric_timeout(block))
            else:
                x.update(V['trace_budgets'](block,ordinal,marker,failed=True))
    return values


def load():
    names={'collect.py','capture.py','probe.py','verify.py','tests.py','README.md','inputs.xz64','receipts.json',
           'results.json','queries.csv','tests.csv','sizes.csv','paired.csv','announcements.csv','experiment.patch'}
    names.update(host+'181.'+suffix for host in RAW for suffix in ('seal','zb64'))
    seen=set()
    for line in (D/'SHA256SUMS').read_text().splitlines():
        h,name=line.split('  ')
        need(valid(h) and name in names and name not in seen,'manifest')
        file=D/name
        need(not file.is_symlink() and sha(file.read_bytes())==h,name)
        seen.add(name)
    need(seen==names,'complete bundle')
    need(sha((D/'probe.py').read_bytes())=='11c35baea4d9c66fa4bef1039226058587159fe107539f7ed891f4383f2e201b','source extractor')
    src=json.loads(lzma.decompress(base64.b64decode((D/'inputs.xz64').read_bytes().strip(),validate=True)))
    recs=json.loads((D/'receipts.json').read_bytes())
    return src,recs,{k:(D/(k+'181.zb64')).read_bytes()for k in RAW},{k:(D/(k+'181.seal')).read_text()for k in RAW}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--stage',type=Path)
    args=p.parse_args()
    pack=load()
    out=assess(*pack)
    need(all((D/name).read_text()==value for name,value in out.items()),'computed records')
    if args.stage:
        need(runpy.run_path(str(D/'capture.py'))['capture'](args.stage.resolve(),RAW)==pack[:2],'local audit receipts')
    print('PASS records',TARGET)
    for k,data in json.loads(out['results.json'])['hosts'].items():
        print(k,'max exit',data['terminal'],[(arm,m['passed'],m['calls'])for arm,m in data['modes'].items()])


if __name__=='__main__':
    main()
