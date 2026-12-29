"""B06 offline acceptance check. No application execution or network access."""
from pathlib import Path
import base64, collections as c, csv, hashlib, io, json, lzma, re
ROOT = Path(__file__).resolve().parent
TREE = 'e75409a79b55acffb4a25b89f5b3a9bf3a248f97'
REV = '00c9be7e1f92415f6c8d7b52ccc6c1e1252b4f5c'
SELECT = {
 2:'discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets',
 3:'provider_identity_survives_budget_refusal_and_consumer_process_restart',
 4:'first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts'}
SELECT = {k:'cell::discovery::tests::'+v for k,v in SELECT.items()}
A,Q,W = (2,41),(1,345),(1,680)
EXPECTED = {2:[A,Q,Q],3:[A,Q,Q,A,Q,Q],4:[A,A,W,W]}
TRACE = re.compile(r'cell_discovery phase=exchange ordinal=(\d+) kind=(\d+) last_stage=(\w+) elapsed_ns=(\d+) received_bytes=(\d+) failure=([^\n]+)')
MARKS = re.compile(r'consumer pid=(P\d+) sequence=([12]) case=(connection|byte) retained=(\d+)')
def require(val, label):
    if not val:
        raise ValueError(label)
def sha(v):
    return hashlib.sha256(v.encode() if isinstance(v,str) else v).hexdigest()
def load():
    return json.loads(lzma.decompress(base64.b64decode((ROOT/'inputs.xz64').read_bytes().strip(),validate=True)))
def csvfile(rows):
    f=io.StringIO()
    wr=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    wr.writeheader()
    wr.writerows(rows)
    return f.getvalue()
def inputs(d):
    require(d['commit']==REV and d['tree']==TREE,'fixed source')
    require(d['roster']=='f24ff478c021c93b1fff608cca46b0add59654fc735a0cc967785eb0b852335a','classic roster')
    require(len(d['images'])==6 and len(set(d['images'].values()))==5 and d['images']['215-ai395']==d['images']['223-ai395'],'build identity')
    require(len(d['archives'])==6 and len(d['blobs'])==4,'archive scope')
    for name,(oid,h) in d['blobs'].items():
        b=d['source'][Path(name).name].encode()
        require(sha(b)==h and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid,name)
    def checklines(f,conditions):
        lines=d['source'][f].splitlines()
        for i,m in conditions.items():
            require(m in lines[i-1], f+' line '+str(i))
    checklines('tests.rs',{
       74:'from_secs(10)',78:'request_timeout: Duration::from_millis(200)',79:'overall_timeout: Duration::from_secs(10)',
       179:'request_timeout: Duration::from_millis(250)',180:'lifetime: Duration::from_secs(30)',
       406:SELECT[2].split('::')[-1],427:'announce_cell_provider',462:'retained, 1',463:'!output.exists()',464:'.is_none()',
       469:'received_response_bytes: 345',470:'max_response_bytes: 345',476:'provider.stop()',477:'0,',480:'connections, 3',
       484:SELECT[4].split('::')[-1],509:'unwrap()',536:'unwrap()',538:'!cold.manifest_initial_cache_hit',539:'rejected_responses, 1',
       558:'warm.manifest_initial_cache_hit',559:'rejected_responses, 0',568:'cached_chunks',570:'bytes',571:'bytes',572:'provider.stop(), 1',573:'connections, 4',
       1329:'#[ignore',1330:SELECT[3].split('::')[-1],1368:'retained_identities, 1',1372:'rows, [wire("1")]',1386:'received_response_bytes: 345',
       1402:'!output.exists()',1405:'result.unwrap()',1448:'(1, 41)',1452:'Command::new',1456:'--ignored',1464:'status.success()',1467:'connections, 3',1475:'output-{case}'})
    checklines('transport.rs',{536:'transport.overall.min(Instant::now() + transport.timeout)',540:'started = Instant::now()',
       549:'connect_timeout',567:'reply_header',601:'reply_body',616:'complete',626:'started.elapsed()',745:'Ok((mut stream, source))',
       750:'overall.min(Instant::now() + limits.request_timeout)',790:'write_deadline'})
    checklines('directory.rs',{167:'sync_all',364:'directory_write_commit',372:'directory_readback_begin',387:'directory_readback_commit',
       390:'check_deadline',505:'directory_reuse_floor',521:'directory_write_commit',527:'directory_readback_begin',540:'directory_readback_commit',543:'check_deadline'})
    sql=d['source']['directory.rs']
    require('"journal_mode", "DELETE"' in sql and sql.count('"synchronous", "FULL"')>=2,'durability')

