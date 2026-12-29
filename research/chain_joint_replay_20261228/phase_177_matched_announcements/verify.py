"""Recompute announcement times and source identities without launching any native test."""
import argparse
import base64
import csv
import hashlib
import io
import json
import lzma
import re
import runpy
import statistics
import zlib
from pathlib import Path

D=Path(__file__).resolve().parent
def need(cond,label):
    if not cond:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def valid(h):
    return isinstance(h,str) and re.fullmatch('[0-9a-f]{64}',h)


def oid(kind,data):
    return hashlib.sha1(kind.encode()+b' '+str(len(data)).encode()+b'\0'+data).hexdigest()


def tree(idx):
    root={}
    for p,(mode,h,count) in idx.items():
        *prefix,name=p.encode().split(b'/')
        d=root
        for part in prefix:
            d=d.setdefault(part,{})
        need(name and name not in d and mode in ('100644','100755','120000','40000') and count>0,'tree entry')
        d[name]=mode,h

    def walk(d):
        blocks=[]
        for key,item in d.items():
            mode,h=('40000',walk(item)) if isinstance(item,dict) else item
            blocks.append((key+(b'/'if mode=='40000'else b''),mode.encode()+b' '+key+b'\0'+bytes.fromhex(h)))
        return oid('tree',b''.join(data for _,data in sorted(blocks)))

    return walk(root)


P='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
TESTS=P+'tests.rs'
DIR=P+'directory.rs'
NAMES=['cell::discovery::tests::'+v for v in ['discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets',
       'provider_identity_survives_budget_refusal_and_consumer_process_restart',
       'first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts']]
FILES={'175':'first175.zb64','177':'raw177.zb64','179':'probe179.zb64'}
DIGEST={'175':'c8ec90fd9fb614ed5a2de38ea012f429b29864619759c7d473adb6fa8294f0c6',
        '177':'8872aec69e228570161e64798f56fdc54bf4d7f17662b7cb586fbad15ab68be0',
        '179':'7193fdf0cc39b4b1e047a79bde01faff3d703d9e21726dfb20da98c9c1bacbb5'}
ROOTS={'A':'573c14646c086c0c1eae169bc01ffb5ffc0a5ff0','B':'a33c905179b7f69674c39ac8b190e3a8de8eb586',
       'a':'fe78d75c76ea1f0d43976977294582ea1b4041e1','b':'f49cc68241d56bdd9b255f642f55b9728ae5430a'}
SCHEDULE=['ABba','BaAb','abBA','bAaB']
DESKTOP=[0,1,2,2,1,0]
TRACE_FIELDS=['header_ns','commit_ns','readback_ns','before_commit_ns','directory_ns']
OPTIONS='TRNM_TRACE_DISCOVERY_BUDGET'


