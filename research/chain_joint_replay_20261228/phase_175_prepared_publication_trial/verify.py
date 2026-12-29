"""Read-only functional checks. No build, host calls, inference, networking or timing workload."""
import argparse
import ast
import base64
from collections import Counter
import difflib
import hashlib
import json
from pathlib import Path
import re
import sys
import zlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from capture import decode, need, H

BASE='b701c4de3fa7dc8965cab0d75e7b7cb244954305'
PARENT='573c14646c086c0c1eae169bc01ffb5ffc0a5ff0'
CANDIDATE='a33c905179b7f69674c39ac8b190e3a8de8eb586'
DIR='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
PATH=DIR+'directory.rs'
PREFIX='cell::discovery::'
ARGV=['--exact','--nocapture','--test-threads=1']
CLI=200_000_000
BIN='61f90cdc84c973de0b3024af71d699d76f93f57abe00c20151a5acbbdc28c8c5'
BINARY_NAME='trnm_data_availability-977febcec44511c8'
REPORT='c8ec90fd9fb614ed5a2de38ea012f429b29864619759c7d473adb6fa8294f0c6'
read=lambda name:(HERE/name).read_bytes()
doc=lambda name:json.loads(read(name))
oid=lambda kind,b:hashlib.sha1(kind.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()


def tree(index):
    root={}
    for p,(mode,h,count) in index.items():
        *prefix,name=p.encode().split(b'/')
        d=root
        for part in prefix:
            d=d.setdefault(part,{})
        need(name not in d and mode in ('100644','100755','120000','40000') and count>0,'entry')
        d[name]=mode,h

    def walk(d):
        blocks=[]
        for key,item in d.items():
            mode,h=('40000',walk(item)) if isinstance(item,dict) else item
            blocks.append((key+(b'/'if mode=='40000'else b''),mode.encode()+b' '+key+b'\0'+bytes.fromhex(h)))
        return oid('tree',b''.join(data for _,data in sorted(blocks)))
    return walk(root)


def diff(old,new):
    return ''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                   fromfile='a/'+PATH,tofile='b/'+PATH))


