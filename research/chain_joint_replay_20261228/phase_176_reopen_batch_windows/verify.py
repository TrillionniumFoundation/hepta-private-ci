"""Offline checks for the three persistent SQLite test runs and their independent source trees."""
import argparse
import base64
import hashlib
import json
import lzma
import re
import runpy
import zlib
from pathlib import Path

D=Path(__file__).resolve().parent
REL='trillionnium/crates/trnm-data-availability/src/cell/'
BATCH=REL+'version_retention/tests/shard_plan_capacity.rs'
NEW='capacity_batch_failure_reports_actual_quota_stage_and_durable_range'
CAP='cell::version_retention::tests::shard_plan::capacity::'
PROFILES=['retained_shard_plan_batched_source_matches_direct_65_and_128_chunk_plans',
          'retained_shard_plan_initial_128_profile_accepts_complete_65_and_128_chunk_catalogs']
CAP_SET=[CAP+x for x in [NEW,*PROFILES,'retained_shard_plan_last_original_window_stays_atomic_after_reopen',
                         'retained_shard_plan_preserves_whole_words_at_window_quota_after_reopen']]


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


ORDER='trillionnium/crates/trnm-pon-node/src/store/growth/tests/confirmation.rs'
EXPIRED=[CAP+'capacity_expired_fifth_batch_reopens_and_resumes_verified_eight_chunk_groups',
         CAP+'capacity_expired_ninth_batch_reopens_and_resumes_partial_final_group']
BUSY=CAP+'capacity_reader_blocks_ninth_batch_then_reopens_and_resumes_partial_final_group'
NAMES={'170':'expiry170.rs','174':'expiry174.rs','176':'busy176.rs'}
BASE=['aeddb9efb55bab13f78dd1a82cab0b815dc6fd68','1b238743f323e942efd8ca43aaff8b363bc6d69d']
ANCHOR={
    '165':['da71c6c86b853fae7dd2bf0fcce020b9ca704e67','d24e368386b7adad3c1a445a640aa65316685761'],
    '170':[None,'21e94a87dacaf05de6322f712946ef5491bc95e0'],
    '174':['b701c4de3fa7dc8965cab0d75e7b7cb244954305','573c14646c086c0c1eae169bc01ffb5ffc0a5ff0'],
    '176':['db73cd192f57f1ed6e9f98d14e9fa1b15deb5087','bfe65a15dbffd956c818c689b3d6ba99cdd0276f']}
RAW={'170':'d19cf07c60c2ddd7b1dfe1aa53c565ef88c6c8799552271816abf476a246623b',
     '174':'411a2adde05e48376a19ef81271217804a6452f8fede1be8e7e16dbe08c3ccae',
     '176':'e152ee3cfcb41829947c15713108d6064bbd6e0059616d6a4784368d3e0ef543'}
PRIOR={'manifest':'d6635b898b0508edbede86e4a194e5f56a25e6a915b0d4de4f4903c4a770e859',
       'raw':'4ccd00aae2801f3f82415443f32f2a87c0b7011a117f05896a7f3c38f1483b35',
       'result':'0e2743bd579da69dfda9fd42447fde99aa899a8bdc5af571c6d17ee00b4b8352'}


def published(item,prior,target,path):
    pub=item['published']
    need([pub['parent'],pub['ancestor']]==prior and [pub['dest'],pub['tree']]==target,'published parent')
    need(pub['after']==pub['dest'] and pub['idx']==0 and pub['branch']=='feature/chain-cell-transition-evidence-20261227-ce49','branch')
    (p,h),=pub['files']
    need(p==path,'single source')
    review=item['review']
    gates=[json.loads(line) for line in review.splitlines() if line.startswith('{')]
    need([g['mode']for g in gates]==['--dev','--push'] and all(g['result']=='PASS' and g['branch']==pub['branch']
         and g['remote_policy_mutated'] is False for g in gates),'review gates')
    need(path+' '+h in review and 'verified '+' '.join(target) in review,'review identity')
    return h