def main_cases(d):
    rows,frames=[],[]
    for x in d['cases']:
        label=x['label']
        group=x['group']
        uid=group+'/'+label
        tcp=x['tcp']
        selector=SELECT[tcp]
        log=x['log']
        require(sha(log)==x['normalized_sha256'] and re.fullmatch('[0-9a-f]{64}',x['log_sha256']),uid+' receipt')
        require(x['binary']==d['images'][group] and x['elapsed_ns']>0,uid+' build')
        if group!='225-desktop':
            require(x['argv']==[selector,'--exact','--nocapture','--test-threads=1']+['--ignored']*(tcp==3),uid+' args')
        else:
            a=x['selection']
            require(int(label)==a['index']==tcp+5 and a['ignored']==int(tcp==3) and a['case']==selector and a['exe_hash']==x['binary'],uid+' selection')
            require(a['sha256']==x['log_sha256'] and a['code']==x['rc'] and a['passed']==(x['rc']==0) and a['elapsed_ns']==x['elapsed_ns'],uid+' record')
        launches=log.count('running 1 test')
        results=re.findall(r'test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;',log)
        success=x['rc']==0
        require(launches==len(results)>0 and log.count('test '+selector+' ...')==launches, uid+' exact invocations')
        require(x['rc'] in (0,101) and results[-1]==(('ok','1','0','0')if success else ('FAILED','0','1','0')),uid+' terminal')
        sites=re.findall(r'panicked at [^\n]*?discovery/tests.rs:(\d+:\d+)',log)
        require(bool(sites)==(not success),uid+' terminal site')
        if group=='225-desktop':
            require(sites==re.findall(r'tests.rs:(\d+:\d+)',x['sites']),uid+' failure sites')
        markers=MARKS.findall(log)
        require(not markers or tcp==3,uid+' unexpected child')
        ex=[list(m)for m in TRACE.findall(log)]
        require(ex and ex==d['frames'][uid],uid+' archived frame table')
        seq,ok,failed=[],[],[]
        for pos,(ordinal,kind,stage,ns,b,err)in enumerate(ex,1):
            kind,b,ns=int(kind),int(b),int(ns)
            require(kind in (1,2) and int(ordinal)>0 and 0<ns<x['elapsed_ns'],uid+' exchange bounds')
            require((err=='None')==(stage=='complete'),uid+' frame result')
            seq.append((kind,b))
            if stage=='complete':
                require((kind,b) in EXPECTED[tcp],uid+' response length')
                ok.append((kind,b))
            else:
                failed.append(stage)
            frames.append(dict(id=uid,tcp=tcp,order=pos,local_ordinal=ordinal,kind=kind,stage=stage,elapsed_ns=ns,received_bytes=b,error=err))
        if success:
            require(all(v==('ok','1','0','0') for v in results) and not failed and ok==EXPECTED[tcp],uid+' successful sequence')
            require(launches==1+2*(tcp==3),uid+' child count')
            if tcp==3:
                require(markers==[('P'+s,s,k,'1')for s in '12' for k in ('connection','byte')],uid+' retained identities')
                steps=re.findall(r'phase=exchange .*? kind=(\d)|consumer pid=P\d sequence=([12]) case=(\w+)',log)
                require([a or b+k for a,b,k in steps]==[v for s in '12' for v in ('2','1',s+'connection','1',s+'byte')],uid+' process sequence')
            outcome='accepted'
        else:
            primary=sites[0].split(':')[0]
            outcome={'427':'announce','1445':'announce','509':'announce','462':'retention','1382':'child_observation','536':'cold_read','573':'connection_count'}[primary]
            require(bool(failed),uid+' failed frame')
            if outcome=='announce':
                require(seq==[(2,0)] and launches==1,uid+' before first ACK')
            if outcome=='child_observation':
                require(sites==['1382:13','1464:9']and launches==2,uid+' child error retained')
            if outcome=='connection_count':
                require(ok==EXPECTED[tcp] and 'left: 5\n right: 4' in log and len(seq)==5,uid+' completed frames but extra connection')
        rows.append(dict(id=uid,tcp=tcp,selector=selector,ignored_override=int(tcp==3),rc=x['rc'],status=outcome,sites='|'.join(sites),process_ns=x['elapsed_ns'],
                         launches=launches,identity_marks=len(markers),ack=ok.count(A),query_complete=len(ok)-ok.count(A),exchange_count=len(seq),
                         max_exchange_ns=max(int(e[3])for e in ex),binary=x['binary'],archived_log_sha256=x['log_sha256']))
    counts=c.Counter((x['tcp'],x['rc'])for x in rows)
    require(len(rows)==len({x['id'] for x in rows})==len(d['frames'])==27,'primary coverage')
    require([(counts[t,0],counts[t,101])for t in (2,3,4)]==[(3,6),(5,4),(4,5)],'per selector')
    expected={'210-rog':'000','211-ai395':'111','215-ai395':'100000','223-ai395':'111111','223-desktop':'000101','225-desktop':'111'}
    for group,verdicts in expected.items():
        actual=[v for v in rows if v['id'].startswith(group+'/')]
        require(''.join(str(int(v['rc']!=0))for v in actual)==verdicts,group+' ordered verdicts')
        require([v['tcp']for v in actual]==[2,3,4]+[4,3,2]*(len(actual)==6),group+' ordered selectors')
    require(len(frames)==83 and sum(e['stage']=='complete' for e in frames)==66,'application frame counts')
    require(c.Counter(v['status']for v in rows)==dict(accepted=12,announce=9,retention=2,child_observation=2,cold_read=1,connection_count=1),'ordered failures')
    for tcp,complete,partial in [(2,(446858,135251448),(201787644,207546792)),(3,(972684,199776345),(204351292,207944582)),(4,(1793659,149165739),(200558311,208131938))]:
        for success,bounds in [(True,complete),(False,partial)]:
            a=[v['elapsed_ns']for v in frames if v['tcp']==tcp and (v['stage']=='complete')==success]
            require((min(a),max(a))==bounds,'exchange span')
    return rows,frames

