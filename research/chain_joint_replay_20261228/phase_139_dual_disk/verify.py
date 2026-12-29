"""Offline replay of the retained-shard-plan experiments. Never starts a worker."""
import argparse
import base64
import collections
import hashlib
import json
from pathlib import Path
import re
import statistics
import zlib

ROOT=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
COMMIT='2a93405a6bc565c8281553794884b08b42e735e8'
LOCK='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
FILE='19762e61dc440ee151362120fc770d40a52e9e9118b8c2661b42e53ee2fbe832'
PIN='ce5c0fd53ff122fa7fad6a684012ee3c024e85b4d00bf5393e2a9bc44d3fdde0'
SEED='6a7344dcdcaa7292da5751f26eac5b7ede4df695673421f77703952a62d480c0'
BUDGET=10**10
DIGEST=r'[0-9a-f]{64}'
FLAGS=['--exact','--nocapture','--test-threads=1']
SEQUENCE={'rog':'ABBABAAB','desktop':'BAABABBA'}
ROG_EXTRA={'small2','trace1'}


def need(ok,what):
    if not ok:
        raise ValueError(what)


def unique(items):
    d=dict(items)
    need(len(d)==len(items),'duplicate JSON key')
    return d


def load(raw):
    return json.loads(raw,object_pairs_hook=unique)


def table(text):
    return [load(line) for line in text.splitlines()]


scope=(ROOT/'scope.json').read_bytes()
need(sha(scope)=='344e74b8c842aee7e99de293dfe7d2823f8b38f1eba086d5562a16b9d558e9a2','scope')
S=load(scope)
TESTS=S['selectors']
SEL=TESTS[15]
TREE=S['trees']


def unpack(host):
    seal_raw=(ROOT/(host+'-seal.json')).read_bytes()
    need(sha(seal_raw)=={'rog':'afcf743496e72488e5ac21392665fa57df003d4b2cc226392fc1c4b9759aed1f',
                        'desktop':'b96607989ecda76efe72682da31f841313cd220bf77be39defa909a50646f1a0'}[host],
         'seal digest')
    seal=load(seal_raw)
    packed=(ROOT/(host+'.zb64')).read_bytes()
    need(seal['name']==host+'.zb64' and len(packed)==seal['size'] and sha(packed)==seal['sha256'],'transport')
    stream=zlib.decompressobj()
    b=stream.decompress(base64.b64decode(packed,validate=True),2**22)
    need(stream.eof and not stream.unused_data and len(b)==seal['raw_bytes'] and sha(b)==seal['raw_sha256'],'archive')
    d=load(b)
    need(d['device']==host and d['tree']==TREE['combined'] and d['fs'] not in ('tmpfs','ramfs',''),'source')
    p=d['projection']
    need(set(d['files'])==set(p),'file index')
    for k,v in d['files'].items():
        h=p[k]
        need(sha(v.encode())==h['projected'] and re.fullmatch(DIGEST,h['sha256']),'projected '+k)
        if h['sha256']==h['projected']:
            need(len(v.encode())==h['bytes'],'size '+k)
        else:
            need('$RUN' in v or '$HOME' in v,'redaction '+k)
    return d,seal


def source(d):
    labels=set(TREE) if d['device']=='rog' else set(TREE)-ROG_EXTRA
    dirs={k if k!='time' else 'source' for k in labels-{'base'}}
    bins=d['bins']
    need(set(bins)==labels and set(d['sources'])==dirs,'actual variants')
    for k,src in d['sources'].items():
        need(src=={'tree':TREE['time' if k=='source' else k],'cargo':LOCK},'source '+k)
    for k,b in bins.items():
        need([b['count'],b['roster']]==S['rosters'][k] and re.fullmatch(DIGEST,b['sha256'])
             and re.fullmatch('trnm_data_availability-[0-9a-f]{16}',b['name']),'roster '+k)
    need(len({b['sha256']for b in bins.values()})==len(labels),'distinct binaries')


