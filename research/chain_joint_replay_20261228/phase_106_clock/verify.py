"""Recompute the positive observations, registration and event windows from the two process logs."""
from pathlib import Path
import sys,hashlib,json,re,argparse,io,csv
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from clock_math import *
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name):return (D/name).read_bytes()
def js(name):return json.loads(read(name))
def encode(o):return json.dumps(o,sort_keys=True,separators=(',',':')).encode()
def pin(name,h):need(sha(read(name))==h,name)
SEL='store::growth::tests::confirmation::growth_receiver_observes_confirmation_across_retarget_and_reopen'
def inputs():
    s=js('source.json');q=js('qualification.json')
    pin('qualification.json','31f8d97b2f22efa969b597b175fb09e620b3d8dd0a041ce92868b5945b3fff90')
    pin('ranges.json','4c7d2431d375853460364697a0a98d6f7bf4f68892e5e6376895296efb62b674')
    pin('selector.rs',s['excerpt']);pin('collect.py',s['collector'])
    pin('earlier.json','59f9b045d8e28f3efe88d233173f08de8d6a59c1b0a7ade0e4956b15300a5e94')
    run=js('earlier.json');base=run['chain']
    need(base['tree']==s['parent'] and base['after']==s['base'],'public input receipt')
    need(run['state']=='succeeded'and run['exit']==0 and run['trees']==[s['parent'],s['staged'],s['staged']] and s['cargo_test_log']==run['normal']['sha256'] and run['normal']['exit']==0,'prior build provenance')
    need(s['program']=='a02498cc006a96eb38095ae3636b1bad3b2f3004b7722859f3accb66eed07fac'and s['selector']==SEL,'specific Linux test')
    need(s['registry']['sha256']==sha(read('qualification.json')) and s['case']['blob']=='db89806c1ab38a40ce4910f1ddfabc20c79597a7','registry and selector source')
    need(len(s['registered'])==23 and {k:e['sha256']for k,e in s['registered'].items()}==q['source_sha256'],'registered input checksums')
    need(q['qualification']=='HOLD_NO_GO' and not q['production_activation'] and not q['security_probability_calibrated'],'qualification closed to production')
    unknown=[v for g in q['unknown_parameters'].values()for v in g.values()]
    need(len(unknown)==18 and all(a is None for a in unknown),'all unknown')
    need(len(q['obligations'])==13 and all(z['status']=='open'for z in q['obligations'].values()),'open obligations')
    src=read('selector.rs').decode();i=-1
    for key in ['let origin = Instant::now()', 'let lo = origin.elapsed()', 'let wall = SystemTime::now()', 'let hi = origin.elapsed()',
        'let before_activation = stamp()', 'receiver.activate_observed(id, now)', 'let active = stamp()','node.confirmation(member, included, now)',
        'let view = query(&receiver)','let start = stamp()', 'drop(receiver)', 'receiver = open()', 'let reopened = stamp()',
        'receiver.check_observed_history(id, now)', 'assert_eq!(query(&receiver), view)', 'Some([start, reopened, stamp()])']:
        i=src.index(key,i+1)
    corpus={}
    for path,ranges in js('ranges.json').items():
        full='trillionnium/crates/trnm-pon-node/src/'+path
        need(full in s['registered'],'registered excerpt')
        corpus[path]={n:line for lo,hi,lines in ranges for n,line in zip(range(lo,hi+1),lines,strict=True)}
    for path,n,key in [('store/growth.rs',258,'settings, false, 1'),('store.rs',2306,'node.growth_cold_open(!observation_only)'),
       ('store.rs',6888,'self.check_observed_history_with_progress(tip, observed_now'),('store.rs',6909,'growth_confirmations_with_progress(queries, observed_now'),
       ('store/growth/recovery.rs',781,'self.check_growth_header(&packet, u64::MAX)'),('store/growth/recovery.rs',838,'self.growth_recover()'),
       ('store/growth/confirmation.rs',27,'observed_now as u128'),('store/growth/confirmation.rs',204,'observed_now,'),
       ('store/growth/confirmation.rs',214,'(tip, generation)')]:
        need(key in corpus[path][n],path+str(n))
    return s,q
def payload(log):
    tag=b'PON_LOCAL_RECEIVER_CLOCK '
    need(log.count(tag)==1,'one sample')
    return json.loads(log.split(tag)[1].splitlines()[0])
def project(obj):
    records=[{**{k:v for k,v in row.items()if k not in ('marks','reopen')},'reopen':row['reopen']is not None}for row in obj['observed']]
    return encode({**obj,'observed':records})