def scope(arch):
    index=dict(arch['index'])
    need(arch['parent']==BASE and tree(index)==arch['root']==PARENT,'parent tree')
    need(sum(v[2]for v in index.values())==41916,'total tracked paths')
    old, new = [read(n).decode() for n in ('directory.rs','formatted.rs')]
    for name,text in dict(arch['code'],**{'directory.rs':old}).items():
        need(index[DIR+name]==['100644',oid('blob',text.encode()),1],name)
    need(index[PATH][1]=='f26775106504ce1eab9d8170e2d72f895eac3dd1','original directory')
    index[PATH]=['100644',oid('blob',new.encode()),1]
    need(tree(index)==CANDIDATE and index[PATH][1]=='6f43bee4e7fca0d4bcd10cb58001ff94f8341753','single change')
    need(diff(old,new).encode()==read('candidate.patch'),'formatted patch')
    launcher=read('launcher.txt').decode()
    need(H(launcher.encode())=='c87156c42d1d2c4b2c9c4cc799e7d1ac4a91c4bbbdd62a17e8e9629a128d44c5','launcher')
    packed, = re.findall(r'^patch=(.*)\.encode\(\)$',launcher,re.M)
    draft=arch['draft']
    need(ast.literal_eval(packed)==diff(old,draft) and oid('blob',draft.encode())==
         '440aa26c7411c4282e025db0085cbdaa57372432' and
         re.sub(r'\s+','',draft)==re.sub(r'\s+','',new),'submitted patch and formatting')
    statements=lambda text:Counter(re.findall(r'"((?:SELECT|INSERT INTO|UPDATE|CREATE TABLE) [^"]+)"',text))
    bindings=lambda text:[re.sub(r'\s+','',v) for v in re.findall(r'params!\[([^\]]+)\]',text)]
    need(statements(old)==statements(new) and bindings(old)==bindings(new),'SQL and data binding')
    a='#[cfg(all(test, unix))]\nmod deadline_fixture'
    need(new[new.index(a):].startswith(old[old.index(a):]), 'original tests')
    for start, end in [('pub(super) fn records(','// ' + 'Keep only compiled'),
                       ('let next = cell_discovery_timing!', 'pub(super) fn records(')]:
        for left,right in [(old,new)]:
            old_part=left[left.index(start):left.index(end,left.index(start))]
            right_start=right.index(start)
            need(right[right_start:].startswith(old_part),'unchanged lookup or durable readback')
    keys=['READ_PROVIDER','COUNT_PROVIDER_LIMITS','INSERT_PROVIDER','UPDATE_PROVIDER','UPDATE_CLOCK']
    helper=new[new.index('fn prepare_publication'):new.index('#[derive(Clone, Debug')]
    need(all(helper.count(k)==1 and new.count('prepare_cached('+k+')')==1 for k in keys),
         'five prepared plans')
    need('drop(db.prepare_cached(sql)?);' in helper and
         not any('.'+op+'(' in helper for op in ('execute','query_row','query','raw_bind_parameter')),
         'no early bind or evaluation')
    order=['tx.commit()?;', 'File::open(&parent)?.sync_all()?;', 'let readback = db.transaction()?;',
           'validate_schema(&readback)?;', 'let (_, revision) = metadata(&readback, context)?;',
           'prepare_publication(&readback)?;', 'readback.commit()?;', 'check_identity(&path, &identity)?;']
    pos=0
    for s in order:
        pos=new.index(s,pos)+len(s)
    for s in ['transaction_with_behavior(TransactionBehavior::Immediate)',
              'pragma_update(None, "journal_mode", "DELETE")','pragma_update(None, "synchronous", "FULL")',
              'check_deadline(deadline)', 'wait.before_sql(', 'self.identity()?', 'validate_schema(&',
              'clock CAS','sequence CAS','db.busy_timeout(Duration::from_millis(100))']:
        need(new.count(s)==old.count(s)>0,'retained '+s)
    code=arch['code']
    tp=code['transport.rs']
    tests=code['tests.rs']
    need('let deadline = transport.overall.min(Instant::now() + transport.timeout);' in tp
         and 'let deadline = overall.min(Instant::now() + limits.request_timeout);' in tp,
         'original transport deadlines')
    need(all(t in tests for t in ('request_timeout: Duration::from_millis(200)',
         'overall_timeout: Duration::from_secs(10)','request_timeout: Duration::from_millis(250)')),
         'fixture windows')
    marker=tp[tp.index('super::timing_probe::finish("client_exchange"'):tp.index('fn read_response(')]
    need('#[cfg(test)]\n    eprintln!(' in marker and 'phase=exchange ordinal=' in marker and
         'response.as_ref().err().map(diagnostic_failure)' in marker and marker.strip().endswith('response\n}'),
         'caller reports all completed exchanges')
    for line in (427,509,1445):
        need('announce_cell_provider(' in '\n'.join(tests.splitlines()[line-8:line]),'caller site')
    need('for sequence in 1..=2 {' in tests and
         'for (owner, endpoint) in owners.into_iter().zip([unavailable, provider.address]) {' in tests,
         'ordered loops')
    return dict(parent=BASE,parent_tree=PARENT,tested_tree=CANDIDATE,path=PATH,
        draft_patch=H(ast.literal_eval(packed).encode()),formatted_patch=H(read('candidate.patch')),
        formatted_sha256=H(new.encode()),typed_bindings=len(bindings(old)),queries=sum(statements(old).values()),
        original_blob=oid('blob',old.encode()),tested_blob=index[PATH][1],early_plans=keys,
        source_receipt_only=True,production=False)


def unpack(name, sha):
    packed=read(name)
    need(H(packed)==sha,name)
    raw=zlib.decompress(base64.b64decode(packed.strip(),validate=True))
    payload=json.loads(raw)
    need(H(payload['attempts'].encode())==payload['sha'],'attempts')
    rows=[json.loads(s) for s in payload['attempts'].splitlines()]
    logs=payload['logs']
    need(len(rows)==len(logs)==len(set(logs)) and set(logs)=={r['file'] for r in rows},'unique files')
    for i,r in enumerate(rows):
        message=logs[r['file']]
        label=('first' if name.startswith('first') else 'report')+f'-test-{i}'
        need(r['label']==label and r['file']==label+'.log' and
             len(message.encode())==r['bytes'] and H(message.encode())==r['output_sha256'],'log integrity')
        repeats=3 if name.startswith('first') and i==11 else 1
        status='ok. 1 passed; 0 failed;' if r['rc']==0 else 'FAILED. 0 passed; 1 failed;'
        need(r['rc'] in (0,101) and r['elapsed_ns']>0 and
             message.count('test result:')==message.count('test result: '+status+' 0 ignored;')==repeats
             and ('test '+r['argv'][0]+' ...') in message,'native status')
        need(r['argv'][1:]==ARGV+(['--ignored'] if r['argv'][0].endswith('consumer_process_restart') else []),
             'exact flags')
    return rows,logs,dict(archive_sha256=sha,bytes=len(packed),payload_bytes=len(raw),
                          payload_sha256=H(raw),journal_sha256=payload['sha'])


