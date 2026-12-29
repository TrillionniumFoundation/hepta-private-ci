"""Review a bounded diagnostic run. Never execute the instrumented binary."""
from pathlib import Path
from collections import Counter
import base64,csv,hashlib,io,itertools,json,lzma,re,struct

ROOT=Path(__file__).resolve().parent
HEAD='b5e33203c90f14a7af3d73fd6325162eb82d607d'
PARENT='e72ef809bce72ef4d52233447f89414a33c11798'
TREE='cd17cd8b5d5ca2d001395ed334f8866e04ed86be'
NEW_TREE='3d4abf666fc254ab460fc1b17f07959f4eb69601'
NEW_IMAGE='b2ef798a76ae7c5ac57fabf6053eb6d202db8e8405c043cfc66d4fbc62b1c0f6'
CANDIDATE='bd75dbb59de1db8f7de3dbb1d41166aff29365fb'
IMAGE='19f9f57adac3482f5aeab4a6f2c4d363b6e45f42663d54b109ec99fe7d144069'
DA='trillionnium/crates/trnm-data-availability'
TEST=DA+'/tests/rs46_loopback_matrix.rs'
D=DA+'/src/cell/discovery'
CASE='discovered_rs46_all_two_erasures'
ORDER=[(1,3),(0,3)]
ORDER += [p for p in itertools.combinations(range(6),2) if p not in ORDER]

def check(ok,k):
    if not ok:raise ValueError(k)

def sha(b):
    return hashlib.sha256(b.encode()if isinstance(b,str)else b).hexdigest()