def binding(data,receipts):
    idx=dict(data['index'])
    raw=data['raw']
    paired=receipts['paired']
    prior=receipts['controllers']
    need(data['baseline']==['b701c4de3fa7dc8965cab0d75e7b7cb244954305',ROOTS['A']] and
         sum(x[2]for x in idx.values())==41916,'174 baseline')
    for name,body in raw.items():
        if name not in ('candidate','traced'):
            need(idx[name]==['100644',oid('blob',body.encode()),1],name)
    need(sha(data['trace_patch'].encode())=='b97776cc9bf4622a7fc9e0875bfdbbaaa02e423149215b5a22442dec9eb9cbee','probe patch')
    for arm in ROOTS:
        copy=dict(idx)
        if arm.upper()=='B':
            copy[DIR]=['100644',oid('blob',raw['candidate'].encode()),1]
        if arm.islower():
            copy[TESTS]=['100644',oid('blob',raw['traced'].encode()),1]
            need(paired['trace'][arm.upper()]==[ROOTS[arm],copy[TESTS][1]],'trace source')
        need(tree(copy)==ROOTS[arm],'arm tree '+arm)
    need(paired['roots']==[ROOTS['A']]+[ROOTS['a']]*4+[ROOTS['B']]+[ROOTS['b']]*4,'observed trees')
    need(len(paired['gates'])==8 and all(a==0 and valid(h)for a,n,h in paired['gates'].values()),'observed build')
    for arm in 'AB':
        ready=paired['ready'][arm]
        need(prior[arm]['tree']==ROOTS[arm] and prior[arm]['roster']==ready['roster'],'program origin')
        need(prior[arm]['size']==ready['size']==1000+int(arm=='B'),'roster size')
        need(paired['programs'][arm]==prior[arm]['sha256'] and paired['programs'][arm.lower()]==ready['sha256'],'program digest')
    need(len(set(paired['programs'].values()))==4,'physical programs')
    need(prior['179']['tree']=='1b238743f323e942efd8ca43aaff8b363bc6d69d' and
         prior['179']['sha256']=='e00347b139a9189ffac723b76e90c7bc3d9efb953d5d6942115dc492cfcebb0c','older executable')
    need(receipts['desktop']['manifest164']=='d6635b898b0508edbede86e4a194e5f56a25e6a915b0d4de4f4903c4a770e859','prior package')
    need([r['selector'] for r in receipts['desktop']['reference']]==NAMES,'same selectors')
    need(paired['schedule']==SCHEDULE and all(sorted(r.index(k)for r in SCHEDULE)==[0,1,2,3]for k in ROOTS),'balanced positions')
    need("case=names[(row+i)%3]" in paired['controls'] and
         "if key.islower():os.environ['TRNM_TRACE_DISCOVERY_BUDGET']='1'" in paired['controls'] and
         "else:os.environ.pop('TRNM_TRACE_DISCOVERY_BUDGET',None)" in paired['controls'],'arm control')
    need("trace=i in (0,5)" in receipts['desktop']['controls'] and
         "for i,code in enumerate((14,15,16,16,15,14)):" in receipts['desktop']['controls'],'desktop scope')
    need(raw[TESTS].count('mark("fixture_announce"')==0 and raw['traced'].count('mark("fixture_announce"')==2 and
         'if endpoint == unavailable { 1 } else { 2 }' in raw['traced'] and
         'mark("fixture_announce", None, sequence)' in raw['traced'],'fixture scope')
    need(raw[TESTS].index('let directory = Arc::new(CellProviderDirectoryV1::open(path, context()).unwrap());') <
         raw[TESTS].index('token.install("server", Some(0))'),'startup coverage')
    need('prepare_publication(&readback)?;' in raw['candidate'] and 'prepare_publication(' not in raw[DIR],'candidate')
    for d in [raw['candidate'],raw[DIR]]:
        need(d.index('"directory_write_commit"')<d.index('"directory_readback_begin"')<d.index('"directory_readback_commit"'),'readback scope')
    t=raw[P+'transport.rs']
    x=t[t.index('pub(super) fn exchange('):]
    need(x.index('timing_probe::request(')<x.index('let started = Instant::now();')<x.index('"client_reply_header"')
         <x.index('timing_probe::finish(')<x.index('started.elapsed().as_nanos()'),'client timer scope')
    need('origin: self.origin' in raw[P+'timing_probe.rs'] and 'at.saturating_duration_since(self.origin)' in raw[P+'timing_probe.rs'],'clock')
    need('request_timeout: Duration::from_millis(200)' in raw[TESTS] and 'request_timeout: Duration::from_millis(250)' in raw[TESTS]
         and 'overall_timeout: Duration::from_secs(10)' in raw[TESTS],'deadlines')


def unpack(tag,archive,seal):
    need(sha(archive)==DIGEST[tag],'original archive')
    body=zlib.decompress(base64.b64decode(archive.strip(),validate=True))
    j=json.loads(body)
    need(sha(j['attempts'].encode())==j['sha'],'attempts')
    rows=[json.loads(l)for l in j['attempts'].splitlines()]
    n={'175':13,'177':48,'179':6}[tag]
    need(len(rows)==len(j['logs'])==len(set(r['file']for r in rows))==n,'call count')
    expected=(f'seal {sha(archive)} {len(archive)} {sha(body)} {len(body)}' if tag=='177'
              else f'length {n}\nsealed {len(archive)} {sha(archive)} {len(body)} {sha(body)}')
    need(seal==expected,'capture identity')
    for r in rows:
        output=j['logs'][r['file']].encode()
        need(r['bytes']==len(output) and r['output_sha256']==sha(output) and r['label']+'.log'==r['file'],'raw output')
    return rows,j['logs']