def announcements(log):
    phrase='cell_discovery phase=exchange ordinal=1 kind=2 '
    events=[]
    for data in (s.split(phrase,1)[1] for s in log.splitlines() if phrase in s):
        hit=re.fullmatch(r'last_stage=(\w+) elapsed_ns=(\d+) received_bytes=(\d+) failure=(.*)',data)
        need(hit, 'announcement data')
        stage, duration, size, status=hit.groups()
        success=status=='None'
        if success:
            need(stage=='complete' and int(size)==41,'full response')
        else:
            need(stage=='reply_header' and int(size)==0 and
                 status=='Some(("io", Some(WouldBlock), Some(11)))','header timeout')
        events.append(dict(local_ordinal=1,call_in_output=len(events)+1,stage=stage,elapsed_ns=int(duration),
                      bytes=int(size),failure=None if success else 'WouldBlock-11',
                      excess_over_200ms_ns=max(0,int(duration)-CLI)))
    need(len(events)==log.count('kind=2 last_stage='), 'all announcement markers')
    return events


def outer(arch,rows,logs):
    h=arch['observations']
    need(h['tag']=='s175plan' and h['state']=='succeeded' and h['exit']==0 and h['host']=='rog','outer')
    text=h['output']
    trees=re.findall(r'(?m)^tree (\w+) 5694 36222$',text)
    need(trees==[PARENT]+4*[CANDIDATE], 'start, candidate, build, executable, lint trees')
    need(('tree-candidate '+CANDIDATE+' '+oid('blob',read('formatted.rs'))+' '+H(read('formatted.rs'))) in text,
         'tested directory')
    expected=['first-dev','first-rustfmt','first-format','staged-first','build-first','first-lint']
    need(re.findall(r'(?m)^begin (\S+) ',text)==expected,'stage order')
    steps=[]
    for step in expected:
        line,=[l for l in text.splitlines() if l.startswith(step+' ')]
        _,rc,n,digest,rest=line.split(' ',4)
        need(rc=='0' and re.fullmatch('[0-9a-f]{64}',digest),'successful stage')
        if step in ('first-rustfmt','first-format'):
            need(n=='0' and digest==H(b''),'clean format')
        if step in ('first-dev','staged-first'):
            gate=json.loads(rest)
            need(gate['result']=='PASS' and gate['mode']==('--dev' if step=='first-dev' else '--staged')
                 and gate['remote_policy_mutated'] is False and H((rest+'\n').encode())==digest,'development gate')
        steps.append(dict(label=step,rc=int(rc),size=int(n),sha256=digest))
    (binary,sha,roster,count),=re.findall(r'(?m)^ready first (\S+) (\w+) (\w+) (\d+)$',text)
    need(sha==BIN and binary==BINARY_NAME and count=='1001' and
         all((r['binary'],r['sha256'])==(binary,sha) for r in rows),'executable identity')
    for row in rows:
        plain=logs[row['file']]
        marker=f"run {row['label']} {row['rc']} {row['output_sha256']} "+plain[-800:]
        need(marker in text,'actual run excerpts and status')
    codes=[r['rc']for r in rows]
    need('selected 13\n' in text and 'codes '+str(codes)+'\n' in text and
         text.strip().endswith('terminal 101 '+CANDIDATE) and max(codes)==101,'terminal mismatch')
    return dict(host='rog',exit=h['exit'],terminal=max(codes),binary_sha256=sha,roster_sha256=roster,
                roster_count=int(count),steps=steps,source_log_sha256=arch['outer_sha256'])


