"""Review a bounded diagnostic run. Never execute the instrumented binary."""
from pathlib import Path
from collections import Counter
import base64,csv,hashlib,io,itertools,json,lzma,re,struct

ROOT=Path(__file__).resolve().parent
HEAD='b5e33203c90f14a7af3d73fd6325162eb82d607d'
PARENT='e72ef809bce72ef4d52233447f89414a33c11798'
TREE='cd17cd8b5d5ca2d001395ed334f8866e04ed86be'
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
    b=lzma.decompress(base64.b64decode((ROOT/'inputs.xz64').read_bytes().strip(),validate=True))
    check(sha(b)=='79235499fecbb05bdcbe7d6e17fe24dc836f0c9393b59c43453129e445c66d87','inputs')
    d=json.loads(b)
    check(sha((ROOT/'private.patch').read_bytes())==d['patch'],'patch')
    return d

def sources(d):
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
    diff=changes(PARENT,TREE)
    old,new=d['originals'],d['modified']
    check(set(old)==set(new)==set(diff)=={TEST,D+'.rs',D+'/transport.rs',D+'/timing_probe.rs',D+'/directory.rs'},'diff')
    for k,(a,b)in diff.items():
        check(a==(b'100644',oid(b'blob',old[k].encode()))and b==(b'100644',oid(b'blob',new[k].encode())),'object '+k)
    check(sha(old[TEST])=='c597f18640924c582d133e52bd13b42827ccf11aa42f22230bb4bfd3bfc3ca6d','unmodified fixture')
    for path in (D+'/transport.rs',D+'/directory.rs'):
        check(new[path].replace('all(any(test, trnm_review_clock), unix)','all(test, unix)')==old[path],'only guards')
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
    check(f['commit']==HEAD==d['base_commit'] and f['tree']==PARENT and f['candidate']==TREE,'selection')
    check(f['image']==d['build']['sha256']==d['after']['image']==IMAGE,'program')
    check(d['after']['index']==d['candidate']['index']and d['after']['baseline']==d['parent']['index'],'post-run')
    check(f['device']=='ext4 8:2' and f['timeout']==790 and f['argv']==['--exact',CASE,'--test-threads=1','--nocapture'],'invocation')
    check(f['environment']==dict(TRNM_TRACE_RS46='1'),'observer enabled')
    for name,tree in [('parent',PARENT),('candidate',TREE)]:
        m=d[name]
        check(m['tree']==tree and m['files']==5698 and not m['missing'] and m['index_only']==36222 and
              m['lock']=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e','snapshot')
    log={k['log']:k for k in d['logs']}
    check(len(log)==len(d['logs'])==8 and all(z['rc']==0 for z in d['logs']),'all build steps')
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

def review(d):
    sources(d)
    trace=d['trace']
    check(sha(trace)==d['trace_sha256'],'sanitized transcript')
    check(d['receipt']['code']==101 and d['receipt']['passed']is False and d['receipt']['sha256']==
          'e7702a1339026eac2390702a25571fb1a88302095624e3169d7e58acc3ce3e3e','native exit')
    check('test '+CASE+' ...'in trace and 'matrix.rs:377:10:' in trace and 'kind: WouldBlock' in trace and
          'left: 1\n right: 8'in trace and 'test result: FAILED. 0 passed; 1 failed;' in trace and
          'RS46_LOOPBACK {'not in trace,'failed announcement')
    seq=events(trace)
    check(len(seq)==1 and len(seq[0]['client'])==8 and len(seq[0]['server'])==30,'trace scope')
    flat=[dict(round=n,**event)for n,roles in enumerate(seq,1)for batch in roles.values()for event in batch]
    rows=[r for n,roles in enumerate(seq,1)for r in exchanges(n,roles)]
    check(len(rows)==1 and rows[0]['kind']==2,'first announcement')
    r=rows[0]
    check(r['client_outcome']=='io'and r['client_io']=='WouldBlock'and r['client_errno']==11 and
          r['client_reply_header_outcome']=='io' and r['client_reply_body_ns']is None,'client observation')
    check(all(r[k+'_outcome']=='ok'for k in ['server_header_read','server_body_read',
             'directory_owner_lock','directory_begin_immediate','directory_clock_cas','directory_write_commit',
             'directory_readback_begin','directory_readback_commit','server_directory_accept',
             'server_serve_one','server_final_write']),'server outcomes')
    check(r['client_connect_outcome']==r['client_query_write_outcome']=='ok','client sent')
    check(all(e['deadline_ns']==r['client_deadline_ns'] for e in seq[0]['client']),'client deadline')
    check(all(e['deadline_ns']==r['server_deadline_ns'] for e in seq[0]['server'][5:]),'server deadline')
    frame=one(seq[0]['server'],'server_frame_ready')
    check(frame['value']==41,'reply frame')
    end=one([x for x in seq[0]['client']if x['outcome']=='io'],'client_reply_header')
    check(r['commit_start_ns']<r['client_deadline_ns']<=end['at_ns']<=r['client_end_ns']<r['commit_end_ns']
          <r['independent_readback_start_ns']<r['independent_readback_end_ns']<frame['at_ns']
          <r['reply_start_ns']<r['reply_end_ns']<r['server_deadline_ns'],'timing order')
    stages=[('client_start_ns','accept_marker_ns'),('accept_marker_ns','commit_start_ns'),
            ('commit_start_ns','commit_end_ns'),('commit_end_ns','independent_readback_start_ns'),
            ('independent_readback_start_ns','independent_readback_end_ns'),
            ('independent_readback_end_ns','reply_start_ns'),('reply_start_ns','reply_end_ns')]
    measures=[dict(start=a,stop=b,start_ns=r[a],end_ns=r[b],elapsed_ns=r[b]-r[a])for a,b in stages]
    check(all(m['elapsed_ns']>=0 for m in measures)and sum(m['elapsed_ns']for m in measures)==
          r['reply_end_ns']-r['client_start_ns'],'intervals')
    summary=dict(receipt=d['receipt'],commit=HEAD,source=PARENT,diagnostic_tree=TREE,image=IMAGE,
        rounds_completed=0,first_pair_from_order=ORDER[0],observed_connections=1,expected_connections=8,
        event_count=len(flat),reply_frame_bytes=frame['value'],server_time_left_after_write_ns=r['server_deadline_ns']-r['reply_end_ns'],
        observed_client_header_error_ns=end['at_ns'],commit_minus_nominal_client_ns=r['directory_write_commit_ns']-200_000_000,
        client_deadline_to_reply_end_ns=r['reply_end_ns']-r['client_deadline_ns'],request=r)
    return {'events.csv':table(flat),'intervals.csv':table(measures),'summary.json':json.dumps(summary,sort_keys=True,indent=2)+'\n',
            'diagnostic.log':trace}

if __name__=='__main__':
    files=review(load())
    for name,body in files.items(): check((ROOT/name).read_bytes()==body.encode(),name)
    print('OK 38 events, 1 announcement, no completed group, both deadline comparisons and all stage boundaries.')