def invocation(r,output,meta,name,exe,code):
    need([r['label'],r['rc'],r['bytes'],r['output_sha256']]==[meta['label'],meta['exit'],meta['size'],meta['sha256']],'controller')
    flags=['--exact','--nocapture','--test-threads=1']+(['--ignored'] if name==NAMES[1] else [])
    need(r['argv']==[name,*flags] and r['sha256']==exe and r['rc']==code,'exact call')
    need('test '+name+' ...' in output,'native selector')
    results=re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;',output)
    expected=3 if name==NAMES[1] and code==0 else 1
    need(len(results)==expected and all(x==(('ok','1','0','0')if not code else ('FAILED','0','1','0'))for x in results),'outer result')
    if expected==3:
        kids=re.findall(r'consumer pid=(\d+) sequence=(\d+) case=(\w+) retained=1',output)
        need(sorted((s,k) for _,s,k in kids)==[(s,k) for s in ('1','2')for k in ('byte','connection')]
             and len(set(pid for pid,s,k in kids))==2,'child activity')


def exchanges(output):
    items=re.findall(r'cell_discovery phase=exchange ordinal=(\d+) kind=2 last_stage=(\w+) elapsed_ns=(\d+) received_bytes=(\d+) failure=(.+)$',output,re.M)
    return [dict(local=int(local),last_stage=stage,exchange_ns=int(duration),response_bytes=int(size),error=err)
            for local,stage,duration,size,err in items]


def fields(line):
    return dict(s.split('=',1) for s in line.split()[1:])


def optional(value):
    return None if value=='None' else int(value.removeprefix('Some(').removesuffix(')'))


def captures(output,panicking=False):
    groups=[]
    for line in output.splitlines():
        if line.startswith('cell_rendezvous_timing '):
            need(line=='cell_rendezvous_timing schema=2 threads=2 excess_threads=0','capture header')
            groups.append({})
        elif line.startswith('cell_rendezvous_timing_buffer '):
            item=fields(line)
            role=item['role']
            need(role in ('server','caller') and role not in groups[-1] and item['capacity']=='512' and item['overflow']=='0','capture buffers')
            need(item['panicking']==str(panicking and role=='caller').lower(),'panic record')
            events=[]
            groups[-1][role]=(int(item['used']),events)
        elif line.startswith('cell_rendezvous_timing_event '):
            e=fields(line)
            need(e['role']==role and e['sequence']==str(len(events)),'role sequence')
            for k in ('at_ns','ordinal','sequence','value'):
                e[k]=int(e[k])
            for k in ('deadline_ns','remaining_ns','service','kind'):
                e[k]=optional(e[k])
            d=e['deadline_ns']
            need(e['remaining_ns']==(max(0,d-e['at_ns']) if d is not None else None) and
                 e['expired']==str(d is not None and e['at_ns']>=d).lower(),'clock arithmetic')
            events.append(e)
    for g in groups:
        need(set(g)=={'caller','server'} and all(used==len(events)for used,events in g.values()),'complete capture')
    need(bool(groups)==('cell_rendezvous_timing' in output),'capture boundaries')
    return [{k:v[1]for k,v in g.items()}for g in groups]


def single(events,stage,outcome):
    hits=[e for e in events if e['stage']==stage and e['outcome']==outcome]
    need(len(hits)==1,stage+' '+outcome)
    return hits[0]


def interval(events,stage,outcome='ok'):
    start=single(events,stage,'begin')
    end=single(events,stage,outcome)
    need(start['sequence']<end['sequence'] and start['at_ns']<=end['at_ns'],stage+' interval')
    return start['at_ns'],end['at_ns']


def overlap(x,y):
    return max(0,min(x[1],y[1])-max(x[0],y[0]))