def oid(kind,b):
    return hashlib.sha1(kind+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()

def load():
    b=lzma.decompress(base64.b64decode(b''.join((ROOT/f'inputs.{i}.xz64').read_bytes().strip()for i in [1,2]),validate=True))
    check(sha(b)=='eec80baadbecfe62284067545b692fd21fdd95299f9d41f6aaee77419f2951a7','inputs')
    d=json.loads(b)
    check(sha((ROOT/'review.patch').read_bytes())==d['patch'],'patch')
    check(sha((ROOT/'candidate.patch').read_bytes())==d['standalone_diff'],'candidate patch')
    check(sha(json.dumps(d['reference'],sort_keys=True,ensure_ascii=False))==
          '79235499fecbb05bdcbe7d6e17fe24dc836f0c9393b59c43453129e445c66d87','reference')
    return d

def sources(d,tree=TREE,image=IMAGE):
    obj={}
    for h,data in d['trees'].items():
        b=base64.b64decode(data,validate=True)
        check(oid(b'tree',b)==h,'tree')
        ent={}
        while b:
            mode,b=b.split(b' ',1)
            k,b=b.split(b'\0',1)
            k=k.decode()
            check(len(b)>=20 and k not in ent and '/'not in k,'tree entry')
            ent[k]=(mode,b[:20].hex())
            b=b[20:]
        obj[h]=ent
    def changes(x,y,p=''):
        diff={}
        for k in obj[x].keys()|obj[y].keys():
            a=obj[x].get(k)
            b=obj[y].get(k)
            if a==b:continue
            if a and b and a[0]==b[0]==b'40000':diff.update(changes(a[1],b[1],p+k+'/'))
            else:diff[p+k]=(a,b)
        return diff
    diff=changes(PARENT,tree)
    if tree==NEW_TREE:
        p=D+'/directory.rs'
        check(d['control_tree']==d['parent'] and d['control_after']=={
            'index':d['parent']['index'],'directory':sha(d['originals'][p])},'baseline after')
        h=PARENT
        components=d['client_path'].split('/')
        check(d['client_path']==D+'/directory/client_read_tests.rs','client test path')
        for k in components[:-1]:
            mode,h=obj[h][k]
            check(mode==b'40000','client source tree')
        check(obj[h][components[-1]]==(b'100644',oid(b'blob',d['client_test'].encode())),'client test file')
        opt=changes(PARENT,CANDIDATE)
        check(set(opt)=={p} and opt[p][0]==diff[p][0] and
              opt[p][1]==(b'100644',oid(b'blob',d['standalone_dir'].encode())),'unobserved diff')
        check(d['standalone']['tree']==CANDIDATE and d['standalone']['files']==5698 and
              not d['standalone']['missing'] and d['standalone']['lock']==d['parent']['lock'],'standalone')
        check(sha(d['standalone_dir'])==sha((ROOT/'directory.rs').read_bytes()),'candidate source')
        for k in diff.keys()-{p}:check(d['modified'][k]==d['reference']['modified'][k],'matched observers')
    old,new=d['originals'],d['modified']
    check(set(old)==set(new)==set(diff)=={TEST,D+'.rs',D+'/transport.rs',D+'/timing_probe.rs',D+'/directory.rs'},'diff')
    for k,(a,b)in diff.items():
        check(a==(b'100644',oid(b'blob',old[k].encode()))and b==(b'100644',oid(b'blob',new[k].encode())),'object '+k)
    check(sha(old[TEST])=='c597f18640924c582d133e52bd13b42827ccf11aa42f22230bb4bfd3bfc3ca6d','unmodified fixture')
    for path in (D+'/transport.rs',D+'/directory.rs'):
        check(new[path].replace('all(any(test, trnm_review_clock), unix)','all(test, unix)')==(d['standalone_dir']if tree==NEW_TREE and path.endswith('/directory.rs')else old[path]),'only guards')
    # Added observer code must leave every original integration-test line in order.
    lines=iter(new[TEST].splitlines())
    check(all(any(line==z for z in lines)for line in old[TEST].splitlines()),'existing test')
    for token in ['std::env::var_os("TRNM_TRACE_RS46")','Some(std::ffi::OsStr::new("1"))',
                  't.install("server", None)','t.install("client", None)','TcpListener::bind((Ipv4Addr::LOCALHOST, 0))',
                  'CellDiscoveryAddressPolicyV1::LoopbackDevOnly','exercise(true, false);']:
        check(token in new[TEST],token)
    check('if stage.contains("signature")'in new[D+'/timing_probe.rs'],'scope')
    for path,tokens in {
        TEST:['const FIRST: [u8; 4] = [0, 2, 4, 5];','const NEXT: [u8; 4] = [1, 2, 4, 5];',
              'assert_eq!(complete.len(), 15);','assert_eq!(report.connections, 2 * missing);',
              'assert_eq!(ack.received_response_bytes, 41);',
              'request_timeout: Duration::from_millis(200),','request_timeout: Duration::from_millis(250),',
              'lifetime: Duration::from_secs(30),'],
        D+'/directory.rs':['"journal_mode", "DELETE"','"synchronous", "FULL"',
                           '"directory_write_commit", deadline, tx.commit()',
                           '"directory_readback_begin", deadline, db.transaction()',
                           '"directory_readback_commit", deadline, readback.commit()'],
        D+'/transport.rs':['let ack = exchange( bootstrap, 2, &record.encode(),',
                           'let mut header = [0; 9];','"client_reply_header",']}.items():
        compact=' '.join(old[path].split())
        for token in tokens:check(token in compact,'contract '+token)
    f=d['freeze']
    check(f['commit']==HEAD==d['base_commit'] and f['tree']==PARENT and f['candidate']==tree,'selection')
    check(f['image']==d['build']['sha256']==d['after']['image']==image,'program')
    check(d['after']['index']==d['candidate']['index']and d['after']['baseline']==d['parent']['index'],'post-run')
    check(f['device']=='ext4 8:2' and f['timeout']==790 and f['argv']==['--exact',CASE,'--test-threads=1','--nocapture'],'invocation')
    check(f['environment']==dict(TRNM_TRACE_RS46='1'),'observer enabled')
    for name,expected in [('parent',PARENT),('candidate',tree)]:
        m=d[name]
        check(m['tree']==expected and m['files']==5698 and not m['missing'] and m['index_only']==36222 and
              m['lock']=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e','snapshot')
    log={k['log']:k for k in d['logs']}
    check(len(log)==len(d['logs']) and all(z['rc']in (0,101) if z['log'] in ('candidate-test.log','control-test.log') else z['rc']==0 for z in d['logs']),'all build steps')
    check(log['linked-lint.log']['cmd'][-3:]==['--','-D','warnings'],'lint')
    check(log['linked-compile.log']['rc']==0 and log['patch-check.log']['rc']==0,'build')
    check({'--offline','--locked','--workspace','--all-features','--test','rs46_loopback_matrix','--no-run'}<=set(log['linked-compile.log']['cmd']),'cargo')
    check(d['build']['profile_match'] and d['build']['libs']==['static=ssl','static=crypto'] and
          d['build']['message']==dict(reason='build-finished',success=True),'build profile')

def kv(raw):
    return dict(word.split('=',1) for word in raw.split())

def optional(v):
    if v=='None':return None
    m=re.fullmatch(r'Some\((.+)\)',v)
    check(m,'option')
    s=m[1]
    return int(s)if re.fullmatch(r'-?\d+',s)else s

def events(text):
    parts=text.split('cell_rendezvous_timing schema=2 ')
    check(len(parts)>=2,'probe')
    result=[]
    for n,section in enumerate(parts[1:],1):
        check(section.splitlines()[0]=='threads=2 excess_threads=0','thread count')
        buf=[kv(x) for x in re.findall(r'cell_rendezvous_timing_buffer (.+)',section)]
        check(len(buf)==2 and {x['role']for x in buf}=={'server','client'},'buffers')
        buckets={k:[]for k in ['server','client']}
        for t in re.findall(r'cell_rendezvous_timing_event (.+)',section):
            e=kv(t)
            for label in ('at_ns','ordinal','sequence','value'):e[label]=int(e[label])
            for label in ('deadline_ns','remaining_ns','kind','service','io_kind','os_error'):e[label]=optional(e[label])
            at=e['at_ns']
            due=e['deadline_ns']
            check(e['remaining_ns']==(None if due is None else max(0,due-at)) and
                  e['expired']==str(due is not None and at>=due).lower(),'deadline arithmetic')
            check('signature'not in e['stage'],'requested scope')
            rows=buckets[e['role']]
            check(e['sequence']==len(rows)and (not rows or rows[-1]['at_ns']<=at),'sequence')
            rows.append(e)
        for header in buf:
            check(header['capacity']=='512'and header['overflow']=='0' and
                  len(buckets[header['role']])==int(header['used']),'no event loss')
        result.append(buckets)
    return result

def one(rows,key,outcome=None):
    choices=[e for e in rows if e['stage']==key and (outcome is None or e['outcome']==outcome)]
    check(len(choices)<=1,'unique '+key)
    return choices[0]if choices else None

def time_at(row):
    return row['at_ns'] if row else None

def duration(b,a):
    return None if a is None or b is None else b-a

def span(rows,key):
    series=[e for e in rows if e['stage']==key]
    if not series:return None,None,None
    check(len(series)==2 and series[0]['outcome']=='begin' and series[1]['outcome']!='begin' and
          series[0]['at_ns']<=series[1]['at_ns'],'paired '+key)
    return series[0]['at_ns'],series[1]['at_ns'],series[1]['outcome']

def exchanges(round_number,buckets):
    client,server=buckets['client'],buckets['server']
    pending=None
    calls=[]
    for ev in client:
        if ev['stage']=='request_deadline':
            check(pending is None,'sequential client')
            pending=[ev]
        elif pending is not None:
            pending.append(ev)
            if ev['stage']=='client_exchange':
                calls.append(pending)
                pending=None
    check(pending is None,'complete client trace')
    ids=sorted({e['ordinal']for e in server if e['ordinal']})
    check(ids==list(range(1,len(ids)+1)) and len(ids)<=len(calls),'server order')
    for idx,c in enumerate(calls,1):
        s=[e for e in server if e['ordinal']==idx]
        start=c[0]['at_ns']
        end=c[-1]['at_ns']
        cd=c[0]['deadline_ns']
        kind=c[0]['kind']
        check(kind in [1,2] and end>=start and cd-start<=200_000_000,'client window')
        check(all(e['kind']in [None,kind]for e in s),'request kind')
        req=one(s,'request_deadline')
        sd=req['deadline_ns']if req else None
        check(not s or (sd and sd-req['at_ns']<=250_000_000),'server window')
        accept=time_at(one(s,'accept_after_deadline'))
        poll=time_at(one(s,'accept'))
        last_idle_begin=time_at(one(s,'last_idle_start'))
        last_idle_end=time_at(one(s,'last_idle_end'))
        row=dict(round=round_number,request=idx,kind=kind,client_start_ns=start,client_end_ns=end,
                 client_elapsed_ns=end-start,client_outcome=c[-1]['outcome'],client_io=c[-1]['io_kind'],
                 client_errno=c[-1]['os_error'],client_deadline_ns=cd,client_lateness_ns=end-cd,
                 client_start_to_accept_marker_ns=duration(accept,start),accept_marker_ns=accept,
                 observed_poll_ns=duration(accept,poll),last_idle_ns=duration(last_idle_end,last_idle_begin),
                 server_deadline_ns=sd)
        for bucket,labels in [(c,['client_connect','client_query_write','client_reply_header','client_reply_body']),
           (s,['server_header_read','server_body_read','directory_owner_lock','directory_begin_immediate',
               'directory_clock_cas','directory_rows','directory_write_commit','directory_readback_begin',
               'directory_readback_rows','directory_readback_commit','server_directory_accept','server_directory_records',
               'server_serve_one','server_final_write'])]:
            for label in labels:
                begin,finish,outcome=span(bucket,label)
                row[label+'_ns']=duration(finish,begin)
                row[label+'_outcome']=outcome
        cb,ce,co=span(s,'directory_write_commit')
        rb,_,_=span(s,'directory_readback_begin')
        _,re,ro=span(s,'directory_readback_commit')
        wb,we,wo=span(s,'server_final_write')
        _,body,_=span(s,'server_body_read')
        _,written,_=span(c,'client_query_write')
        row.update(request_write_end_to_accept_marker_ns=duration(accept,written),
            accept_to_body_end_ns=duration(body,accept),body_end_to_commit_start_ns=duration(cb,body),
            commit_start_ns=cb,commit_end_ns=ce,accept_to_commit_start_ns=duration(cb,accept),
            client_left_at_commit_start_ns=duration(cd,cb),server_left_at_commit_start_ns=duration(sd,cb),
            client_left_at_commit_end_ns=duration(cd,ce),server_left_at_commit_end_ns=duration(sd,ce),
            independent_readback_start_ns=rb,independent_readback_end_ns=re,
            independent_readback_span_ns=duration(re,rb),readback_commit_ok=ro=='ok',
            clock_reused=one(s,'directory_reuse_floor')is not None,
            reply_start_ns=wb,reply_end_ns=we,client_left_at_write_start_ns=duration(cd,wb),
            accept_to_write_end_ns=duration(we,accept))
        yield row

def table(rows):
    buf=io.StringIO()
    out=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    out.writeheader()
    out.writerows(rows)
    return buf.getvalue()


def unit(d):
    path=D+'/directory.rs'
    original=d['originals'][path]
    current=d['standalone_dir']
    old=original[:original.index('#[cfg(all(test, unix))]\nmod deadline_fixture')]
    new=current[:current.index('#[cfg(all(test, unix))]\nmod deadline_fixture')]
    # Match all production SQL after lifting two SELECT literals into constants.
    lit=r'"(SELECT [^"\n]+|INSERT [^"\n]+|UPDATE [^"\n]+|CREATE [^"\n]+)"'
    check(Counter(re.findall(lit,old))==Counter(re.findall(lit,new)),'same SQL')
    for token in ('validate_schema(', 'check_deadline(', '.identity()?', '.transaction()',
                  'db.transaction_with_behavior(', '.commit()', 'wait.before_sql(', '.pragma_update(',
                  '.pragma_query_value(', 'metadata(', 'advance_clock(', 'check_identity('):
        check(old.count(token)==new.count(token),'same checks '+token)
    def stages(text):
        return re.findall(r'\b(?:check_deadline|with_sqlite_deadline|before_sql|stored|stored_with_record|advance_clock|metadata|check_identity|identity|validate_schema|pragma_update|pragma_query_value|transaction_with_behavior|transaction|commit|require|live_at|shape|lock_before)\s*\(',text)
    check(stages(old)==stages(new),'relative order of checks and SQL transaction boundaries')
    orig_tests=iter(current.splitlines()[current.splitlines().index('mod deadline_fixture {'):])
    check(all(any(x==line for x in orig_tests)for line in original.splitlines()[original.splitlines().index('mod deadline_fixture {'):]),'all pre-existing tests')
    warm='for sql in [RECORD_BY_KEY, IDENTITY_COUNTS] { drop(readback.prepare_cached(sql)?); }'
    compact=re.sub(r'\s+\.', '.', ' '.join(new.split()))
    check('let (_, revision) = metadata(&readback, context)?;'in compact and
          compact.index('let (_, revision) = metadata(&readback, context)?;')<compact.index(warm)<
          compact.index('readback.commit()?;'),'compile location')
    check('db.prepare_cached(RECORD_BY_KEY)?.query_row(' in compact and
          'tx.prepare_cached(IDENTITY_COUNTS)?.query_row(' in compact,'bind location')
    logs={o['log']:o for o in d['logs']}
    case=logs['candidate-test.log']
    control=logs['control-test.log']
    extra='cell::discovery::directory::statement_reuse_preserves_each_admission_snapshot'
    common=[arg for arg in case['cmd']if arg!=extra]
    check(control['cmd']==common and len(case['cmd'])==len(common)+1 and '--exact'in common,'matched controls')
    check(case['rc']==101 and 'test result: FAILED. 4 passed; 1 failed;' in case['text'],'candidate outcome')
    check('client_read_tests.rs:47:35:'in case['text']and 'Invalid("discovery absolute deadline")'in case['text'],'original failure')
    t=d['client_test'].splitlines()
    check('Duration::from_secs(10)'in t[10] and '.begin_client_reads(request, now, deadline())'in t[24]and
          'reads.records(now).unwrap()'in t[46],'cumulative deadline')
    check('self.deadline.min(expiry)' in old and 'LookupClock::ClientFollowUp(confirmed) => confirmed == revision' in old,'revision')
    for log in [control,case]:
        text=log['text']
        selectors=[k for k in log['cmd']if k.startswith('cell::discovery::')]
        check(len(selectors)==(5 if log is case else 4),'selector count')
        parts=re.split(r'(?m)^test ([a-z_0-9:]+) \.\.\. ',text)
        check(set(parts[1::2])==set(selectors) and len(parts[1::2])==len(selectors),'selected tests ran')
        entries=[(key,re.findall(r'(?m)^(ok|FAILED)$',body))for key,body in zip(parts[1::2],parts[2::2])]
        check(all(len(outcomes)==1 for key,outcomes in entries),'test outcomes')
        failed=sum(t==['FAILED']for name,t in entries)
        check((log['rc']==101)==bool(failed)and f'{len(entries)-failed} passed; {failed} failed;'in text,'unit totals')
    check(logs['candidate-clippy.log']['cmd'][-3:]==['--','-D','warnings'],'candidate lint')
    pattern=r'discovery_sql revision=(\d+) changes=(\d+) points=(\d+) counts=(\d+)'
    observed=[tuple(map(int,q))for q in re.findall(pattern,case['text'])]
    check(observed==[(1,3,3,1),(2,5,6,2),(3,6,9,2),(3,0,0,0),(4,2,3,0)],'observed per-connection SQL status')
    return [dict(connection=n,operation=label,revision=t[0],total_changes=t[1],
                 point_runs=t[2],capacity_runs=t[3])for (n,label),t in zip(
                     [(1,'insert'),(1,'second insert'),(1,'same record'),(2,'reopened'),(2,'update after cache eviction')],
                     observed)]

def direct(d):
    control=d['unit_plan']
    check(control['order']==['control','candidate','candidate','control'],'fixed isolated order')
    check(control['source']==sha(d['client_test']) and control['timeout']==150,'test source')
    check(sha(json.dumps(control,sort_keys=True))==d['unit_start']['plan'],'order fixed before run')
    pick=control['selected']
    check(pick=='cell::discovery::directory::client_read_tests::same_request_reads_reuse_only_the_confirmed_second_and_revision'
          and control['argv']==['--exact',pick,'--nocapture','--test-threads=1'],'selected client')
    actual=d['units']
    check(actual['device']==d['freeze']['device'] and len(actual['results'])==4,'four isolated runs')
    check(actual['post']=={'candidate':'92144299f768244d9106fa90cbe60c10712bf4b32197cf73eb75f80f617ce8a3',
                           'control':'aecef8c5d1c7836d26fe078c3e4218d75ebe89b6fbf912e8ffdf93329ad56675'},'images')
    runs=[]
    for i,(name,rec) in enumerate(zip(control['order'],actual['results']),1):
        item=control['images'][name]
        record=next(k for k in d['logs']if k['log']==name+'-test.log')
        check(item['log']==record['sha256']and item['binary']in record['text'] and item['image']==actual['post'][name],'image lineage')
        check(i==rec['position'] and name==rec['label'] and rec['elapsed_ns']>0,'paired order')
        out=rec['text']
        check('running 1 test\n' in out and 'test '+pick+' ...'in out,'one isolated selector')
        check((rec['code']==0)==rec['success']==('test result: ok. 1 passed; 0 failed;'in out)
              and (rec['code']==101)==('test result: FAILED. 0 passed; 1 failed;'in out),'terminal match')
        runs.append({k:v for k,v in rec.items() if k!='text'})
    return runs

def aggregate(d,rows):
    terminal=rows[-1]
    check(len(rows)==61 and [r['client_outcome']for r in rows]==['ok']*60+['io'],'exchange prefix')
    check(all(r['readback_commit_ok'] and r['server_final_write_outcome']=='ok' and
              r['client_reply_body_outcome']=='ok'for r in rows[:-1]),'success contract')
    line=d['trace']
    check('matrix.rs:377:10:'in line and 'kind: WouldBlock' in line and 'left: 5\n right: 8'in line,'failure markers')
    marks=[json.loads(k)for k in re.findall(r'RS46_LOOPBACK (\{[^\n]+\})',line)]
    check(len(marks)==7 and len({m['source_sha256']for m in marks})==1,'seven completions')
    for n,m in enumerate(marks):
        check(m['missing']==list(ORDER[n]) and m['slots']==[x for x in range(6) if x not in ORDER[n]],'recovery order')
        check(m['profile']=='signed-rendezvous' and m['values_read']==257 and m['source_bytes']==1101
              and m['tcv2_reopened'] and m['application_bytes_calculated']==6564 and m['connections']==16
              and m['data_response_bytes']==2560 and m['announce_response_bytes']==164
              and m['lookup_response_bytes']==1380,'round contract')
    seq=events(line)
    check(len(seq)==8 and len([e for b in seq for s in b.values() for e in s])==4306,'event count')
    local=[]
    for rnd,b in enumerate(seq,1):
        started=None
        ops=[]
        for e in b['client']:
            if e['ordinal']!=0:
                check(started is None,'unclosed operation')
                continue
            if (e['stage'],e['outcome'])==('directory_owner_lock','begin'):
                check(started is None,'local order')
                started=[]
            check(started is not None and e['kind']is None,'local operation')
            started.append(e)
            if (e['stage'],e['outcome'])==('directory_readback_commit','ok'):
                ops.append(started)
                started=None
        check(started is None and len(ops)==(16 if rnd<=7 else 8),'local operation count')
        for number,sel in enumerate(ops):
            tag=['initial','follow','admit','final'][number%4]
            cb,ce,result=span(sel,'directory_write_commit')
            rb,_,_=span(sel,'directory_readback_begin')
            _,readback_end,rc=span(sel,'directory_readback_commit')
            cas=span(sel,'directory_clock_cas')[2]=='ok'
            reuse=one(sel,'directory_reuse_floor')is not None
            check(cas!=reuse and result==rc=='ok'and cb<ce<rb<readback_end,'local commit observations')
            has_rows=span(sel,'directory_rows')[2]=='ok'
            check(has_rows==(tag!='admit') and has_rows==(span(sel,'directory_readback_rows')[2]=='ok'),'local row stages')
            check((tag not in ('admit','initial') or cas) and len({e['deadline_ns']for e in sel})==1,'local clock')
            local.append(dict(round=rnd,operation=number+1,provider=1+number//4,role=tag,clock_cas=cas,
                  clock_reused=reuse,start_ns=sel[0]['at_ns'],deadline_ns=sel[0]['deadline_ns'],
                  commit_ns=ce-cb,readback_ns=readback_end-rb,left_after_readback_ns=sel[0]['deadline_ns']-readback_end))
    check(len(local)==120 and sum(r['clock_cas']for r in local)==61,'local operations')
    s=[e for e in seq[-1]['server']if e['ordinal']==terminal['request']]
    frame=one(s,'server_frame_ready')
    write=one(s,'server_final_write','io')
    check(terminal['request']==5 and terminal['round']==8 and terminal['kind']==2,'last position')
    check(terminal['client_reply_header_outcome']=='io'and terminal['client_io']=='WouldBlock'
          and terminal['client_errno']==11 and terminal['server_directory_accept_outcome']=='absolute_deadline'
          and terminal['directory_write_commit_outcome']=='ok'and terminal['independent_readback_start_ns']is None
          and terminal['server_final_write_outcome']=='io'and write['io_kind']=='TimedOut'and frame['value']==9,
          'late terminal commit')
    check(terminal['commit_start_ns']<terminal['client_deadline_ns']<terminal['client_end_ns']
          <terminal['server_deadline_ns']<terminal['commit_end_ns']<frame['at_ns']<write['at_ns'],'terminal deadlines')
    before_cas=one(s,'directory_clock_cas','begin')['at_ns']-one(s,'directory_begin_immediate','ok')['at_ns']
    final=dict(terminal,frame_bytes=frame['value'],write_io=write['io_kind'],inferred_missing=ORDER[7],before_cas_window_ns=before_cas)
    def describe(values):
        return dict(n=len(values),min_ns=min(values),max_ns=max(values),sum_ns=sum(values))
    result={}
    for k,records in [
            ('server_announce_success',[r for r in rows[:-1]if r['kind']==2]),
            ('server_lookup_reuse',[r for r in rows if r['kind']==1 and r['clock_reused']]),
            ('server_lookup_advance',[r for r in rows if r['kind']==1 and not r['clock_reused']])]:
        result[k]=describe([r['directory_write_commit_ns']for r in records])
    for k in (True,False):
        result['client_local_'+('advance'if k else 'reuse')]=describe([r['commit_ns']for r in local if r['clock_cas']==k])
    check([x['n']for x in result.values()]==[30,26,4,61,59],'commit groups')
    return final,result,table(local),table(marks)

def pair(d,label):
    receipt=d['receipt']
    trace=d['trace']
    check(sha(trace)==d['trace_sha256']and 'test '+CASE+' ...'in trace,'receipt')
    check(receipt['code'] in (101,0) and
          (receipt['code']==101)==('test result: FAILED. 0 passed; 1 failed;'in trace) and
          (receipt['code']==0)==('test result: ok. 1 passed; 0 failed;'in trace)==receipt['passed'],'native exit')
    marks=[json.loads(line)for line in re.findall(r'RS46_LOOPBACK (\{[^\n]+\})',trace)]
    check(trace.count('RS46_LOOPBACK ')==len(marks),'all completion markers')
    check((len(marks)==15)==receipt['passed'],'completion markers')
    seq=events(trace)
    rows=[dict(sample=label,**r)for n,roles in enumerate(seq,1)for r in exchanges(n,roles)]
    check(rows and rows[0]['kind']==2 and len(seq) in (len(marks),len(marks)+1),'first announcement')
    for n,roles in enumerate(seq,1):
        calls=[r for r in rows if r['round']==n]
        check([r['kind']for r in calls]==([2,1]*4)[:len(calls)],'call order')
        if n<=len(marks):
            check(len(calls)==8 and all(r['client_outcome']=='ok' for r in calls),'completed group')
    flat=[dict(sample=label,round=n,**event)for n,roles in enumerate(seq,1)for batch in roles.values()for event in batch]
    limits={'events':len(flat),'observed_rounds':len(seq),'completed_rounds':len(marks),
           'observed_calls':len(rows),'observed_announce':sum(r['kind']==2 for r in rows),
           'observed_lookup':sum(r['kind']==1 for r in rows),'first_omission':ORDER[0]}
    return limits,flat,rows

def first(r):
    check(r['kind']==2 and r['round']==r['request']==1 and
          r['client_connect_outcome']==r['client_query_write_outcome']=='ok','initial announce')
    check(r['client_outcome']in ('ok','io'),'first outcome')
    if r['client_outcome']=='io':
        check(r['client_io']=='WouldBlock' and r['client_errno']==11 and
              r['client_reply_header_outcome']=='io'and r['client_reply_body_ns']is None,'client observation')
    if r['client_outcome']=='ok':
        check(r['client_reply_header_outcome']=='ok' and r['client_reply_body_outcome']=='ok','complete first ACK')
    out=dict(client_outcome=r['client_outcome'],client_header=r['client_reply_header_outcome'],
             server_write=r['server_final_write_outcome'],directory_outcome=r['server_directory_accept_outcome'],
             arrival_marker_ns=r['client_start_to_accept_marker_ns'],
             accept_to_body_complete_ns=r['accept_to_body_end_ns'],
             before_commit_ns=r['body_end_to_commit_start_ns'],commit_ns=r['directory_write_commit_ns'],
             commit_outcome=r['directory_write_commit_outcome'],readback_ns=r['independent_readback_span_ns'],
             reply_write_ns=r['server_final_write_ns'],
             client_margin_after_commit_ns=r['client_left_at_commit_end_ns'],
             server_margin_after_commit_ns=r['server_left_at_commit_end_ns'],
             client_margin_after_write_ns=duration(r['client_deadline_ns'],r['reply_end_ns']),
             server_margin_after_write_ns=duration(r['server_deadline_ns'],r['reply_end_ns']))
    if r['commit_end_ns']is not None:
        out.update(client_expired_in_commit=r['commit_start_ns']<=r['client_deadline_ns']<r['commit_end_ns'],
                   client_ended_in_commit=r['commit_start_ns']<=r['client_end_ns']<r['commit_end_ns'])
    return out

def review(d):
    ref=d['reference']
    sources(ref)
    sources(d,NEW_TREE,NEW_IMAGE)
    check(ref['parent']==d['parent']and ref['stage365_source']==d['stage365_source'],'common source')
    for k in ('argv','device','version','environment','timeout'):
        check(ref['freeze'][k]==d['freeze'][k],'common run '+k)
    for k in ('libs','features','compiler'):
        check(ref['build'][k]==d['build'][k],'common build '+k)
    units=unit(d)
    merged={}
    flat=[]
    rows=[]
    result={'units':units,'isolated':direct(d),'base_commit':HEAD,'candidate_tree':CANDIDATE}
    for name,z in [('373',ref),('376',d)]:
        counts,f,rr=pair(z,name)
        flat+=f
        rows+=rr
        result[name]=dict(counts=counts,first=first(rr[0]),image=z['freeze']['image'],receipt=z['receipt'],
                          observer_tree=z['freeze']['candidate'])
        merged[name+'.log']=z['trace']
        initial=[event for event in f if event['round']==1 and event['role']=='server' and event['ordinal']==1]
        after_begin=time_at(one(initial,'directory_begin_immediate','ok'))
        before_cas=time_at(one(initial,'directory_clock_cas','begin'))
        r=result[name]['first']
        r['before_cas_window_ns']=duration(before_cas,after_begin)
        if r['before_cas_window_ns']is not None:
            check(r['before_cas_window_ns']>=0,'before CAS')
            if r['client_margin_after_write_ns']is not None:
                r['optimistic_client_margin_if_window_free_ns']=r['client_margin_after_write_ns']+r['before_cas_window_ns']
    check(result['373']['first']['client_outcome']=='io' and result['373']['first']['server_write']=='ok' and
          len([e for e in flat if e['sample']=='373'])==38 and
          result['373']['first']['commit_ns']==243050566 and
          result['373']['first']['before_cas_window_ns']==745967 and
          result['373']['first']['optimistic_client_margin_if_window_free_ns']==-49538175,'first trace')
    for e in rows:
        if e['directory_write_commit_ns']is not None:
            check(e['directory_write_commit_ns']==e['commit_end_ns']-e['commit_start_ns'],'commit span')
    for label in ('control-test.log','candidate-test.log'):
        record=next(k for k in d['logs']if k['log']==label)
        merged[label]=record['text']
    merged['isolated.csv']=table(result['isolated'])
    merged['isolated.log']=''.join('position '+str(z['position'])+' '+z['label']+'\n'+z['text']+'\n'for z in d['units']['results'])
    terminal,groups,local,rounds=aggregate(d,rr)
    result['376'].update(last=terminal,commit_groups=groups)
    merged['local.csv']=local
    merged['rounds.csv']=rounds
    merged['events.csv']=table(flat)
    merged['requests.csv']=table(rows)
    merged['admission.csv']=table(units)
    merged['summary.json']=json.dumps(result,sort_keys=True,indent=2)+'\n'
    return merged


def condensed(files):
    a=dict(files)
    omitted=[a.pop(k)for k in ('376.log','events.csv')]
    a['derived.sha256']=''.join(sha(txt)+'  '+key+'\n'for txt,key in zip(omitted,['376.log','events.csv']))
    a['last.log']='\n'.join(t for t in files['376.log'].splitlines()if
         t.startswith(('thread ','called ', 'assertion ', '  left: ', ' right: ','test result: ')))+'\n\n'+'\n'.join(
         k for k in files['376.log'].split('cell_rendezvous_timing schema=2 ')[-1].splitlines()
         if 'role=server' in k and 'ordinal=5 'in k or 'role=client'in k and re.search(r'sequence=(15[6-9]|16[0-3]) ',k))+'\n'
    return a

if __name__=='__main__':
    import sys
    full=review(load())
    for name,body in condensed(full).items():check((ROOT/name).read_bytes()==body.encode(),name)
    check(len(sys.argv)==1 or (len(sys.argv)==3 and sys.argv[1]=='--emit'),'arguments')
    if len(sys.argv)==3:
        dst=Path(sys.argv[2])
        dst.mkdir(mode=0o700)
        for key in ('376.log','events.csv'):
            with (dst/key).open('xb')as f:f.write(full[key].encode())
    print('OK statement counts, two builds, isolated cases, 7 complete groups and terminal commit.')