def native(arch):
    prior,history,old=unpack('report164.zb64','4ccd00aae2801f3f82415443f32f2a87c0b7011a117f05896a7f3c38f1483b35')
    rows,logs,now=unpack('first175.zb64',REPORT)
    need(len(prior)==17 and [i for i,r in enumerate(prior) if r['rc']] == [1,2,3,14,15,16],'164 all failures')
    need(len(rows)==13 and [r['rc']for r in rows]==[0]*12+[101], '175 all failures')
    need(len({r['argv'][0] for r in rows})==13 and rows[0]['argv'][0]==PREFIX+'directory::publication_plans_do_not_publish_or_skip_the_clock_on_replay'
         and [r['argv'] for r in rows[1:]]==[r['argv'] for r in prior[5:]],'same twelve tests')
    for r in prior:
        need(r['sha256']=='e00347b139a9189ffac723b76e90c7bc3d9efb953d5d6942115dc492cfcebb0c','164 binary')
    envelope=doc('collect.json')
    need(envelope['tag']=='s175rawfirst' and envelope['exit']==0 and envelope['state']=='succeeded'
         and envelope['output']==f"length 13\nsealed {now['bytes']} {REPORT} {now['payload_bytes']} {now['payload_sha256']}\n\n",
         'raw test collection')
    earlier=[announcements(history[r['file']])for r in prior[-3:]]
    new=[announcements(logs[r['file']])for r in rows[-3:]]
    need([len(r)for r in earlier]==[1,1,1] and all(v[0]['failure'] for v in earlier),'164 client failures')
    need([len(r)for r in new]==[1,2,1] and new[-1][0]['failure'] and
         all(x['failure'] is None for result in new[:2] for x in result),'175 observed exchanges')
    for l,site in zip([history[r['file']] for r in prior[-3:]]+[logs[rows[-1]['file']]],(427,1445,509,509),strict=True):
        need(f'discovery/tests.rs:{site}:' in l and 'kind: WouldBlock' in l and
             'cell_rendezvous_timing_event ' not in l,'unobserved server failure')
    children=re.findall(r'consumer pid=(\d+) sequence=(\d+) case=(\w+) retained=1',logs[rows[11]['file']])
    need([(a,b)for _,a,b in children]==[(n,c)for n in ('1','2')for c in ('connection','byte')]
         and children[0][0]==children[1][0]!=children[2][0]==children[3][0],'two retained consumer invocations')
    notes=[dict(selector=x['argv'][0],rc=x['rc'],sha256=x['output_sha256'],elapsed_ns=x['elapsed_ns'])
           for x in rows]
    return dict(archive_164=old,archive_175=now,outer=outer(arch,rows,logs),calls=notes,
                discovery_164_passed=9,discovery_164_total=12,all_164_failed=[1,2,3,14,15,16],
                reference_exchange_164=earlier,client_exchange_175=new,failed_index=12,passed=12,
                total=13,same_selectors=12,retained_consumer_children=2,server_175_commit=None,
                header_failure_175='first observed announcement, no bytes, no known server phase')