def trace_budgets(block,occurrence,marker,failed=False):
    caller,server=block['caller'],block['server']
    starts=[e['sequence']for e in caller if e['stage']=='request_deadline' and e['kind']==2]
    start=starts[occurrence]
    end=next(e['sequence']for e in caller[start:] if e['stage']=='client_exchange')
    c=caller[start:end+1]
    need(all(e['ordinal']==1 and e['kind']==2 and e['service'] is None for e in c),'caller announcement')
    fixtures=[e for e in caller if e['stage']=='fixture_announce']
    if marker is None:
        need(not fixtures,'unmarked budget case')
        mark_fields={}
    else:
        item=caller[start-1]
        need(item['stage']=='fixture_announce' and item['value']==marker and item['outcome']=='observed','fixture position')
        mark_fields=dict(fixture_value=marker,fixture_at=item['at_ns'],fixture_sequence=item['sequence'],
                         fixture_ordinal=item['ordinal'],fixture_to_deadline_ns=c[0]['at_ns']-item['at_ns'])
    anchors=[e for e in server if e['kind']==2 and e['stage']=='server_directory_accept' and e['outcome']=='begin']
    need(len(anchors)==len(starts)==max(1,len(fixtures)),'role cardinality')
    ordinal=anchors[occurrence]['ordinal']
    s=[e for e in server if e['ordinal']==ordinal]
    need(ordinal==occurrence+1 and all(e['service']==0 for e in s),'server sequence')
    need(single(s,'server_body_read','ok')['kind']==2 and single(s,'server_header_read','begin')['kind'] is None,'kind established after header')
    c_dead=c[0]['deadline_ns']
    s_dead=single(s,'request_deadline','fixed')['deadline_ns']
    ce='io' if failed else 'ok'
    se='absolute_deadline' if failed else 'ok'
    hdr=interval(c,'client_reply_header',ce)
    final=single(c,'client_exchange',ce)
    request=interval(s,'server_header_read')
    op=interval(s,'server_directory_accept',se)
    commit=interval(s,'directory_write_commit')
    writer=interval(s,'server_final_write',ce)
    ready=single(s,'server_frame_ready','observed')
    idle=(single(s,'last_idle_start','observed')['at_ns'],single(s,'last_idle_end','observed')['at_ns'])
    accepted=single(s,'accept_after_deadline','observed')['at_ns']
    need(0<c_dead-c[0]['at_ns']<=200000000 and 0<s_dead-single(s,'request_deadline','fixed')['at_ns']<=250000000,'timing windows')
    need(commit[0]>=op[0] and op[1]>=commit[1] and ready['value']==(9 if failed else 41),'commit order and frame')
    values=dict(caller_seq_begin=start,caller_seq_end=end,caller_deadline_at=c_dead,caller_fixed_at=c[0]['at_ns'],
                caller_end_at=final['at_ns'],caller_remaining_ns=final['remaining_ns'],server_service=0,
                server_ordinal=ordinal,server_seq_first=s[0]['sequence'],server_seq_last=s[-1]['sequence'],
                server_deadline_at=s_dead,last_idle_ns=idle[1]-idle[0],accept_observed_at=accepted,
                header_start_at=hdr[0],header_end_at=hdr[1],header_ns=hdr[1]-hdr[0],
                request_header_ns=request[1]-request[0],directory_start_at=op[0],directory_end_at=op[1],
                directory_ns=op[1]-op[0],before_commit_ns=commit[0]-op[0],commit_start_at=commit[0],
                commit_end_at=commit[1],commit_ns=commit[1]-commit[0],commit_minus_caller_limit_ns=commit[1]-c_dead,
                commit_minus_server_limit_ns=commit[1]-s_dead,header_commit_overlap_ns=overlap(hdr,commit),
                header_idle_overlap_ns=overlap(hdr,idle),commit_after_header_ns=commit[1]-hdr[1],
                frame_bytes=ready['value'],final_write_ns=writer[1]-writer[0],final_write_result=ce,**mark_fields)
    if failed:
        need(all('readback' not in e['stage'] for e in s) and commit[0]<min(c_dead,s_dead,hdr[1]) and
             commit[1]>max(c_dead,s_dead,hdr[1]),'late commit without readback')
        need(final['io_kind']=='Some(WouldBlock)' and final['os_error']=='Some(11)' and
             single(s,'server_final_write','io')['io_kind']=='Some(TimedOut)','failed write')
        values.update(readback_ns=None,readback_commit_ns=None)
    else:
        rb=interval(s,'directory_readback_begin')
        rc=interval(s,'directory_readback_commit')
        need(commit[1]<=rb[0]<=rb[1]<=rc[0]<=rc[1]<=op[1]<=s_dead and final['at_ns']<=c_dead,'readback')
        values.update(readback_start_at=rb[0],readback_end_at=rc[1],readback_ns=rc[1]-rb[0],
                      readback_begin_ns=rb[1]-rb[0],readback_body_ns=rc[0]-rb[1],readback_commit_ns=rc[1]-rc[0],
                      commit_to_readback_ns=rb[0]-commit[1])
    return values


def success_path(output,path,trace):
    observations=exchanges(output)
    need(len(observations)==(1 if path==0 else 2) and all(x['local']==1 and x['last_stage']=='complete'
         and x['response_bytes']==41 and x['error']=='None' for x in observations),'complete exchanges')
    groups=captures(output)
    need(len(groups)==((2 if path==1 else 1)if trace else 0),'capture count')
    for i,x in enumerate(observations):
        x.update(announcement=i+1,path=path,source_phase=[['before_budget'],['sequence_1','sequence_2'],
                 ['unavailable','provider']][path][i])
        if trace:
            group=i if path==1 else 0
            occurrence=i if path==2 else 0
            marker=i+1 if path else None
            x.update(capture=group,**trace_budgets(groups[group],occurrence,marker))
    return observations


