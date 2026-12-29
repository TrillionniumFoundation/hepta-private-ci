"""Recompute local retrieval and readback receipts without invoking native code."""
from pathlib import Path
import base64,csv,hashlib,io,itertools,json,lzma,re,struct

ROOT=Path(__file__).resolve().parent
NAME='discovered_rs46_all_two_erasures'
CONTROL='configured_rs46_all_two_erasures'
IMAGE='aa9e1e5678ce01c558557589fae32f20cd8e49477eb2800c5641138dafad5251'
PREVIOUS='41808ee250d9d184daeb0efe95daf17eab7eb5a3fcdf8469ca5e6d07c75dfaf0'
CASE_ORDER=[(1,3),(0,3)]
CASE_ORDER += [p for p in itertools.combinations(range(6),2) if p not in CASE_ORDER]

def check(ok,label):
    if not ok:raise ValueError(label)

def sha(b):
    return hashlib.sha256(b.encode() if isinstance(b,str)else b).hexdigest()

def oid(kind,b):
    return hashlib.sha1(kind+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()

def load():
    b=lzma.decompress(base64.b64decode((ROOT/'inputs.xz64').read_bytes().strip(),validate=True))
    check(sha(b)=='15e5007dba39a3c04f1fed0bcc30a82243207fcf35fd98abec5c4bcc15be0081','capture digest')
    return json.loads(b)

def check_versions(d):
    f=d['freeze']
    check(f['tree']=='c9545dcf488403f5c1b5177703973a0a122046d8' and
          f['commit']=='23df6c2f4dd36052c767390dbe6e566ee7005c36','source identity')
    h=f['tree']
    check(d['source_path']=='trillionnium/crates/trnm-data-availability/tests/rs46_loopback_matrix.rs','path')
    for part in d['source_path'].split('/'):
        data=base64.b64decode(d['trees'][h],validate=True)
        check(oid(b'tree',data)==h,'source tree')
        entries={}
        while data:
            mode,data=data.split(b' ',1)
            name,data=data.split(b'\0',1)
            key=name.decode()
            check(key not in entries and '/' not in key and len(data)>=20,'source entry')
            entries[key]=(mode,data[:20].hex())
            data=data[20:]
        mode,h=entries[part]
    check(mode==b'100644'and h==oid(b'blob',d['source'].encode()),'matrix blob')
    check(f['before']==d['after'] and d['after']['device']=='ext4 8:2','fixed volume and inputs')
    check(d['after']['source']==sha(d['source']) and d['after']['binaries']==[[IMAGE,9288624]]*2,'program hash')
    check(f['program']['target']==f['target'].split('/') and f['program']['sha256']==IMAGE and
          f['program']['bytes']==9288624,'inventory')
    check(f['argv']==['--exact',NAME,'--test-threads=1','--nocapture'] and f['timeout']==790,'original selector')
    check(f['selection']['all'].splitlines().count(NAME+': test')==1 and
          NAME+': test'not in f['selection']['ignored'].splitlines(),'roster')
    for key,sub in [('freeze.json',f),('after.json',d['after']),
                    ('receipt.json',{x:y for x,y in d['receipt'].items()if x!='clean'})]:
        check(sha(json.dumps(sub,sort_keys=True))==d['anchors'][key],key)
    c=d['build']
    check(c['execution']['rc']==0 and {'test','--all-features','--offline','--locked','--workspace','--no-run'}
          <=set(c['execution']['command'])and c['done']==dict(reason='build-finished',success=True),'compile')
    check(c['execution']['stdout_sha256']==c['metadata']['tests.jsonl'] and
          c['artifact']['executable'].endswith('/'+f['selection']['exe']) and c['artifact']['profile']['test'] and
          c['test']['exe']=='debug/deps/'+f['selection']['exe'] and c['test']['test'] and
          c['test']['source']==d['source_path'],'compiled target')
    old=d['old']
    check(sha(old['SHA256SUMS'])=='e1b8b42ba73c6d005db174957e6e2e2761090fed7d7ae1d39368f17464e8a36b','archive')
    sums={line.split()[1].removeprefix('./'):line.split()[0]for line in old['SHA256SUMS'].splitlines()}
    check(sums['rs46_loopback_matrix.rs']==sha(old['rs46_loopback_matrix.rs']),'old source')
    check("args=['--exact',case,'--test-threads=1','--nocapture']"in '\n'.join(old['run_lines'])and
          'stderr=subprocess.STDOUT,timeout=790'in '\n'.join(old['run_lines']),'old invocation')
    check([x['case']for x in old['calls']]==[CONTROL,NAME] and [x['index']for x in old['calls']]==[25,26]
          and all(x['exe_hash']==PREVIOUS and not x['ignored'] for x in old['calls']),'old cases')
    return h

def contract(d):
    old=d['old']['rs46_loopback_matrix.rs']
    new=d['source']
    for token in ('impl Directory {','fn limits()', 'fn listen()'):
        def item(text):
            start=text.index(token)
            return text[start:text.index('\n}',start)+2]
        check(item(old)==item(new),'unchanged '+token)
    for src in (old,new):
        check(src.count('TcpListener::bind(')==1 and 'TcpListener::bind((Ipv4Addr::LOCALHOST, 0))'in src
              and 'CellDiscoveryAddressPolicyV1::LoopbackDevOnly' in src,'only loopback')
        for token in ['request_timeout: Duration::from_millis(200)','request_timeout: Duration::from_millis(250)',
                      'overall_timeout: Duration::from_secs(10)','lifetime: Duration::from_secs(30)',
                      'Instant::now() + Duration::from_secs(20)','fn '+NAME+'()', 'assert_eq!(complete.len(), 15)',
                      'assert!(repaired.cache_readback_observed())','CellStoreV1::open_read_only(&target_file)',
                      'verify_cached(&reopened','reopened.materialize(&pins.model','for (i, float) in data.chunks_exact(4)',
                      'assert_eq!(bytes, repaired.source())']:
            check(token in src,'source '+token)
    check('fn '+NAME+'() {\n    exercise(true, false);' in new and 'fn '+NAME+'() {\n    exercise(true);' in old,'arm')
    check('versioned(root, 2, 0)' in new and 'RowSource::Fresh' in new,'cold fixture')
    for line in ['assert_eq!(traffic.downloaded + traffic.local, 1428);',
                 'assert_eq!(client.cache_usage().unwrap().chunk_rows, prior + missing);',
                 'assert_eq!(usage.cache_bytes_committed, 2 * len);','assert!(repaired.rejected_slots().is_empty());',
                 'assert_eq!(served.completed_requests, expected);','assert_eq!(fetched.downloaded_chunks, 1);',
                 'assert_eq!(fetched.rejected_responses, 0);','assert_eq!(ack.received_response_bytes, 41);',
                 'assert_eq!(lookup.record_validation_attempts, 1);','assert_eq!(actual, wire);']:
        check(line in new,'storage '+line)
    header=re.search(r'fn payload.*?let header = br#"(.*?)"#;',new,re.S).group(1).encode()
    check(header.decode() in old and json.loads(header)=={'weights':dict(dtype='F32',shape=[257],data_offsets=[0,1028])},'tensor spec')
    wire=struct.pack('<Q',len(header))+header+b''.join(struct.pack('<f',i/8)for i in range(257))
    check(len(wire)==1101,'wire size')
    return sha(wire)

def parse(text,receipt,n,discovery,new,identity,source):
    check(sha(text)==receipt['clean'],'sanitized transcript')
    name=NAME if discovery else CONTROL
    check(text.count('running 1 test')==1 and text.count('test '+name+' ...')==1,'selector')
    check(receipt['code']==(101 if discovery else 0) and receipt['passed']==(not discovery),'native result')
    marker='test result: FAILED. 0 passed; 1 failed;' if discovery else 'test result: ok. 1 passed; 0 failed;'
    check(text.count(marker)==1,'terminal')
    records=[json.loads(t)for t in re.findall(r'RS46_LOOPBACK (\{[^\n]+\})',text)]
    check(len(records)==text.count('RS46_LOOPBACK ')==n,'completed records')
    for i,r in enumerate(records):
        slots=[s for s in range(6)if s not in CASE_ORDER[i]]
        check(r['missing']==list(CASE_ORDER[i])and r['slots']==slots,'ordered missing pairs')
        check(r['source_sha256']==identity and r['source_bytes']==1101 and r['values_read']==257,'tensor')
        check(r['tcv2_reopened'] is True and r['cache_bytes_reserved']==2202,'reopen')
        check(r['replacement_published']==(i<2)and r['replacement_slot']==([1,3][i]if i<2 else None),'replacement')
        check(r['distinct_data_listeners']==4 and r['connections']==(16 if discovery else 8),'listeners')
        check(r['profile']==('signed-rendezvous'if discovery else 'configured'),'profile')
        check(r['crs1_bytes']==1428 and r['manifest_bytes']==1060 and
              r['reconstruction_bytes_reserved']==1101+6*(1428//4),'repair')
        if new:
            check(r['repair_input_bytes']==1428 and r['local_crs1_bytes']==r['cached_mask']==0,'cold input')
        counts=dict(data_response_bytes=1428+1060+8*9,data_request_bytes_calculated=8*37,
                    announce_response_bytes=(4*41 if discovery else 0),lookup_response_bytes=(4*345 if discovery else 0),
                    control_request_bytes_calculated=(4*(7+192+7+335) if discovery else 0))
        check(all(r[k]==v for k,v in counts.items()) and r['application_bytes_calculated']==sum(counts.values()),'byte accounting')
    status=dict(elapsed_ns=receipt['elapsed_ns'],code=receipt['code'],finished=len(records),expected=15,
                passed=receipt['passed'],original_sha256=receipt['sha256'])
    if discovery:
        loc=(377,610,5) if new else (339,465,3)
        ack,server,count=loc
        lines=source.splitlines()
        check('announce_cell_provider(' in '\n'.join(lines[ack-9:ack])and '.unwrap();'in lines[ack-1]and
              'assert_eq!(report.connections,' in lines[server-1],'source locations')
        check('kind: WouldBlock' in text and 'matrix.rs:'+str(ack)+':10:'in text and
              'matrix.rs:'+str(server)+':17:'in text and ('left: '+str(count)+'\n right: 8')in text,'failed calls')
        status.update(announcement_line=ack,server_line=server,observed_connections=count,expected_connections=8,
                      next_missing_from_order=CASE_ORDER[n],later_unreached=14-n)
    keys=['connections','source_bytes','values_read','crs1_bytes','manifest_bytes','announce_response_bytes',
          'lookup_response_bytes','data_request_bytes_calculated','data_response_bytes','control_request_bytes_calculated',
          'application_bytes_calculated','cache_bytes_reserved','reconstruction_bytes_reserved']
    status.update(completed_only={key:sum(r[key]for r in records)for key in keys})
    return status,records

def table(records):
    out=io.StringIO()
    writer=csv.DictWriter(out,list(records[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    return out.getvalue()

def review(d):
    blob=check_versions(d)
    fixture=contract(d)
    check(d['anchors']['run.log']==d['receipt']['sha256'],'raw binding')
    old=d['old']
    labels=['243-configured','243-discovered','368-discovered']
    sets=[]
    summary=dict(commit=d['freeze']['commit'],target_tree=d['freeze']['tree'],matrix_blob=blob,
                 payload_sha256=fixture,frozen_program=IMAGE,previous_program=PREVIOUS)
    reports={}
    for i,(text,entry,n) in enumerate(zip(old['logs']+[d['log']],old['calls']+[d['receipt']],[15,12,7])):
        src=d['source'] if i==2 else old['rs46_loopback_matrix.rs']
        status,records=parse(text,entry,n,i>0,i==2,fixture,src)
        sets.append(records)
        summary[labels[i]]=status
        reports[labels[i]+'.log']=text
        reports[labels[i]+'.csv']=table(records)
    for a,b in zip(sets[1],sets[2]):
        check(all(a[k]==b[k] for k in a),'same completed fields')
    matrix=[]
    for i,pair in enumerate(CASE_ORDER):
        row=dict(ordinal=i+1,missing=' '.join(map(str,pair)),slots=' '.join(str(x)for x in range(6)if x not in pair))
        for label,records in zip(labels,sets):
            row[label]='recorded' if i<len(records) else ('failed, pair inferred'if i==len(records)else 'not reached')
        matrix.append(row)
    reports['matrix.csv']=table(matrix)
    reports['summary.json']=json.dumps(summary,sort_keys=True,indent=2)+'\n'
    return reports

if __name__=='__main__':
    files=review(load())
    for k,text in files.items():
        check((ROOT/k).read_bytes()==text.encode(),k)
    print('Verified the historical configured pass and both discovery failures, including all 15, 12 and 7 completed records.')