def commands(d):
    f,p=d['files'],d['projection']
    args=['--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']
    dev=['bash','scripts/project-preflight.sh','--dev']
    expected={'base-dev.log':dev}
    if d['device']=='desktop':
        expected['dev.log']=dev
    for label in d['bins']:
        expected['staged-'+label+'.log']=dev[:-1]+['--staged']
        expected['build-'+label+'.log']=['cargo','test','--locked','--offline',*args,'--lib','--no-run']
        if label in ('small1','small2','combined'):
            edits=['store.rs','erasure/retained_plan.rs','erasure/provider.rs']
            if label!='small1':
                edits+=['cache_manifest_chunk_batch_tests.rs','version_retention/tests/shard_plan_capacity.rs']
            paths=['trillionnium/crates/trnm-data-availability/src/cell/'+k for k in edits]
            expected[label+'-dev.log']=dev
            expected[label+'-format.log']=['cargo','fmt',*args,'--','--check']
            expected[label+'-rustfmt.log']=['rustfmt','--edition','2021','--config','skip_children=true',*paths]
            expected[label+'-lint.log']=['cargo','clippy','--locked','--offline',*args,'--lib','--tests','--','-D','warnings']
    rows=table(f['calls.jsonl'])
    need(len(expected)==len(rows) and set(expected)=={r['log'] for r in rows},'build roster')
    for r in rows:
        k=r['log']
        cmd=expected[k]
        need(r['rc']==0 and r['cmd']==cmd and r['size']==p[k]['bytes'] and r['sha256']==p[k]['sha256'],k)
        if cmd[0]=='bash':
            rec=load(f[k])
            need(rec['mode']==cmd[-1] and rec['result']=='PASS' and rec['remote_policy_mutated'] is False,k)
        elif cmd[:2]==['cargo','test']:
            b=d['bins'][k[6:-4]]
            need('Finished ' in f[k] and '/debug/deps/'+b['name']+')' in f[k],k)
        elif cmd[:2]==['cargo','clippy']:
            need('Finished ' in f[k],k)
        else:
            need(not f[k].strip(),k)
    return sorted(expected)