def failure(output,path,traced):
    x=exchanges(output)
    need(len(x)==1 and x[0]['last_stage']=='reply_header' and x[0]['response_bytes']==0 and
         x[0]['error']=='Some(("io", Some(WouldBlock), Some(11)))' and x[0]['exchange_ns']>=200000000,'reader timeout')
    out=x[0]
    line=[427,1445,509][path]
    need('discovery/tests.rs:'+str(line)+':' in output,'fixture failure')
    out.update(path=path,source_line=line,observed_loop_value=None)
    groups=captures(output,True)
    need(len(groups)==int(traced),'failed probes')
    if traced:
        out.update(capture=0,**trace_budgets(groups[0],0,None,True))
    return out


def paired(meta,rows,logs):
    design=[(k,r,(r+i)%3,i,p) for r,order in enumerate(SCHEDULE) for i in range(3) for p,k in enumerate(order)]
    observations=[]
    for r,info,(k,row,path,block,position) in zip(rows,meta['calls'],design,strict=True):
        need(r['label']==f'{k}-{row}-{path}','schedule')
        output=logs[r['file']]
        invocation(r,output,info,NAMES[path],meta['programs'][k],0)
        need(r['binary']==('program-'+k if k.isupper()else meta['ready'][k.upper()]['binary']),'test executable')
        observed=success_path(output,path,k.islower())
        for d in observed:
            observations.append(dict(label=r['label'],arm=k,round=row,path_block=block,slot=position,
                 trace=int(k.islower()),invocation_ns=r['elapsed_ns'],**d))
    need(meta['wrapper_exit']==0 and meta['counts']=={k:[0]*12 for k in ROOTS},'codes')
    need(len(observations)==80 and sum('commit_ns' in x for x in observations)==40,'split')
    return observations


def post(receipts,rows,logs):
    meta=receipts['desktop']
    out=[]
    for i,(r,info,path) in enumerate(zip(rows,meta['calls'],DESKTOP,strict=True)):
        traced=i in (0,5)
        need(r['label']=='probe-test-'+str(i),'order')
        output=logs[r['file']]
        invocation(r,output,info,NAMES[path],receipts['controllers']['179']['sha256'],101)
        out.append(dict(index=i,label=r['label'],prior_index=path+14,trace=int(traced),invocation_ns=r['elapsed_ns'],
                        **failure(output,path,traced)))
    need(meta['wrapper_exit']==0 and meta['terminal']==101 and meta['codes']==[101]*6,'post results')
    return out


def prior(receipts,rows,logs):
    rec=receipts['controllers']['B']
    need(all(r['sha256']==rec['sha256'] for r in rows) and [r['rc'] for r in rows]==rec['codes'] and
         [i for i,r in enumerate(rows) if r['rc']]==[12] and rec['terminal']==101,'175 original')
    last=rows[12]
    need(last['argv'][0]==NAMES[2],'175 case')
    return dict(total=13,passed=12,index=12,**failure(logs[last['file']],2,False))


def stats(values):
    return dict(n=len(values),minimum=min(values),median=statistics.median(values),maximum=max(values))


def compare(obs,left,right):
    def keyed(k):
        return {(x['round'],x['path'],x['announcement']):x for x in obs if x['arm']==k}
    a,b=keyed(left),keyed(right)
    need(len(a)==20 and set(a)==set(b),'pairing')
    metrics=['exchange_ns']+(TRACE_FIELDS if left.islower() else [])
    cases=[]
    for key in sorted(a):
        r,path,ann=key
        x,y=a[key],b[key]
        need(x['path_block']==y['path_block'] and x['slot']!=y['slot'] and x['source_phase']==y['source_phase'],'paired paths')
        row=dict(contrast=right+'-'+left,round=r,path=path,announcement=ann,source_phase=x['source_phase'],
                 first_arm=left if x['slot']<y['slot'] else right,left_label=x['label'],right_label=y['label'],
                 left_slot=x['slot'],right_slot=y['slot'])
        for name in metrics:
            row[name]=y[name]-x[name]
        cases.append(row)
    def deltas(group):
        return {k:dict(**stats([x[k]for x in group]),negative=sum(x[k]<0 for x in group),zero=sum(x[k]==0 for x in group))
                 for k in metrics}
    def levels(field):
        return {str(v):deltas([x for x in cases if x[field]==v])for v in sorted({x[field]for x in cases})}
    return cases, dict(overall=deltas(cases),by_path=levels('path'),by_phase=levels('source_phase'),
                       by_round=levels('round'),by_order=levels('first_arm'))