def extra(d):
    out=[]
    for origin,runs,frames in [('215',d['instrumented']['runs'],d['instrumented']['exchanges']),('223',d['more'],d['moreframes'])]:
        require(len(runs)==len(set(r['case'] for r in runs))==(12 if origin=='215' else 54),'separate cohorts')
        for v in runs:
            key=v['case']
            tcp=2 if origin=='223' else int(key[-1])
            trial=[a for a in frames if a['case']==key]
            complete=[(int(a['kind']),int(a['received_bytes'])) for a in trial if a['last_stage']=='complete']
            require(int(v['exit'])in(0,101) and trial and all(int(e['elapsed_ns'])>0 for e in trial),key)
            if not int(v['exit']):
                require(complete==EXPECTED[tcp] and len(complete)==len(trial), key+' probe completion')
            if origin=='215':
                require(v['selector']==SELECT[tcp]and len(trial)==int(v['exchanges']),key+' probe selector')
                require((v['arm']=='C')==(v['events']=='0'),key+' probe status')
                require(v['arm']in('B','C'),key+' separate binary')
            else:
                require(complete.count(A)==int(v['acks']) and len(complete)-complete.count(A)==int(v['query_ok']) and
                        sum(a['kind']=='1'for a in trial)==int(v['queries']),key+' frame counts')
            out.append(dict(origin=origin,case=key,arm=v['arm'],tcp=tcp,exit=int(v['exit']),process_ns=int(v['elapsed_ns']),
                            announces_complete=complete.count(A),queries_complete=len(complete)-complete.count(A),
                            exchanges=len(trial),log_sha256=v['log_sha256']))
    return out

