"""Read stored observations only. No test executable, subprocess or socket."""
from pathlib import Path
from collections import Counter
import base64,csv,difflib,hashlib,io,json,lzma,re

ROOT=Path(__file__).resolve().parent
CELL='trillionnium/crates/trnm-data-availability/src/cell/'
DISC=CELL+'discovery/'
PRE='cell::discovery::tests::'
CASES={2:PRE+'discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets',
       3:PRE+'provider_identity_survives_budget_refusal_and_consumer_process_restart',
       4:PRE+'first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts'}
OLD='e75409a79b55acffb4a25b89f5b3a9bf3a248f97'
RUN='c9545dcf488403f5c1b5177703973a0a122046d8'
PRE360='4e522fd27eb8e3012049c660e66b9c0dc6869919'
CAND='e72ef809bce72ef4d52233447f89414a33c11798'
LIBRARY='a50b6661293eae3a5168e775f137ed5568a58bd80c6cd248e24d7ac9a3486a86'
ORDER=[('forward',2),('forward',3),('forward',4),('reverse',4),('reverse',3),('reverse',2)]

def check(ok,why):
    if not ok: raise ValueError(why)

def sha(data):
    return hashlib.sha256(data.encode() if isinstance(data,str) else data).hexdigest()

def obj(kind,b):
    return hashlib.sha1(kind+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()

def load():
    data=lzma.decompress(base64.b64decode((ROOT/'inputs.xz64').read_bytes().strip(),validate=True))
    check(sha(data)=='0f5686217ec1900171bdd8184e9eecab77224902ecc9b23c41fcf5f9dc77e25e','capture')
    return json.loads(data)

def older(d):
    a=d['archive']
    check(sha(a['SHA256SUMS'])=='0caaec5f74d6c8a176ebb0a493e41214cdd89f98344c009f2edca072f1dceb32','337 manifest')
    sums={r.split()[1]:r.split()[0] for r in a['SHA256SUMS'].splitlines()}
    for n in ['native.csv','frames.csv','origins.json']:
        check(sha(a[n])==sums[n],'337 '+n)
    meta=json.loads(a['origins.json'])
    check(meta['tree']==OLD and meta['commit']=='00c9be7e1f92415f6c8d7b52ccc6c1e1252b4f5c','337 source')
    for n in ('tests.rs','transport.rs','directory.rs'):
        b=(d['old_dir'] if n=='directory.rs' else d['files'][n]).encode()
        check([obj(b'blob',b),sha(b)]==meta['blobs'][DISC+n],'337 blob '+n)
    return meta

def sources(d):
    trees={}
    for oid,raw in d['trees'].items():
        b=base64.b64decode(raw,validate=True)
        check(obj(b'tree',b)==oid,'tree')
        entries={}
        while b:
            mode,b=b.split(b' ',1)
            name,b=b.split(b'\0',1)
            name=name.decode()
            check(len(b)>=20 and name not in entries and '/' not in name,'node')
            entries[name]=(mode,b[:20].hex())
            b=b[20:]
        trees[oid]=entries
    def find(node,path):
        for part in path.split('/'): mode,node=trees[node][part]
        return mode,node
    def changes(a,b,prefix=''):
        out=[]
        for k in sorted(trees[a].keys()|trees[b].keys()):
            prev,new=trees[a].get(k),trees[b].get(k)
            if prev==new:continue
            if prev and new and prev[0]==new[0]==b'40000':
                out.extend(changes(prev[1],new[1],prefix+k+'/'))
            elif not prev and new[0]==b'40000':
                check(list(trees[new[1]])==['process.rs'],'single child')
                out.append(prefix+k+'/process.rs')
            else:
                out.append(prefix+k)
        return out
    delta=changes(RUN,PRE360)
    last=changes(PRE360,CAND)
    check(sorted(delta)==[CELL[:-1]+'.rs']+sorted(CELL+n for n in [
            'adoption/tests/selected_files.rs','adoption_boundary/tests.rs','tensor.rs','tensor_tests.rs']),'358 delta')
    check(sorted(last)==[CELL+'adoption/tests/selected_files.rs',CELL+'adoption/tests/selected_files/process.rs'],'360 delta')
    check(len({find(h,DISC[:-1]+'.rs')for h in (RUN,PRE360,CAND)})==1,'discovery entry unchanged')
    check(len({find(h,DISC[:-1])for h in (RUN,PRE360,CAND)})==1,'discovery subtree unchanged')
    for name,text in d['files'].items():
        check(find(RUN,DISC+name)==(b'100644',obj(b'blob',text.encode())),name+' source')
    t=d['files']['tests.rs'].splitlines()
    for n,pattern in [(74,'Duration::from_secs(10)'),(78,'Duration::from_millis(200)'),(79,'Duration::from_secs(10)'),
                      (179,'Duration::from_millis(250)'),(180,'Duration::from_secs(30)'),(1352,'CellProviderDirectoryV1::open'),
                      (1368,'retained_identities, 1'),(1372,'assert_eq!(rows, [wire("1")])'),(1374,'fetch_discovered_cell_to_file_observed'),
                      (1464,'assert!(status.success())'),(1467,'served.connections, 3')]:
        check(pattern in t[n-1],'test line '+str(n))
    tr=d['files']['transport.rs'].splitlines()
    for n,item in [(536,'transport.overall.min'),(540,'let started = Instant::now()'),(626,'started.elapsed().as_nanos()')]:
        check(item in tr[n-1],'exchange line')
    before=d['old_dir']
    after=d['files']['directory.rs']
    for token in ['directory_write_commit','directory_readback_commit','directory_readback_begin',
                  'discovery committed readback','validate_schema(&readback)?','check_deadline(deadline)?','DELETE','FULL']:
        check(before.count(token)==after.count(token)>0,'directory '+token)
    check('let record = row.record()?;' in before and 'let record = row.record()?;' not in after,'row reuse')
    check('manifest_rows(&tx, request.manifest, deadline, Some(&mut records))' in after and
          'manifest_rows(&readback, request.manifest, deadline, None)' in after,'independent lookup')
    return dict(tested=RUN,pre360=PRE360,candidate=CAND,changes_to_358=delta,additional_360=last,
                discovery_tree=find(RUN,DISC[:-1])[1],discovery_module=find(RUN,DISC[:-1]+'.rs')[1],
                recorded_files={n:sha(f)for n,f in d['files'].items()},old_directory=sha(before))

def build(d,freeze):
    check(d['device']=='ext4 8:2','current volume')
    check(freeze['tree']==RUN and freeze['commit']=='23df6c2f4dd36052c767390dbe6e566ee7005c36','362 target')
    check(freeze['source']==sha(d['files']['tests.rs']),'test digest')
    c=d['compile']
    exe='trnm_data_availability-b3bc5f2f895fe732'
    cmd=c['execution']['command']
    check(cmd[:2]==['cargo','test'] and {'--no-run','--all-features','--workspace','--offline','--locked'}<=set(cmd),'features')
    check(c['execution']['rc']==0 and c['metadata']['tests.jsonl']==c['execution']['stdout_sha256'] and
          c['done']=={'success':True,'reason':'build-finished'},'build result')
    check(c['program']['sha256']==freeze['library']==LIBRARY and c['program']['bytes']==50970032,'image')
    check(set(c['verified'])=={'verified_programs','artifacts/debug/deps'} and
          all(t==[LIBRARY,50970032]for t in c['verified'].values()),'physical objects')
    check(c['artifacts']['executable'].endswith('/'+exe) and c['targets']['exe']=='debug/deps/'+exe and
          c['targets']['test'] and c['artifacts']['profile']['test'] and
          c['targets']['features']==c['artifacts']['features']==['default'],'target')
    roster=c['roster']
    check(roster['exe']==exe and len(roster['all'].splitlines())==1012 and len(roster['ignored'].splitlines())==17,'roster')
    for t,name in CASES.items():
        check(roster['all'].splitlines().count(name+': test')==1 and
              roster['ignored'].splitlines().count(name+': test')==int(t==3),'roster binding')

def csvdata(text):
    return list(csv.DictReader(io.StringIO(text)))

def exchanges(identifier,t,log,ok):
    pattern=r'phase=exchange ordinal=(\d+) kind=(\d+) last_stage=(\w+) elapsed_ns=(\d+) received_bytes=(\d+) failure=([^\n]+)'
    frames=[dict(id=identifier,tcp=t,order=n,local_ordinal=int(order),kind=int(kind),stage=stage,
                 elapsed_ns=int(ns),received_bytes=int(count),error=error)
            for n,(order,kind,stage,ns,count,error) in enumerate(re.findall(pattern,log),1)]
    check(len(frames)==log.count('phase=exchange ')>0,'all exchanges')
    for f in frames:
        check(f['elapsed_ns']>0 and (f['stage']=='complete')==(f['error']=='None'),'frame status')
    marks=re.findall(r'consumer pid=P?(\d+) sequence=(\d+) case=(\w+) retained=(\d+)',log)
    n=log.count('running 1 test')
    yes=log.count('test result: ok. 1 passed; 0 failed; 0 ignored;')
    no=log.count('test result: FAILED.')
    check(n==yes+no and log.count('test '+CASES[t]+' ...')==n,'harness')
    if ok:
        shape={2:[(2,41),(1,345),(1,345)],3:[(2,41),(1,345),(1,345)]*2,4:[(2,41),(2,41),(1,680),(1,680)]}
        check([(f['kind'],f['received_bytes'])for f in frames]==shape[t],'complete byte schedule')
        check(yes==n==(3 if t==3 else 1) and no==0,'success exit')
        expected=[(p,p,c,'1')for p in ['1','2']for c in ['connection','byte']]if t==3 else []
        check(marks==expected,'consumer observations')
        check(all(f['stage']=='complete' and f['local_ordinal']==1 for f in frames),'frame outcome')
    else:
        check(no>0,'failure exit')
    return frames,marks,n

def historical(d,meta):
    a=d['archive']
    runs=csvdata(a['native.csv'])
    previous=csvdata(a['frames.csv'])
    check(len(runs)==len(d['old_cases'])==27 and len(previous)==83,'337 denominators')
    frames=[]
    for r,c in zip(runs,d['old_cases']):
        name=c['group']+'/'+c['label']
        t=c['tcp']
        check((r['id'],int(r['tcp']),r['selector'])==(name,t,CASES[t]),'337 order')
        check(sha(c['log'])==c['normalized_sha256'] and c['log_sha256']==r['archived_log_sha256'],'337 logs')
        check(c['binary']==meta['images'][c['group']]==r['binary'],'337 identity')
        check(int(r['process_ns'])==c['elapsed_ns'] and c['rc']==int(r['rc']) in [0,101],'337 rc')
        check((r['status']=='accepted')==(c['rc']==0),'337 status')
        check(int(r['ignored_override'])==int(t==3),'337 ignored override')
        if c['argv'] is not None:
            check(CASES[t] in c['argv'] and ('--ignored' in c['argv'])==(t==3),'337 invocation')
        parts,marks,count=exchanges(name,t,c['log'],c['rc']==0)
        check(len(parts)==int(r['exchange_count']) and len(marks)==int(r['identity_marks']) and
              count==int(r['launches']) and max(p['elapsed_ns']for p in parts)==int(r['max_exchange_ns']),'337 totals')
        frames.extend(parts)
    check([{k:str(v)for k,v in f.items()} for f in frames]==previous,'337 original frames')
    check(Counter(r['status']for r in runs)==Counter(
        accepted=12,announce=9,retention=2,child_observation=2,cold_read=1,connection_count=1),'337 outcomes')
    check(len({r['binary']for r in runs})==5 and
          all(r['binary']!=LIBRARY for r in runs),'independent programs')
    return runs,frames

def fresh(d):
    freeze=json.loads(d['reports']['freeze.json'])
    build(d,freeze)
    rows=[json.loads(x)for x in d['reports']['runs.jsonl'].splitlines()]
    check(freeze['jobs']==[[m,t,CASES[t]]for m,t in ORDER] and len(rows)==len(d['logs'])==6,'362 order')
    results=[]
    frames=[]
    details=[]
    for (mode,t),r in zip(ORDER,rows):
        filename=mode+str(t)+'.log'
        check((r['mode'],r['i'],r['name'],r['log'])==(mode,t,CASES[t],filename),'run order')
        check(r['options']==['--exact',CASES[t],'--test-threads=1','--nocapture']+(['--ignored']if t==3 else []),'flags')
        check(r['ok'] is True and r['rc']==0 and r['elapsed_ns']>0,'actual exit')
        entry=d['logs'][filename]
        log=entry['text']
        check(sha(log)==entry['normalized']and r['hash']==r['raw'],'362 digest')
        if t!=3:
            check(sha(log)==r['hash'] and entry['bytes']==len(log.encode()),'raw log')
        name='362-desktop/'+filename[:-4]
        parts,marks,count=exchanges(name,t,log,True)
        check(log.count('1011 filtered out;')==count,'roster total')
        check(all(f['elapsed_ns']<200_000_000 for f in parts),'362 observed timing')
        q=[f for f in parts if f['kind']==1]
        boot=re.findall(r'phase=bootstrap round=0 source=0 elapsed_ns=(\d+) complete=true failure=None',log)
        selection=re.findall(r'phase=selection candidates=(\d+) observation=CellDiscoveryObservationV1 \{ connection_attempts: 1, received_response_bytes: (\d+), record_validation_attempts: (\d+), rejected_records: 0, capacity_rejections: 0, rejected_bootstraps: 0 \}',log)
        slots=re.findall(r'phase=record_validation round=0 source=0 slot=(\d+) accepted=true failure=None',log)
        need=2 if t==4 else 1
        check(len(boot)==len(q)==len(selection) and slots==[str(k)for k in range(need)]*len(q),'queries')
        for i,(bootstrap,observation,f) in enumerate(zip(boot,selection,q)):
            check(tuple(map(int,observation))==(need,f['received_bytes'],need) and int(bootstrap)>=f['elapsed_ns'],'selection observations')
            mark=marks[i]if marks else ('','','','')
            details.append(dict(id=name,exchange=f['order'],bootstrap_ns=int(bootstrap),candidates=need,
                         consumer_in_run=mark[0],sequence=mark[1],case=mark[2],retained=mark[3]))
        results.append(dict(id=name,tcp=t,selector=CASES[t],ignored_override=int(t==3),rc=r['rc'],status='accepted',
                       sites='',process_ns=r['elapsed_ns'],launches=count,identity_marks=len(marks),ack=len(parts)-len(q),
                       query_complete=len(q),exchange_count=len(parts),max_exchange_ns=max(f['elapsed_ns']for f in parts),
                       binary=LIBRARY,archived_log_sha256=r['hash']))
        frames.extend(parts)
    check(len(frames)==26 and len(details)==16 and sum(len([f for f in frames if f['received_bytes']==n])for n in [41,345,680])==26,'new denominator')
    return results,frames,details

def table(items):
    buf=io.StringIO()
    out=csv.DictWriter(buf,fieldnames=list(items[0]),lineterminator='\n')
    out.writeheader()
    out.writerows(items)
    return buf.getvalue()

def strata(runs,frames):
    output=[]
    for group in dict.fromkeys(r['id'].split('/')[0]for r in runs):
        for tcp in (2,3,4):
            calls=[r for r in runs if r['id'].startswith(group+'/')and int(r['tcp'])==tcp]
            done=[int(r['process_ns'])for r in calls if int(r['rc'])==0]
            f=[x for x in frames if x['id']in {r['id']for r in calls}]
            accepted=[x['elapsed_ns']for x in f if x['stage']=='complete']
            incomplete=[x['elapsed_ns']for x in f if x['stage']!='complete']
            row=dict(group=group,tcp=tcp,binary=calls[0]['binary'],runs=len(calls),passed=len(done),
                     complete=len(accepted),incomplete=len(incomplete),identity_marks=sum(int(r['identity_marks'])for r in calls))
            for tag,data in [('successful_process',done),('complete_exchange',accepted),('incomplete_exchange',incomplete)]:
                row[tag+'_minimum_ns']=min(data,default='')
                row[tag+'_maximum_ns']=max(data,default='')
            output.append(row)
    return output

def review(d):
    meta=older(d)
    code=sources(d)
    old,oldframes=historical(d,meta)
    new,newframes,detail=fresh(d)
    observed=[v['elapsed_ns']for v in newframes]
    check(len([x for x in oldframes if x['stage']!='complete'])==17,'older incomplete')
    summary=dict(source=code,
        receipt_hashes={k:sha(v)for k,v in d['reports'].items()},
        old=dict(tree=OLD,runs=len(old),outcomes=Counter(r['status']for r in old),
                 exchanges=len(oldframes),complete=sum(f['stage']=='complete'for f in oldframes)),
        current=dict(tree=RUN,image=LIBRARY,top_level=len(new),exit_codes=[r['rc']for r in new],
                 total_rust_reports=sum(r['launches']for r in new),identity_marks=sum(r['identity_marks']for r in new),
                 exchanges=len(observed),max_ns=max(observed),nominal_200ms_minus_max_ns=200_000_000-max(observed),
                 bytes_by_size=Counter(f['received_bytes']for f in newframes),
                 total_discovery_reply_bytes=sum(f['received_bytes']for f in newframes)))
    check(summary['current']['bytes_by_size']==Counter({41:10,345:12,680:4}),'frame counts')
    files={'current.csv':table(new),'frames.csv':table(newframes),'queries.csv':table(detail),
           'prior.csv':d['archive']['native.csv'],'prior_frames.csv':d['archive']['frames.csv'],
           'strata.csv':table(strata(old,oldframes)+strata(new,newframes)),
           'directory.diff':''.join(difflib.unified_diff(d['old_dir'].splitlines(True),d['files']['directory.rs'].splitlines(True),
                                    '00c9be7e/directory.rs','23df6c2f/directory.rs')),
           'summary.json':json.dumps(summary,sort_keys=True,indent=2)+'\n'}
    return files

if __name__=='__main__':
    files=review(load())
    for k,expected in files.items():
        check((ROOT/k).read_bytes()==expected.encode(),k)
    print('Verified 27 earlier runs and 83 exchanges separately from 6 runs and 26 exchanges. Totals, source changes and selections agree.')