def native(tag,s):
    record=js(tag+'.json');raw=read(tag+'.log')
    need(len(raw)==record['bytes']and sha(raw)==record['sha256'] and record['exit']==0,'test output')
    need(record['args']==['--exact',SEL,'--nocapture','--test-threads=1']and record['program']==s['program'],'selection')
    need(record['clock_names']==['CLOCK_MONOTONIC','CLOCK_REALTIME','CLOCK_MONOTONIC'],'host stamps')
    need(('test '+SEL+' ... ').encode()in raw and raw.count(b'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1607 filtered out;')==1,'test return')
    obj=payload(raw);rows=obj['observed'];need(len(rows)==55 and obj['first']==52 and obj['schema']=='growth-local-receiver-clock-v1','fixture')
    marks=[];calls=[]
    for h,r in enumerate(rows,1):
        m=r['marks'];reopen=r['reopen'];view=r['view'];sec=r['now']
        need(h==r['height']and len(m)==5 and (h==1 or rows[h-2]['tip']==r['parent']),'contiguous sample')
        need((h in (15,16,31,32,37,48,55))==(reopen is not None),'reopen cuts')
        marks.extend(m);marks.extend(reopen or [])
        def call(kind,a,b,protocol):
            need(a[2]<=b[0],'enclosed call')
            calls.append(dict(run=tag,kind=kind,height=h,protocol_second=protocol,local_ns=[a[2],b[0]]))
        call('activation',m[3],m[4],sec)
        if h<31:need(view is None,'no query before inclusion')
        else:
            need(view['observed_now']==sec and view['observed_height']==view['active_generation']==h and view['depth']==h-31,'confirmation context')
            need(view['transaction']==obj['transaction'] and view['included_block']==rows[30]['tip'] and view['observed_tip']==r['tip'],'one payment')
            need(view['confirmed']==(h>=52)and not any(view[k]for k in ('execution_authority','finalized','reorged')),'local only')
            call('initial_query',m[4],reopen[0]if reopen else rows[h]['marks'][0],sec)
        if reopen:
            need(len(reopen)==3,'reopen marks')
            call('drop_open',reopen[0],reopen[1],None)
            if h>=31:call('post_open_query',reopen[1],reopen[2],sec)
    need(len(marks)==296 and len(calls)==92,'calls')
    need(all(a['local_ns'][1]<=b['local_ns'][0]for a,b in zip(calls,calls[1:])),'no overlapping envelopes')
    return record,marks,calls,project(obj)
def compute():
    s,q=inputs()
    runs=[native(tag,s)for tag in ('first','second')]
    a,b=runs[0][0],runs[1][0]
    need(a['parent']==b['parent']and len({a['pid'],b['pid'],a['parent']})==3,'separate processes in one supervisor')
    need(a['trace'][-1][2]<b['trace'][0][0]and a['trace'][-1][1]<b['trace'][0][1],'serial processes')
    business=runs[0][3]
    need(business==runs[1][3] and sha(business)==js('earlier.json')['legacy_business'],'three separate business projections match')
    regs=[register(meta['trace'],marks)for meta,marks,_,_ in runs]
    need(all(regs),'clock-order feasibility')
    common=joint([x[0]['trace']for x in runs],regs)
    rows=[];reports=[]
    for (meta,marks,calls,_),reg in zip(runs,regs):
        rates={k:clock_rate([e for e in calls if e['kind']==k])for k in ['activation','initial_query','post_open_query']}
        need(not rates['activation']['feasible'],'no nonnegative affine floor for these activation windows')
        for e in calls:
            a,b=e['local_ns']
            row=[e['run'],e['kind'],e['height'],e['protocol_second'],a,b]
            for key in ('lifetime_ns','ordered_ns','unit_ns'):
                lo,hi=reg[key];row.extend([lo+a,hi+b])
            rows.append(row)
        labels=('activation','initial_query','drop_open','post_open_query')
        counts={kind:sum(e['kind']==kind for e in calls)for kind in labels}
        need(list(counts.values())==[55,25,7,5],'event coverage')
        reports.append(dict(run=meta['tag'],parent_samples=len(meta['trace']),child_samples=len(marks),envelopes=counts,
              origin_registration=reg,protocol_rate_model=rates,first_locally_confirmed_height=52,first_confirmed_with_reopen=55))
    buf=io.StringIO();w=csv.writer(buf,lineterminator='\n')
    w.writerow(['process','stage','height','explicit_second','relative_start_ns','relative_end_ns','lifecycle_lower_ns','lifecycle_upper_ns',
        'wall_order_lower_ns','wall_order_upper_ns','conditional_constant_lower_ns','conditional_constant_upper_ns'])
    w.writerows(rows);table=buf.getvalue().encode()
    names=['originals.py','earlier.json','collect.py','slices.py','clock_math.py','verify.py','source.json','ranges.json','qualification.json','selector.rs','first.log','second.log','first.json','second.json']
    result=dict(inputs={k:sha(read(k))for k in names},registered_matches=23,unknown=18,open=13,production_activation=False,qualification=q['qualification'],
       clocks=q['unknown_parameters']['clocks'],runs=reports,common=common,business_projection=sha(business),table_sha256=sha(table),rows=len(rows))
    return (json.dumps(result,sort_keys=True,indent=1)+'\n').encode(),table
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--write',action='store_true');p.add_argument('--originals',action='store_true');a=p.parse_args()
    if a.originals:
        from originals import extract
        need(extract()==js('earlier.json'),'saved projection')
    data,table=compute()
    for name,b in [('verified.json',data),('windows.csv',table)]:
        if a.write:(D/name).write_bytes(b)
        need(b==read(name),'retained '+name)
    print('PASS',sha(data),sha(table))