def binding(data,refs,inc,runs):
    idx=dict(data['index'])
    need(sum(v[2]for v in idx.values())==41916 and tree(idx)==BASE[1],'157 root')
    need(refs['previous']==PRIOR,'prior evidence')
    for p,body in data['raw'].items():
        need(idx[p]==['100644',oid('blob',body.encode()),1],p)
    need(idx[BATCH][1]=='f1776b034d822c2a2f36e5ee461ef4b50b8541f2','157 capacity')
    idx[ORDER]=['100644',published(refs['order165'],BASE,ANCHOR['165'],ORDER),1]
    need(tree(idx)==ANCHOR['165'][1],'165 root')
    old=data['raw'][BATCH]
    for tag in NAMES:
        rec=runs[tag]
        draft=data['unformatted'][tag]
        need(sha(draft.encode())==rec['increment_sha256'],'launch input')
        full=old+inc[tag]
        h=oid('blob',full.encode())
        need(h==rec['blob'] and sha(full.encode())==rec['file_sha256'],'tested file '+tag)
        parent=ANCHOR['174' if tag=='176'else '165']
        need(tree(idx)==parent[1] and idx[BATCH][1]==oid('blob',old.encode()),'unchanged prefix')
        candidate=dict(idx)
        candidate[BATCH]=['100644',h,1]
        root=tree(candidate)
        need(root==ANCHOR[tag][1]==rec['tree']==rec['final'] and rec['checkpoints']==[parent[1]]+[root]*4,'checkpoints')
        if tag=='170':
            need(full.splitlines()[2034].strip()=='assert!(count.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));','failed line')
        else:
            label='resume174' if tag=='174' else 'busy176'
            need(published(refs[label],parent,ANCHOR[tag],BATCH)==h,'released file')
            idx=candidate
            old=full
    return tree(idx)


def sequence(text,*steps):
    for s in steps:
        _,found,text=text.partition(s)
        need(found,'required '+s)


def semantics(data,inc):
    raw=data['raw']
    need('Instant::now() + Duration::from_secs(10)' in raw[REL+'version_retention/tests.rs'],'deadline helper')
    wal=raw[REL+'cache_wal.rs']
    need('WRITER_BUDGET: Duration = Duration::from_secs(5)' in wal and
         'pragma_update(None, "synchronous", "FULL")' in wal and 'PRAGMA wal_checkpoint(TRUNCATE)' in wal,'pager')
    store=raw[REL+'store.rs']
    need('MAX_CHUNK_COMMIT_BATCH: usize = 8;' in store and 'end.min(writer_deadline)' in store,'writer limits')
    sequence(store[store.index('fn write_with_deadline<T>('):],
        'cache_wal::acquire(identity, deadline)?','cache_wal::configure(&self.connection)?',
        'cache_wal::checkpoint_zero(&self.connection, &self.path)?','TransactionBehavior::Immediate','transaction.commit()?')
    need('io::ErrorKind::TimedOut, "cell absolute deadline"' in raw[REL+'network.rs'],'error type')
    need('reader.execute_batch("BEGIN")' in raw[REL+'cache_wal_tests.rs'],'previous fixture')
    failed,fixed,busy=[inc[t] for t in NAMES]
    def correct(s):
        s=s.replace('    drop(seed);\n','    drop(seed);\n    assert!(boundary < total && boundary.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));\n')
        return s.replace('        assert!(count.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));', '''        // The final group can be short. Only an unfinished prefix must
        // end at an eight-chunk boundary.
        assert!(count == total || count == boundary);
        if count != total {
            assert!(count.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));
        }''')
    need(correct(failed)==fixed and correct(data['unformatted']['170'])==data['unformatted']['174'],'only two changes')
    for text in (failed,fixed):
        need(text.count('#[ignore =')==text.count('#[test]')==2 and text.count('deadline()')==4,'expiry windows')
        sequence(text, 'check_expired_capacity_group(64, 32);','check_expired_capacity_group(127, 64);',
            'assert_eq!(index, count, "non-contiguous source")','assert_eq!(payload.as_slice(), expected)',
            'let original = deadline();','put_retained_prefix_with_deadline(', 'Some(original)','std::thread::sleep(left)',
            'put_chunk_batch_with_deadline(pending, Some(original))','std::io::ErrorKind::TimedOut','"cell absolute deadline"',
            'refused(&writer);','drop(writer);','open_read_only(&path)','prefix(&cold, deadline()), boundary',
            'drop(cold);','let resumed = capacity_cache(&path);','refused(&resumed);',
            'let next = deadline();','prefix(&resumed, next)','assert_eq!(start, boundary)',
            'members[start..].chunks(MAX_CHUNK_COMMIT_BATCH)','remaining.min(MAX_CHUNK_COMMIT_BATCH)',
            'put_chunk_batch_with_deadline(group, Some(next))','verify_complete_until(&manifest, next)',
            'drop(resumed);','open_read_only(&path)','let check = deadline();','prefix(&final_reader, check), members.len()',
            'verify_complete_until(&manifest, check)')
    need('#[ignore' not in busy and busy.count('#[test]')==busy.count('deadline()')==1,'live deadline')
    need(all(s not in busy for s in ['sleep(', 'busy_timeout(', 'pragma_update(', 'from_secs(', 'from_millis(']),'no wait modification')
    sequence(busy,'127 * 16_384','let end = deadline();','put_retained_prefix_with_deadline(',
        'for _ in 1..8','&members[64..72]','fs::read(&wal)','assert!(!committed.is_empty())','SQLITE_OPEN_READ_ONLY',
        'prevent_close_checkpoint(&snapshot)','execute_batch("BEGIN")','SELECT count(*) FROM cell_chunks_v1',
        'assert_eq!(count(), 64);','let started = Instant::now();','put_chunk_batch_with_deadline(ninth, Some(end))',
        'CellErrorV1::CacheWriterBusy','refused < end','refused.duration_since(started) < cache_wal::WRITER_BUDGET',
        'assert_eq!(count(), 64);','fs::read(&wal).unwrap(), committed','execute_batch("ROLLBACK")','drop(snapshot);',
        'drop(writer);','fs::read(&wal).unwrap(), committed','manifest_with_deadline(manifest.id(), Some(end))',
        'assert_eq!(stored.as_ref(), Some(&manifest))','chunk_with_deadline(chunk.sha256, Some(end))',
        '(index < retained).then_some(expected)','open_read_only(&path)','verify(&cold, 64);','drop(cold);',
        'verify(&resumed, 64);','members[64..].chunks(MAX_CHUNK_COMMIT_BATCH)','put_chunk_batch_with_deadline(batch, Some(end))',
        '[8, 8, 8, 8, 8, 8, 8, 7]','verify_complete_until(&manifest, end)','drop(resumed);',
        'open_read_only(&path)','verify(&final_reader, 127);','verify_complete_until(&manifest, end)','Instant::now() < end')
    return [dict(model=n,boundary=x,refused=[x,x+8],resume=[[i,min(i+8,n)]for i in range(x,n,8)],
                 whole_model_remainder=n%8,original_whole_model_assertion=(n%8==0)) for n,x in [(64,32),(127,64)]]