def service(d):
    p=d['instrumented']
    require(p['tree']!=TREE and p['binary'] not in d['images'].values(),'observation build must be kept separate')
    out=[]
    syncs={(x['case'],x['ordinal']):x for x in d['syncs']}
    require(len(syncs)==len(d['syncs'])==22,'sync groups')
    tx={(x['case'],x['ordinal']):x for x in p['transactions'] if x['role']=='server'}
    require(len(tx)==len(p['services'])==24,'215 server ordinals')
    for n,svc in [('215',p['services']),('223',d['services'])]:
        for v in svc:
            key=v['case']
            kind=int(v['kind'].replace('Some(','').replace(')',''))
            index=(key,v['ordinal'])
            tcp=2 if n=='223' else int(key.split('#')[0][-1])
            host='ai395' if n=='215' else key.split('-')[0]
            arm='B' if n=='215' else key[-1]
            require(arm in ('B','C') and 'cold'not in key,key+' probe only')
            if n=='215':
                tr=tx[index]
                require(tr['commit_return']=='ok'and tr['commit_ns']==v['write_commit_ns'] and tr['kind']==v['kind']and tr['clock']==v['clock'],key+' transaction')
                read=tr['readback_return']=='ok'
                require(read==(v['readback']=='ok'),key+' 215 readback')
                require((tcp==3 and kind==1)==(v['client_deadline_ns']==''),key+' child clock scope')
            else:
                read=v['readback_ok']=='True'
                require(v['commit_result']=='ok' and (v['readback_began']=='True')==read,key+' 223 transaction')
                pair,=[e for e in d['moreframes']if e['case']==key and e['position']==v['ordinal']]
                require(pair['kind']==v['kind'] and pair['received_bytes']==v['client_bytes'] and
                        pair['elapsed_ns']==v['client_elapsed_ns'] and pair['last_stage']==v['client_outcome'],key+' exact exchange')
            duration=int(v['service_ns'])
            commit=int(v['write_commit_ns'])
            require(duration==int(v['service_end_ns'])-int(v['service_start_ns'])>=commit>0,key+' duration')
            require(read==(v['directory_result']=='ok')==bool(v['readback_commit_ns']),key+' readback status')
            require(v['clock']in('cas','reuse')and (kind!=2 or v['clock']=='cas'),key+' clock update')
            sync=''
            if n=='223':
                need_sync=arm=='C' and v['clock']=='cas'
                require((index in syncs)==need_sync,key+' sync pairing')
                if need_sync:
                    s=syncs.pop(index)
                    sync=sum(int(s[x])for x in ('journal_1_ns','parent_ns','journal_2_ns','main_ns'))
                    require(s['kind']==v['kind']and sync==int(s['sync_sum_ns'])<=commit==int(s['commit_ns']),key+' exact sync')
                require(int(v['client_at_commit_ns'])==int(v['client_left_signed_ns'])-int(v['before_commit_ns']),key+' client clock')
                require(int(v['commit_late_client_ns'])==max(0,commit-int(v['client_at_commit_ns'])),key+' margin')
            out.append(dict(origin=n,host=host,arm=arm,case=key,tcp=tcp,server_ordinal=v['ordinal'],kind=kind,clock=v['clock'],
                    directory_ns=duration,transaction_commit_ns=commit,over_full_200ms=int(commit>200000000),over_full_250ms=int(commit>250000000),
                    sync_four_ns=sync,readback_begin_ns=v['readback_begin_ns'],readback_commit_ns=v['readback_commit_ns'],readback_ok=int(read),
                    directory_result=v['directory_result'],final_write=v['final_write'],client_clock_present=int(bool(v['client_deadline_ns'])),
                    client_signed_ns_at_entry=v['client_left_signed_ns'],client_signed_ns_at_commit=v.get('client_at_commit_ns','')))
    require(not syncs and len(out)==74,'service counts')
    require(all(x['over_full_250ms']==x['over_full_200ms']==1-x['readback_ok'] for x in out),'observed deadline strata')
    require(sum((x['sync_four_ns'] or 0)>250000000 for x in out)==8,'synchronous subset')
    require(sum(int(x['client_signed_ns_at_commit'])<0 for x in out if x['client_signed_ns_at_commit']!='')==1,'queued after expiry')
    require(sum(bool(x['sync_four_ns'])for x in out)==22,'direct sync data')
    require(sum(1-x['client_clock_present'] for x in out)==8,'independent consumer clocks')
    require(sum(x['readback_ok']for x in out)==59,'successful readbacks')
    return out

def prior(d):
    files=d['local']
    manifest=files['SHA256SUMS']
    require(sha(manifest)=='070fb2581424698271461fea35b0ce43c9c44f6191d7876728e29da3b419c550','331 manifest')
    for f in ('proportions.csv','receipts.csv'):
        require(sha(files[f])+'  '+f in manifest,'331 input')
    rows=list(csv.DictReader(io.StringIO(files['receipts.csv'])))
    require(len(rows)==25 and sum(int(v['original_relevant_sql']) for v in rows)==95 and
            sum(int(v['candidate_relevant_sql']) for v in rows)==93,'331 query counts')
    for v in rows:
        require(v['original'].split('T')[-1]==v['candidate'].split('T')[-1]=='MP','331 independent readback')
        if v['original']!=v['candidate']:
            require(v['original']=='MPKCPMTMP'and v['candidate']=='MECPMTMP'and v['changed']=='2','331 work saved')
    x,=[x for x in csv.DictReader(io.StringIO(files['proportions.csv']))if x['version']=='candidate'and x['position']=='all'and x['group']=='first']
    require(int(x['events'])==2 and int(x['overall'])==11896668 and int(x['before_clock'])==277145,'324 timing scope')
    for field in ('commit','before_clock','readback'):
        require(format(100*int(x[field])/int(x['overall']),'.5f')==x[field+'_pct'],'324 subtotal')
    return x

def render(d):
    inputs(d)
    primary,frames=main_cases(d)
    aux=extra(d)
    measured=service(d)
    prior(d)
    return {'native.csv':csvfile(primary),'frames.csv':csvfile(frames),'additional.csv':csvfile(aux),'transactions.csv':csvfile(measured)}

def main():
    d=load()
    for name,text in render(d).items():
        require((ROOT/name).read_bytes()==text.encode(),name)
    print('OK 27 native runs / 83 exchanges, 66 separate controls, 74 server operations / 22 sync groups, 25 local SQL comparisons.')
    print('TCP-2 3/9, TCP-3 5/9, TCP-4 4/9. Full-feature 225 0/3. B06 open.')
if __name__=='__main__':
    main()