def status(log,case,rc,count):
    need(type(rc) is int and rc in (0,101) and log.count('running 1 test\n')==1 and
         log.count('test '+case+' ... ')==1,'single test identity: '+case)
    records=re.findall(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; 0 ignored; 0 measured; (\d+) filtered out; finished in [0-9.]+s$',log,re.M)
    need(records==[('ok','1','0',str(count-1)) if rc==0 else ('FAILED','0','1',str(count-1))],
         'libtest status: '+case)
    if rc==0:
        return 'ok'
    need('panicked at ' in log,'test panic')
    for token in ('CacheWriterBusy','RS46 provider deadline','retained shard plan deadline','verification deadline','CacheProviderBusy','Unavailable'):
        if token in log:
            return token
    return 'other_rc101'


def expected_tests(d):
    cases={k+'-original':(k,SEL) for k in ['base','time','small1','trace2']}
    cases.update({'small1-control-0':('small1',TESTS[14]),'small1-control-1':('small1',TESTS[9])})
    if d['device']=='rog':
        cases['trace1-original']=('trace1',SEL)
        for i,j in enumerate([*range(10),13,14,15]):
            cases['small2-case-'+str(i)]=('small2',TESTS[j])
    for i,k in enumerate(TESTS):
        cases['combined-case-'+str(i)]=('combined',k)
    for prefix,b in [('paired','small1'),('paired129','combined')]:
        if prefix=='paired' and d['device']!='rog':
            continue
        for i,x in enumerate(SEQUENCE[d['device']]):
            cases[prefix+'-'+str(i)+x]=('base' if x=='A' else b,SEL)
    return cases


def attempts(d):
    f,p=d['files'],d['projection']
    cases=expected_tests(d)
    a=table(f['attempts.jsonl'])
    need(len(cases)==len(a) and set(cases)=={r['label'] for r in a},'test roster')
    out={}
    for r in a:
        name=r['label']
        b,case=cases[name]
        prog=d['bins'][b]
        k=name+'.log'
        need(r['argv']==[case,*FLAGS] and r['binary']==prog['name'] and r['sha256']==prog['sha256'],'executable '+name)
        need(r['file']==k and r['bytes']==p[k]['bytes'] and r['output_sha256']==p[k]['sha256'] and
             type(r['elapsed_ns']) is int and r['elapsed_ns']>0,'test log '+name)
        result=status(f[k],case,r['rc'],prog['count'])
        if name=='combined-case-12':
            need('code: DiskFull, extended_code: 13' in f[k],'SQLite quota outcome')
        out[name]=dict(bin=b,selector=TESTS.index(case),outer_ns=r['elapsed_ns'],rc=r['rc'],
                       outcome=result,log_sha256=p[k]['sha256'])
        if r['rc']==101:
            location=re.search(r'shard_plan_capacity\.rs:(\d+):(\d+):',f[k])
            out[name]['rust_line_column']=list(map(int,location.groups())) if location else None
    return out


def schedule(host,tag,rows):
    seq=SEQUENCE[host]
    labels=[tag+'-'+str(i)+c for i,c in enumerate(seq)]
    need([k for k in rows if k.startswith(tag+'-')]==labels,'interleaving')
    pairs=[]
    for i in range(0,len(seq),2):
        t={label[-1]:rows[label] for label in labels[i:i+2]}
        a,b=t['A'],t['B']
        pairs.append(dict(order=seq[i:i+2],A_rc=a['rc'],B_rc=b['rc'],
            A_minus_B_ns_if_both_ok=a['outer_ns']-b['outer_ns'] if a['rc']==b['rc']==0 else None))
    groups={}
    for c in 'AB':
        times=[rows[k]['outer_ns'] for k in labels if k[-1]==c]
        ok=[rows[k]['outer_ns'] for k in labels if k[-1]==c and rows[k]['rc']==0]
        groups[c]=dict(n=len(times),pass_count=len(ok),fail_count=len(times)-len(ok),
             all_outer_ns=times,median_all_outer_ns=statistics.median(times),
             median_ok_outer_ns=statistics.median(ok) if ok else None)
    vals=[pair['A_minus_B_ns_if_both_ok'] for pair in pairs if pair['A_minus_B_ns_if_both_ok'] is not None]
    return dict(sequence=seq,arms=groups,pairs=pairs,successful_pairs=len(vals),
                median_paired_ns=statistics.median(vals) if vals else None)


def paired(d,rows,tag):
    host=d['device']
    plan=load(d['files'][tag+'-plan.json'])
    test='combined' if tag=='paired129' else 'small1'
    need(plan['sequence']==SEQUENCE[host] and plan['host']==host and plan['test']==SEL and
         plan['budget_seconds']==10 and plan['pins']=={k:d['bins'][x]['sha256'] for k,x in [('A','base'),('B',test)]},'pair plan')
    return dict(A='base',B=test,utc=plan['utc'],**schedule(host,tag,rows))


def expected_marks(n,grouped):
    tx='writer locked configure checkpoint after_checkpoint sql commit committed sidecar_end'.split()
    marks=['entry','originals']+tx*(n//8+1)+['groups']
    for i in range(1,n+1):
        marks+=['chunk','encode','contract','stage']
        if not grouped or i%8==0:
            marks+=tx
        marks.append('cached')
    if grouped and n%8:
        marks+=tx
    return marks+'verify_plan encode_plan persist file_sync parent_sync verify_file verified_file'.split()


def trace(d,rows,tag):
    name=tag+'-original'
    text=d['files'][name+'.log']
    windows=[]
    for line in text.splitlines():
        if 'CRP120 n=' in line:
            header=re.search(r'CRP120 n=(\d+) budget=(\d+) elapsed=(\d+) marks=(\d+)$',line)
            need(header,'timer header')
            windows.append((*map(int,header.groups()),[]))
        elif line.startswith('MARK120 '):
            _,k,t=line.split()
            windows[-1][-1].append((k,int(t)))
    success=rows[name]['rc']==0
    need([x[0] for x in windows] in ([[65,128]] if success else [[65],[65,128]]),'timed windows')
    out=[]
    for ni,(n,budget,elapsed,count,marks) in enumerate(windows):
        need(0<budget<=BUDGET and count==len(marks) and marks[0]==('entry',0),'trace header')
        expected=expected_marks(n,tag!='time')
        need([k for k,t in marks]==expected[:count],'write sequence '+tag+' '+str(n))
        if success or ni+1<len(windows):
            need(count==len(expected),'trace ended early')
        intervals=collections.defaultdict(list)
        for (k,t),(_,end) in zip(marks,marks[1:]+[('exit',elapsed)]):
            need(0<=t<=end<=elapsed,'trace time order')
            intervals[k].append(end-t)
        sums={k:sum(v) for k,v in intervals.items()}
        need(sum(sums.values())==elapsed,'time conservation')
        out.append(dict(n=n,budget_ns=budget,elapsed_ns=elapsed,marks=count,last=marks[-1][0],
             returned_from_verify=marks[-1][0]=='verified_file',cached_markers_only=len(intervals['cached']),
             commit_return_markers=len(intervals['committed']),
             checkpoint_and_commit_ns=sums.get('checkpoint',0)+sums.get('commit',0),step_totals_ns=sums))
    return out


def cold(d):
    f,p=d['files'],d['projection']
    plan=load(f['reopen126/plan.json'])
    order=['base','combined'] if d['device']=='rog' else ['combined','base']
    need(plan['order']==order and plan['provider']==d['device'] and plan['filesystem']==d['fs']
         and plan['wall_per_create_s']==10 and plan['pins']=={k:d['bins'][k]['sha256'] for k in order},'reopen order')
    rows=table(f['reopen126/steps.jsonl'])
    need(len(set(r['pid'] for r in rows))==len(rows) and [r['utc'] for r in rows]==sorted(r['utc'] for r in rows),
         'distinct processes')
    out=[]
    for key in order:
        next_case='cold'
        prefix=None
        prior=None
        while next_case:
            need(rows,'missing process')
            r=rows.pop(0)
            phase=r['case']
            case=SEL.rsplit('::',1)[0]+'::process41::'+phase
            log='reopen126/'+r['log']
            need(r['tag']==key and phase==next_case and r['log']==key+'-'+phase+'.log' and
                 r['args']==[case,'--exact','--ignored','--nocapture','--test-threads=1'],'reopen selector')
            need((r['bytes'],r['log_sha256'])==(p[log]['bytes'],p[log]['sha256']) and r['prior']==prior,'reopen binding')
            reason=status(f[log],case,r['rc'],d['bins'][key]['count'])
            found=re.findall(r'R41_([A-Z]+) (\{[^\n]+\})',f[log])
            marks=unique([(k,load(v)) for k,v in found])
            need(marks==r['events'] and r['pid']>0 and all(v['pid']==r['pid'] for v in marks.values()),'reopen events')
            item=dict(tag=key,case=phase,rc=r['rc'],log_sha256=r['log_sha256'],outcome=reason,
                      prior=r['prior'],after=r['after'])
            if phase=='cold':
                need(list(marks)==['INPUT','COLD'],'cold event order')
                ident=sha(b''.join(bytes(marks['INPUT'][k]) for k in ('version','request','anchor')))
                need(ident==SEED,'cold identity')
                item['identity_sha256']=ident
            elif phase=='resume':
                need(list(marks)==['PREFIX','RESUME','DONE'],'conditional resume')
                pref=marks['PREFIX']
                prefix=pref['groups']
                done=marks['DONE']
                need(pref['error'] is None and 0<prefix<=128 and
                     (pref['manifests'],pref['chunks'])==(2+6*prefix,128+6*prefix) and
                     (done['reused'],done['changes'],done['logical'])==(prefix,24*(128-prefix),5529923),'resume evidence')
                item.update(prefix_groups=prefix,prefix_elapsed_ns=pref['elapsed_ns'],prefix_logical=pref['logical'],
                            changes=done['changes'],reused=done['reused'])
            if phase!='readback':
                event=marks[phase.upper()]
                need(event['ok']==(r['rc']==0)==event['output'] and
                     (event['error'] is None)==event['ok'] and 0<event['elapsed_ns'] and
                     event['expired']==(event['elapsed_ns']>=BUDGET),'cold outcome')
                item.update(create_ns=event['elapsed_ns'],expired=event['expired'],output=event['output'])
                if r['rc']==101:
                    need(phase=='cold' and r['after'] is None and reason=='RS46 provider deadline'
                         and event['expired'] and reason in event['error'],'unpublished error')
                    next_case='resume'
                else:
                    need(not event['expired'] and r['after']==FILE,'new file')
                    next_case='readback'
            else:
                need(r['rc']==0 and list(marks)==['READBACK'] and r['prior']==r['after']==FILE,'readback')
                v=marks['READBACK']
                need((v['bytes'],v['funding'],v['logical'],bytes(v['pin']).hex())==(1440802,768,5529923,PIN),'file semantics')
                item.update(bytes=v['bytes'],funding=v['funding'],logical=v['logical'],wire_pin=PIN)
                next_case=None
            prior=r['after']
            out.append(item)
    need(not rows,'extra readback')
    return out


def audit(d):
    source(d)
    calls=commands(d)
    rows=attempts(d)
    reopened=cold(d)
    files=set(calls)|{k+'.log' for k in rows}|{'reopen126/'+r['tag']+'-'+r['case']+'.log' for r in reopened}
    files.update(['attempts.jsonl','calls.jsonl','paired129-plan.json','reopen126/steps.jsonl','reopen126/plan.json'])
    if d['device']=='rog':
        files.add('paired-plan.json')
    need(files==set(d['files']),'unlinked logs')
    fails=[k for k,v in rows.items() if v['rc']==101]
    fails+=['reopen126/'+v['tag']+'-'+v['case'] for v in reopened if v['rc']==101]
    return dict(device=d['device'],fs=d['fs'],tools=d['tools'],tree=d['tree'],files=len(files),build_checks=len(calls),
                projected_only=sorted(k for k,v in d['projection'].items() if v['sha256']!=v['projected']),
                bins=d['bins'],attempts=rows,standalone_attempt_count=len(rows),reopen126=reopened,
                combined_pass=sum(rows['combined-case-'+str(i)]['rc']==0 for i in range(16)),
                failures=fails,original_tests_rc0=len(rows)+len(reopened)-len(fails),
                paired129=paired(d,rows,'paired129'),
                earlier_paired=paired(d,rows,'paired') if d['device']=='rog' else None,
                traces={k:trace(d,rows,k) for k in ['time','trace1','trace2'] if k in d['bins']})


ORIGIN={'desktop':'be1a93607b8f991eb96601b9e720acab99172ae7f003fbfb381ba37002942ecf',
        'rog':'54d324ec94a66f6093cdaa7c9f0e9acdce7724f3eaac72d739862270f1600476'}


def provenance(d,seal):
    host=d['device']
    b=(ROOT/('origin-'+host+'.json')).read_bytes()
    need(sha(b)==ORIGIN[host],'origin pin')
    x=load(b)
    f=d['files']
    need(x['host']==host and x['transfer_sha256']==seal['sha256'] and x['file_count']==len(f)
         and x['collection_tag']==seal['source_tag'],'origin identity')
    need(x['review']['s126review']==[COMMIT,TREE['combined']] and
         x['review']['s119review98'][1]==TREE['base'] and len(x['sources'])==5,'review identity')
    need(x['ready']=={k:dict(tree=TREE[k],binary=rec['sha256'],roster=rec['roster'])
         for k,rec in d['bins'].items()},'ready binaries')
    need(x['wrapper_preparations']=={r['log']:[r['rc'],r['size'],r['sha256']]
         for r in table(f['calls.jsonl'])},'wrapper crosscheck')
    need(x['worker_statuses']=={r['label']:[r['rc'],r['output_sha256']]
         for r in table(f['attempts.jsonl'])},'inner exit crosscheck')
    need(x['steps_sha256']==sha(f['reopen126/steps.jsonl'].encode()),'independent steps')
    return x


def report(host):
    d,seal=unpack(host)
    result=audit(d)
    provenance(d,seal)
    result['transfer_sha256']=seal['sha256']
    return result


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('host',choices=['rog','desktop','both'],nargs='?',default='rog')
    args=ap.parse_args()
    hosts=['rog','desktop'] if args.host=='both' else [args.host]
    result={k:report(k) for k in hosts}
    if len(hosts)==2:
        first,other=[result[k] for k in hosts]
        common=set(first['bins']) & set(other['bins'])
        need(common==set(TREE)-ROG_EXTRA and all(first['bins'][k]['roster']==other['bins'][k]['roster']
             for k in common),'common binaries')
        snapshots=[load((ROOT/('origin-'+host+'.json')).read_bytes()) for host in hosts]
        for key in ('review','sources','ready_source_sha256'):
            need(snapshots[0][key]==snapshots[1][key],'source chain')
        need(all(entry['after']==FILE and entry['wire_pin']==PIN for machine in result.values()
             for entry in machine['reopen126'] if entry['case']=='readback'),'plan binding')
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=='__main__':
    main()