def parse(tag,rec,archive):
    need(sha(archive)==RAW[tag],'untouched archive')
    payload=zlib.decompress(base64.b64decode(archive.strip(),validate=True))
    n=8 if tag=='176' else 7
    expected=f'length {n}\nsealed {len(archive)} {sha(archive)} {len(payload)} {sha(payload)}'
    need(rec['capture']==expected,'capture seal')
    bundle=json.loads(payload)
    need(sha(bundle['attempts'].encode())==bundle['sha'],'journal')
    calls=list(map(json.loads,bundle['attempts'].splitlines()))
    need(len(calls)==len(bundle['logs'])==n,'journal count')
    return calls,bundle['logs']


def observed(tag,rec,calls,logs):
    targets=([BUSY] if tag=='176' else [])+EXPIRED+CAP_SET
    n=len(targets)
    need(rec['selected']==len(calls)==len(rec['calls'])==n and rec['first_two']==targets[:2],'selection')
    need(rec['roster_size']==(1001 if tag=='176' else 1000),'roster size')
    need(all(valid(rec[k]) for k in ('binary_sha256','roster_sha256','worker_sha256','controller_sha256','launcher_sha256')),'hashes')
    gates=rec['stages']
    need(set(gates)=={'batches-dev','batches-rustfmt','batches-format','staged-batches','build-batches','batches-lint'}
         and all(rc==0 and size>=0 and valid(h) for rc,size,h in gates.values()),'compile and lint')
    cmd=rec['controls']
    need("args=['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']" in cmd
         and "lib=['cargo','test',*args,'--lib']" in cmd and
         "execute('build-'+label,lib+['--no-run'])" in cmd and
         "execute(label+'-lint',['cargo','clippy',*args,'--lib','--tests','--','-D','warnings'])" in cmd,'build flags')
    need("['--ignored']if '::capacity_expired_' in case" in cmd[4] and '86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e' in cmd[0],'fixed launcher')
    need(rec['state']=='succeeded' and rec['outer_exit']==0 and rec['codes']==[c['rc']for c in calls]
         and rec['terminal']==max(rec['codes']),'wrapper vs test')
    rows=[]
    for i,(c,meta,name) in enumerate(zip(calls,rec['calls'],targets,strict=True)):
        label='batches-test-'+str(i)
        need(c['label']==label and c['file']==label+'.log' and meta['index']==i,'index')
        flags=['--exact','--nocapture','--test-threads=1']+(['--ignored']if name in EXPIRED else [])
        need(meta['selector']==name and c['argv']==[name,*flags],'exact flags')
        need(rec['binary_sha256']==c['sha256'] and rec['binary']==c['binary'],'physical executable')
        output=logs[c['file']]
        need(len(output.encode())==meta['bytes']==c['bytes'] and sha(output.encode())==meta['sha256']==c['output_sha256'],'raw output')
        need(c['rc']==meta['exit'] and c['rc'] in [0,101] and c['elapsed_ns']>0,'native status')
        need('test '+name+' ...' in output,'test name')
        summary=re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; 0 measured; (\d+) filtered out; finished in ([0-9.]+)s',output)
        need(len(summary)==1 and summary[0][:4]==(('ok','1','0','0')if c['rc']==0 else ('FAILED','0','1','0'))
             and int(summary[0][4])+1==rec['roster_size'],'real invocation')
        rows.append(dict(index=i,selector=name,exit=c['rc'],seconds=summary[0][-1],invocation_elapsed_ns=c['elapsed_ns'],
                         explicit_ignored='--ignored' in flags,log_sha256=meta['sha256']))
    if tag=='170':
        failed=logs['batches-test-1.log']
        need(len(failed.encode())==797 and 'shard_plan_capacity.rs:2035:9:' in failed
             and 'assertion failed: count.is_multiple_of(MAX_CHUNK_COMMIT_BATCH)' in failed,'original failure')
    need([x['index'] for x in rows if x['exit']]==([1] if tag=='170' else []),'recorded outcome')
    return dict(commit=ANCHOR[tag][0],tree=rec['tree'],binary_sha256=rec['binary_sha256'],outer_exit=rec['outer_exit'],
                terminal=rec['terminal'],total=n,passed=sum(x['exit']==0 for x in rows),cases=rows)