def performance(obs):
    arms={}
    for k in ROOTS:
        group=[x for x in obs if x['arm']==k]
        fields=['exchange_ns']+(TRACE_FIELDS+['request_header_ns','readback_commit_ns','header_commit_overlap_ns',
                   'header_idle_overlap_ns','fixture_to_deadline_ns'] if k.islower() else [])
        def describe(rows):
            return {n:stats([x[n] for x in rows if n in x]) for n in fields if any(n in x for x in rows)}
        need(len(group)==20 and all(sum(x['slot']==p for x in group)==5 for p in range(4)),'slot coverage')
        arms[k]=dict(overall=describe(group),path={str(p):describe([x for x in group if x['path']==p])for p in range(3)},
                     slot={str(p):describe([x for x in group if x['slot']==p])for p in range(4)},
                     phase={p:describe([x for x in group if x['source_phase']==p])for p in sorted(set(x['source_phase'] for x in group))})
    return arms


def table(rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    text=io.StringIO()
    w=csv.DictWriter(text,fieldnames=fields,lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return text.getvalue()


def assess(data,receipts,archives):
    binding(data,receipts)
    batches={k:unpack(k,archives[k],receipts['seals'][k]) for k in FILES}
    old=prior(receipts,*batches['175'])
    obs=paired(receipts['paired'],*batches['177'])
    desktop=post(receipts,*batches['179'])
    native,raw=compare(obs,'A','B')
    trace,instrumented=compare(obs,'a','b')
    counts=dict(outer_invocations=len(batches['177'][0]),
               actual_restart_children=sum(t.count('test result: ok. 1 passed;')-1 for t in batches['177'][1].values()),
               announcements=len(obs),native_announcements=sum(not x['trace'] for x in obs),
               instrumented_announcements=sum(x['trace'] for x in obs),fixture_marks=sum('fixture_value' in x for x in obs),
               active_captures=sum(len(captures(output))for output in batches['177'][1].values()),
               trace_events=sum(t.count('cell_rendezvous_timing_event ')for t in batches['177'][1].values()))
    need(counts['active_captures']==32 and counts['fixture_marks']==32,'capture coverage')
    results=dict(production_activation=False,prior175=old,run177=dict(counts=counts,arms=performance(obs),
                 native_B_minus_A=raw,instrumented_b_minus_a=instrumented),
                 run179=dict(invocations=6,passed=0,observations=desktop,server_timed=sum('commit_ns' in x for x in desktop)))
    return {'timings177.csv':table(obs),'pairs177.csv':table(native+trace),'timings179.csv':table(desktop),
            'results.json':json.dumps(results,ensure_ascii=False,indent=1,sort_keys=True)+'\n'}


def load():
    expected={*FILES.values(),'capture.py','verify.py','tests.py','README.md','receipts.json','inputs.xz64',
              'timings177.csv','pairs177.csv','timings179.csv','results.json'}
    seen=set()
    for line in (D/'SHA256SUMS').read_text().splitlines():
        h,name=line.split('  ')
        need(name in expected and name not in seen and valid(h),'manifest')
        seen.add(name)
        p=D/name
        need(not p.is_symlink() and sha(p.read_bytes())==h,name)
    need(expected==seen,'all records')
    src=json.loads(lzma.decompress(base64.b64decode((D/'inputs.xz64').read_bytes().strip(),validate=True)))
    return src,json.loads((D/'receipts.json').read_bytes()),{k:(D/name).read_bytes() for k,name in FILES.items()}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--stage',type=Path)
    args=p.parse_args()
    pack=load()
    out=assess(*pack)
    need(all((D/f).read_text()==s for f,s in out.items()),'computed files')
    if args.stage:
        need(runpy.run_path(str(D/'capture.py'))['capture'](args.stage.resolve())==pack,'fresh recapture')
    print('PASS records. Native test results 175 12/13, 177 48/48, 179 0/6.')


if __name__=='__main__':
    main()