def historical(arch):
    need(H(read('historical.json'))=='52eff87ef6221edc3f4b64ee3da745c7c8c30c5d924305ccdbd1fb31942b78c1',
         'earlier summary')
    previous=doc('historical.json')['rows']
    traces=arch['older_events']
    need(len(previous)==len(traces)==12 and set(traces)=={p['output_sha256']for p in previous},
         'prior case selection')
    results=[]
    for case in previous:
        events=[dict(pair.split('=',1)for pair in line.split()[1:])for line in traces[case['output_sha256']]]
        def stage(tag):
            return [e for e in events if e['stage']==tag]
        def edges(tag):
            left,right=stage(tag)
            need(left['outcome']=='begin' and right['outcome']!='begin' and
                 left['deadline_ns']==right['deadline_ns'] and
                 int(left['at_ns'])<=int(right['at_ns']),'paired '+tag)
            return int(left['at_ns']),int(right['at_ns']),right['outcome']
        origin,=stage('request_deadline')
        deadline=int(re.fullmatch(r'Some\((\d+)\)',origin['deadline_ns'])[1])
        client,=stage('client_exchange')
        need(client['outcome']==case['caller'] and origin['role']==client['role']=='caller','client')
        _,_,header=edges('client_reply_header')
        start,end,result=edges('server_directory_accept')
        before,after,commit=edges('directory_write_commit')
        write,_,wr=edges('server_final_write')
        frame,=stage('server_frame_ready')
        need(start<=before<=after<=end<=write and commit=='ok' and
             after-before==case['commit_ns'] and end-start==case['directory_ns']
             and before-start+end-after==case['other_directory_ns'] and
             deadline-end==case['client_slack_at_directory_exit_ns'],'trace arithmetic')
        late=case['caller']!='ok'
        entered=bool(stage('directory_readback_begin'))
        if late:
            need(header=='io' and result=='absolute_deadline' and not entered and
                 frame['value']=='9' and wr=='io' and after>int(client['at_ns']) and
                 case['commit_ns']>CLI,'older late path')
        else:
            need(result=='ok' and entered and frame['value']=='41' and
                 edges('directory_readback_commit')[2]=='ok','earlier successful path')
        if 'sync_calls_ns' in case:
            calls=case['sync_calls_ns']
            need(len(calls)==4 and sum(calls)==case['sync_total_ns']<=case['commit_ns'],'sync interval')
        results.append(dict(group=case['group'],outer_test_exit=case['result'],announcement=case['caller'],
                            commit_result=commit,commit_ns=after-before,prior_to_commit_ns=before-start,
                            after_commit_ns=end-after,readback_entered=entered,server_result=result,
                            server_write=wr,observed_frame_bytes=int(frame['value']),
                            commit_end_minus_client_return_ns=after-int(client['at_ns']),
                            sync_total_ns=case.get('sync_total_ns')))
    late=[r for r in results if r['announcement']!='ok']
    need(len(late)==3 and max(r['sync_total_ns'] or 0 for r in late)==995336000,'historical limit')
    return dict(archived_announcements=results,commit_exceeds_200ms=len(late),
                observed_publications=12,commit_succeeded_without_readback=len(late),
                longest_measured_sync_excess_ns=995336000-CLI,attribution_to_175=False)


def sqlite(data):
    plans=['row','counts','insert','update','clock']
    need(data['tracked']==plans and data['unchanged_publication_sql_calls']==101, 'probe scope')
    digests=set()
    output={}
    for arm, misses, warm in [('prior',[4,3,3],0),('cache_only',[4,0,3],0),('early_prepare',[0,0,0],3)]:
        s=data[arm]
        phases=s['publication_notes']
        need(s['prepares_at_open']==[dict(prepared=5,read_snapshot=True,changes=0,steps=0)]*warm,
             'no premature steps')
        need([r['cold_plan_misses']for r in phases]==misses and
             [row['phase']for row in phases]==[f'publication_{i}'for i in (1,2,3)],'warm-up misses')
        groups=[['row','counts','insert','clock','row','row']]*2+[['row','update','clock','row','row']]
        for row, sequence in zip(phases,groups,strict=True):
            need(row['programs']==sequence and row['executions']==len(sequence)==row['reuses']+row['cold_plan_misses'],
                 'harness scope')
        need(s['tracked_plan_compiles']==sum(misses)+5*warm and s['open_calls']==3 and
             s['total_steps_in_tracked_set']==17 and s['auto_reprepare']==0 and s['final_bytes']==16384,
             'full lifecycle')
        digests.add(s['final_sha256'])
        output[arm]=dict(compilations_at_open=5*warm,compilations_in_publication=misses,
                         tracked_compilations=s['tracked_plan_compiles'])
    need(len(digests)==1,'same final sqlite bytes')
    return dict(details=output,final_bytes=16384,final_sha256=digests.pop(),tracked_executions=17,
                statement_calls_checked=101,latency_claim=False)


def verify():
    need(H(read('source.xz64'))=='68e4645b9b0c3eb00fbd6f7b52dd121bf244e701d23a96d71b63474d46ac97a5','projection')
    arch=decode()
    return dict(scope=scope(arch),native=native(arch),sqlite=sqlite(doc('sqlite.json')),
                prior=historical(arch),published=False,release_ready=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--sqlite',action='store_true')
    args=parser.parse_args()
    result=verify()
    if args.sqlite:
        from prepare_probe import compare
        need(compare()==doc('sqlite.json'),'SQLite count replay differs from recorded 3.46.1')
    b=json.dumps(result,sort_keys=True,indent=2).encode()+b'\n'
    if args.check:
        need(b==read('verified.json'),'summary')
        print('PASS evidence integrity | native 12/13, terminal 101 | confirmed release false |',H(b))
    else:
        sys.stdout.buffer.write(b)