def assess(data,refs,inc,runs,archives):
    need(set(inc)==set(runs)==set(archives)==set(NAMES),'coverage')
    final=binding(data,refs,inc,runs)
    groups=semantics(data,inc)
    by_run={k:observed(k,runs[k],*parse(k,runs[k],archives[k])) for k in NAMES}
    rows=[x for r in by_run.values() for x in r['cases']]
    names={x['selector'] for x in rows}
    overlap={name:[k for k,r in by_run.items() if name in {x['selector']for x in r['cases']}]for name in names}
    need(len(names)==8 and sum(x['explicit_ignored']for x in rows)==6 and len(rows)==22,'coverage counts')
    need(len({r['binary_sha256']for r in by_run.values()})==3,'independent binaries')
    need(runs['170']['roster_sha256']==runs['174']['roster_sha256']!=runs['176']['roster_sha256'],'rosters')
    failure=dict(run='170',index=1,line=2035,observed_count=None,observed_read_phase=None,
                 invalid_requirement='complete model divisible by 8',retained=True)
    return dict(tree=final,production_activation=False,distinct_selectors=len(names),occurrences=overlap,
                invocations=len(rows),successful_invocations=sum(not x['exit']for x in rows),explicit_expiry_runs=6,
                groups=groups,failure=failure,by_run=by_run,previous_results_carried=False)


def load():
    files={*(NAMES.values()),*('batches'+k+'.zb64'for k in NAMES),'source.xz64','release.json','runs.json',
           'result.json','README.md','verify.py','capture.py','tests.py'}
    found=set()
    for line in (D/'SHA256SUMS').read_text().splitlines():
        h,name=line.split('  ')
        need(name in files and name not in found and valid(h),'manifest')
        p=D/name
        need(not p.is_symlink() and sha(p.read_bytes())==h,name)
        found.add(name)
    need(found==files,'all files')
    read=lambda f:(D/f).read_bytes()
    data=json.loads(lzma.decompress(base64.b64decode(read('source.xz64').strip(),validate=True)))
    return data,json.loads(read('release.json')),{k:read(n).decode()for k,n in NAMES.items()},json.loads(read('runs.json')),{
           k:read('batches'+k+'.zb64')for k in NAMES}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--stage',type=Path)
    args=p.parse_args()
    pack=load()
    result=assess(*pack)
    need(result==json.loads((D/'result.json').read_bytes()),'fresh result')
    if args.stage:
        need(runpy.run_path(str(D/'capture.py'))['capture'](args.stage.resolve())==pack,'original receipts')
    print('PASS source and evidence',result['tree'])
    for k,r in result['by_run'].items():
        print(k, str(r['passed'])+'/'+str(r['total']), 'max test exit',r['terminal'])


if __name__=='__main__':
    main()
