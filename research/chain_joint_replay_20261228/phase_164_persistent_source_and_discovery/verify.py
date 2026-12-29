"""Verify fixed trees, Rust diagnostics and recorded calls. No network, Git checkout or compilation."""
import argparse
import base64
import difflib
import hashlib
import json
import lzma
import re
import runpy
import zlib
from pathlib import Path

D=Path(__file__).resolve().parent
ANCHORS=[
    ['0fe983d8f9eb10f42748fe63b9a75c374d9d9756','1a0be51a5e3673ec7bbe06b1677b9c6ed5412d3e'],
    ['5e401b0dd3417c2e7327b1ddb0ee524d76de1b24','c4f720be7cbc23de6bd12b678e5031e045597cc2'],
    ['aeddb9efb55bab13f78dd1a82cab0b815dc6fd68','1b238743f323e942efd8ca43aaff8b363bc6d69d']]
REL='trillionnium/crates/trnm-data-availability/src/cell/'
DIR=REL+'discovery/directory.rs'
BATCH=REL+'version_retention/tests/shard_plan_capacity.rs'
NEW='capacity_batch_failure_reports_actual_quota_stage_and_durable_range'
CAP='cell::version_retention::tests::shard_plan::capacity::'
DISC='cell::discovery::'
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


def source(data,chain):
    idx=dict(data['index'])
    raw=data['raw']
    need(chain['base']==ANCHORS[0] and tree(idx)==ANCHORS[0][1] and len(chain['steps'])==2,'fixed older tree')
    need(chain['production_activation'] is False and sum(entry[2]for entry in idx.values())==41916,'scope')
    for p,text in raw.items():
        if p not in ('select154','batch157'):
            need(idx[p]==['100644',oid('blob',text.encode()),1], 'old blob '+p)
    for i,(p,key) in enumerate([(DIR,'select154'),(BATCH,'batch157')]):
        r=chain['steps'][i]
        need(r['parent']==ANCHORS[i] and r['path']==p and r['before']==idx[p][1],'parent')
        need(r['gates']==['--dev','--push'] and valid(r['review_sha256']),'review')
        release=r['publication']
        need(release['idx']==0 and release['branch']=='feature/chain-cell-transition-evidence-20261227-ce49','branch')
        need([release['parent'],release['ancestor']]==r['parent'] and release['after']==release['dest']==r['commit']
             and release['tree']==r['tree'] and release['files']==[[p,r['after']]], 'publication')
        out=r['review_output']
        need(sha(out.encode())==r['review_sha256'] and p+' '+r['after'] in out and
             'verified '+r['commit']+' '+r['tree'] in out,'review output')
        results=[json.loads(line)for line in out.splitlines() if line.startswith('{')]
        need([a['mode'] for a in results]==r['gates'] and all(a['result']=='PASS' and
             a['branch']==release['branch'] and a['remote_policy_mutated'] is False for a in results),'review verdicts')
        b=raw[key].encode()
        need(oid('blob',b)==r['after'] and sha(b)==r['sha256'],'new blob')
        idx[p]=['100644',r['after'],1]
        need([r['commit'],r['tree']]==ANCHORS[i+1] and tree(idx)==r['tree'],'one-file tree')
    need(idx[BATCH][1]=='f1776b034d822c2a2f36e5ee461ef4b50b8541f2','published batch file')
    return ''.join(difflib.unified_diff(raw[BATCH].splitlines(True),raw['batch157'].splitlines(True),
                                       fromfile='a/'+BATCH,tofile='b/'+BATCH))


def semantics(raw):
    old,new=raw[BATCH],raw['batch157']
    boundary='// CRP1 lengths and plan commitments'
    extra='#[test]\nfn '+NEW+'()'
    need(new[new.index(boundary):]==old[old.index(boundary):], 'original commitments and following tests')
    kept=new[:new.index(extra)]+new[new.index(boundary):]
    assertions=lambda text:[x.strip() for x in text.splitlines() if 'assert' in x]
    need(assertions(kept)==assertions(old) and len(assertions(old))==253,'original assertion text')
    need(old.count('deadline()')==new.count('deadline()')==103,'deadline sites')
    order=['let mut batches = members.chunks(MAX_CHUNK_COMMIT_BATCH);','let end = deadline();',
           'put_retained_prefix_with_deadline(', 'put_chunk_batch_with_deadline(', 'manifest_with_deadline(', 'verify_complete_until(']
    for code in (old,kept):
        need('for complete_chunks in [65_usize, 128]' in code and
             'complete_contract_with(&source, complete_chunks - 1, mode)' in code,'complete catalog counts')
        scope=code[code.index('fn write_capacity_batches'):code.index(boundary)]
        need(all(scope.count(action)==1 for action in order),'write phase count')
        need([scope.index(a)for a in order]==sorted(scope.index(a)for a in order),'write order')
        need('put_chunk_batch_with_deadline(batch, Some(end))' in scope and
             'manifest_with_deadline(manifest.id(), Some(end))' in scope and
             'verify_complete_until(&stored, end)' in scope,'common deadline')
    require=['put_retained_prefix_with_deadline(manifest, first, end)',
        'for (index, batch) in batches.enumerate()', 'let offset = (index + 1) * MAX_CHUNK_COMMIT_BATCH;',
        'failure(e, "source_prefix", 0..first.len())','failure(e, "source_batch", offset..offset + batch.len())',
        'failure(e, "source_manifest", 0..members.len())','failure(e, "source_verify", 0..members.len())',
        'panic!("{detail} error={error:?}")','panic!("{detail} source={mode:?} error={error:?}")',
        'CellRetainedShardPlanFileV1::create(&output, &mut catalog, &empty, prepared, end)',
        'now.duration_since(started).as_nanos()', 'end.saturating_duration_since(now).as_nanos()',
        '(7, "source_prefix", "0..8", 0_usize)','(15, "source_batch", "8..16", 8)',
        'matches!(error, CellErrorV1::CacheQuotaExceeded)', 'max_chunk_rows: limit',
        'write_capacity_batches(&writer, &manifest, &bytes).unwrap_err()',
        '(kept != 0).then_some(&manifest)', 'usage.chunk_rows, kept as u64',
        '(index < kept).then_some(&bytes[start..start + 16_384])']
    need(all(x in new for x in require),'diagnostic contract')
    test=new[new.index(extra):new.index(boundary)]
    need(test.index('drop(writer);')<test.index('CellStoreV1::open_read_only(&path)')<test.index('reader.chunk('),'independent close and reopen')
    need('put_chunk_batch_with_deadline' in old.splitlines()[372] and old.splitlines()[373].strip()=='.unwrap();','original line')
    store=raw[REL+'store.rs']
    wal=raw[REL+'cache_wal.rs']
    need('MAX_CHUNK_COMMIT_BATCH: usize = 8;' in store and 'end.min(writer_deadline)' in store,'group size')
    need('WRITER_BUDGET: Duration = Duration::from_secs(5)' in wal and wal.count('CellErrorV1::CacheWriterBusy')==3,'writer context')
    deadline_helper=raw[REL+'version_retention/tests.rs']
    need('fn deadline() -> Instant {\n    Instant::now() + Duration::from_secs(10)\n}' in deadline_helper,'source deadline')
    network=raw[REL+'network.rs']
    begin=store.index('fn write_chunk_batch(')
    fn=store[begin:store.index('pub(super) fn put_single_chunk_manifests_with_deadline',begin)]
    need(fn.index('verify_chunk_with_deadline(expected, bytes, deadline)?;')<fn.index('self.write_with_deadline(deadline,'),'prevalidation')
    need(store[store.index('pub(super) fn verify_chunk_with_deadline('):store.index('fn check_data_deadline(')].count(
        'check_data_deadline(deadline)?;')==2,'per-member checks')
    need('super::network::remaining(deadline)?;' in store and
         'io::Error::new(io::ErrorKind::TimedOut, "cell absolute deadline")' in network,'deadline source')
    tests=raw[REL+'discovery/tests.rs']
    need(all(s in tests for s in ['request_timeout: Duration::from_millis(200)','overall_timeout: Duration::from_secs(10)',
                                  'request_timeout: Duration::from_millis(250)']),'original TCP limits')
    windows={str(n):[[i,min(i+8,n-1)]for i in range(0,n-1,8)]for n in [65,128]}
    need(sum(len(v)-1 for v in windows.values())==22, 'ambiguous historical range')
    return dict(assertion_text_lines=253,deadline_call_sites=103,ranges_start_inclusive_end_exclusive=windows,
                maximum_group_size=8,original_possible_later_positions=22,writer_allowance_seconds=5,source_window_seconds=10,
                quota_reopen_cases=[dict(max_rows=7,rejected=[0,8],kept=0),dict(max_rows=15,rejected=[8,16],kept=8)])


def parse(journal,raw):
    need(sha(raw)==journal['file_sha256'],'archive digest')
    payload=zlib.decompress(base64.b64decode(raw.strip(),validate=True)) if journal['file'].endswith('.zb64') else raw
    need(sha(payload)==journal['payload_sha256'],'payload digest')
    bundle=json.loads(payload)
    need(sha(bundle['attempts'].encode())==bundle['sha'], 'attempt journal')
    rows=[json.loads(l)for l in bundle['attempts'].splitlines()]
    need(len(rows)==len(bundle['logs'])==len({r['file']for r in rows}),'unique logs')
    return rows,bundle['logs']


def diagnostic(text):
    pattern=(r'stage=(source_prefix|source_batch|source_manifest|source_verify|plan_create) '
             r'complete_chunks=(\d+) model_chunks=(\d+) range=(\d+)\.\.(\d+) elapsed_ns=(\d+) remaining_ns=(\d+) '
             r'(?:source=(RetainedBatches|PerChunk) )?error=(.+)$')
    hits=re.findall(pattern,text,re.M)
    need(len(hits)<=1,'clear diagnostic')
    if not hits:
        return None
    phase,count,model,lo,hi,elapsed,remaining,mode,error=hits[0]
    n,m,a,b,dt,left=map(int,[count,model,lo,hi,elapsed,remaining])
    need(n==m+1 and 0<=a<b,'range fields')
    if phase in ('source_prefix','source_batch'):
        need(a%8==0 and a<m and b==min(a+8,m) and (a==0)==(phase=='source_prefix'),'source group')
    elif phase=='plan_create':
        need(bool(mode) and a==0 and b==n,'plan range')
    else:
        need(a==0 and b==m,'source readback')
    return dict(phase=phase,complete=n,model=m,range=[a,b],elapsed_ns=dt,remaining_ns=left,
                source_mode=mode or None,error=error)


def header_timeout(text):
    pattern=(r'cell_discovery phase=exchange ordinal=(\d+) kind=(\d+) last_stage=(\w+) '
             r'elapsed_ns=(\d+) received_bytes=(\d+) failure=Some\(\("io", Some\(WouldBlock\), Some\(11\)\)\)')
    observations=re.findall(pattern,text)
    need(len(observations)==1,'single timed header')
    ordinal,kind,stage,elapsed,received=observations[0]
    location=re.findall(r'/discovery/tests.rs:(\d+):\d+:',text)
    need(len(location)==1 and kind=='2' and stage=='reply_header' and received=='0' and int(elapsed)>200000000,'header state')
    return dict(line=int(location[0]),local_ordinal=int(ordinal),kind=int(kind),phase=stage,elapsed_ns=int(elapsed),
                received_bytes=int(received),error='WouldBlock',os_code=11,server_sync_time_ns=None,loop_index=None)


def observation(tag,receipt,rows,logs):
    n,label,tree_id={'149':(29,'restore-case-',0),'157':(5,'batches-test-',2),'164':(17,'report-test-',2)}[tag]
    tree_hash=ANCHORS[tree_id][1]
    need(receipt['tree']==tree_hash and receipt['checkpoints'][-1]==tree_hash,'observed tree')
    if tag in ('157','164'):
        need(receipt['checkpoints'][0]==ANCHORS[1][1] and all(h==tree_hash for h in receipt['checkpoints'][1:]),'test parent')
    need((receipt['materialized'],receipt['index_only'])==(5694,36222),'source index')
    need(all(valid(receipt[a]) for a in ['launcher_sha256','worker_sha256','outer_output_sha256']), 'launch digests')
    need(receipt['roster_size']==(996 if tag=='149' else 998) and valid(receipt['roster_sha256']),'roster')
    args=['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']
    need(receipt['build']==['cargo','test',*args,'--lib','--no-run'] and receipt['lint']==['cargo','clippy',*args,'--lib','--tests','--','-D','warnings'],'scope')
    need(all(rc==0 and size>=0 and valid(h)for rc,size,h in receipt['steps'].values()),'build and lint status')
    base=label.split('-')[0]
    keys={'build-'+base,'staged-'+base,base+'-lint'}
    if tag=='157':
        keys.update(['batches-dev','batches-rustfmt','batches-format'])
    if tag=='164':
        keys.update(['report-dev-2','report-format'])
    need(set(receipt['steps'])==keys, 'complete build stages')
    need(len(rows)==n and len({r['argv'][0] for r in rows})==n,'distinct exact invocations')
    need(receipt['outer_exit']==0 and receipt['state']=='succeeded','wrapper state')
    need([r['rc']for r in rows]==receipt['codes'] and max(receipt['codes'])==receipt['terminal'],'test result vs wrapper')
    need([r['output_sha256']for r in rows]==receipt['output_sha256'],'controller digest list')
    cases=[]
    for i,r in enumerate(rows):
        need(r['label']==label+str(i) and r['file']==r['label']+'.log', 'index order')
        raw=logs[r['file']]
        need(len(raw.encode())==r['bytes'] and sha(raw.encode())==r['output_sha256'],'original output')
        need(r['sha256']==receipt['sha256'] and r['binary']==receipt['binary'],'test executable')
        name=r['argv'][0]
        flags=['--exact','--nocapture','--test-threads=1']
        if name.endswith('consumer_process_restart'):
            flags.append('--ignored')
        need(r['argv'][1:]==flags and r['rc'] in (0,101),'test flags')
        need('test '+name+' ...' in raw,'harness name')
        matches=re.findall(r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; .*?finished in ([0-9.]+)s',raw)
        need(matches and matches[-1][:4]==(('ok','1','0','0') if r['rc']==0 else ('FAILED','0','1','0')),'outer test summary')
        case=dict(index=i,selector=name,exit=r['rc'],seconds=matches[-1][-1],raw_sha256=r['output_sha256'])
        if 'elapsed_ns' in r:
            case['invocation_elapsed_ns']=r['elapsed_ns']
        if r['rc']:
            diagnostic_fields=diagnostic(raw)
            if diagnostic_fields:
                case['diagnostic']=diagnostic_fields
            case['panic_lines']=[l for l in raw.splitlines() if 'panicked at' in l or 'Err` value:' in l or 'stage=' in l]
            if tag=='164' and i>=14:
                case['discovery']=header_timeout(raw)
        cases.append(case)
    selectors=[c['selector']for c in cases]
    if tag=='149':
        need(selectors[23:25]==CAP_SET[1:3] and [i for i,r in enumerate(rows)if r['rc']]==[23], 'original failed position')
        failed=logs[rows[23]['file']]
        need('shard_plan_capacity.rs:374:14:' in failed and 'CacheWriterBusy' in failed and 'range=' not in failed,'old error')
    else:
        need(selectors[:5]==receipt['batch_selectors']==CAP_SET,'capacity tests')
    if tag=='164':
        need(selectors[5]==DISC+'directory::first_publication_rebinds_reads_and_reopens_without_metadata_writes','cold reopen')
        need(all(s.startswith(DISC+'directory::deadline_tests::')for s in selectors[6:12]),'deadline suite')
        need(all(s.startswith(DISC+'directory::same_clock_tests::')for s in selectors[12:14]),'clock suite')
        need(selectors[14:]==[DISC+'tests::'+s for s in [
          'discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets',
          'provider_identity_survives_budget_refusal_and_consumer_process_restart',
          'first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts']], 'network tests')
    return dict(tree=tree_hash, binary_sha256=receipt['sha256'], total=n, passed=sum(not x['exit'] for x in cases),
                outer_exit=receipt['outer_exit'], terminal=receipt['terminal'], cases=cases)


def assess(data, receipts, files):
    patch=source(data,receipts['chain'])
    checks=semantics(data['raw'])
    identities=receipts['runs']
    need(set(identities)=={'149','157','164'},'run set')
    step=receipts['chain']['steps'][1]
    need(identities['157']['tree_record']==[step['tree'],step['after'],step['sha256']],'formatted source')
    results={}
    for tag,r in identities.items():
        rows, logs=parse(r,files[r['file']])
        results[tag]=observation(tag,r,rows,logs)
    one,two=results['157'],results['164']
    need(one['tree']==two['tree'] and one['tree']!=results['149']['tree'],'distinct releases')
    need(one['passed']==5 and [c['index']for c in two['cases']if c['exit']]==[1,2,3,14,15,16],'actual outcomes')
    need(identities['164']['file_sha256']=='4ccd00aae2801f3f82415443f32f2a87c0b7011a117f05896a7f3c38f1483b35','source capture 164')
    for row in two['cases'][14:]:
        line=row['discovery']['line']
        text=data['raw'][REL+'discovery/tests.rs'].splitlines()
        need('announce_cell_provider(' in '\n'.join(text[line-8:line]), 'announcement line')
    selection={r['selector'] for r in one['cases']}
    other={r['selector'] for r in two['cases']}
    need(selection<=other and len(selection)==5 and len(other)==17,'overlap')
    note=dict(commit=ANCHORS[-1][0],tree=one['tree'],production_activation=False,
              same_roster_digest=identities['157']['roster_sha256']==identities['164']['roster_sha256'],
              same_executable_digest=one['binary_sha256']==two['binary_sha256'],new_tree_launches=22,
              distinct_new_tree_selectors=len(selection|other),same_tree_overlap=len(selection&other),
              capacity_passes_157=one['passed'],capacity_passes_164=sum(not x['exit']for x in two['cases'][:5]),
              discovery_passes_164=sum(not x['exit']for x in two['cases'][5:]),
              all_failures=[dict(group=k,ordinal=x['index'],selector=x['selector'],exit=x['exit'])
                            for k in sorted(results)for x in results[k]['cases']if x['exit']])
    prior=dict(tree=ANCHORS[0][1],native_exit=101,prior_error='CacheWriterBusy',phase='later source batch',line=374,
               complete_chunks=None,failed_range=None,elapsed_in_stage_ns=None,remaining_ns=None,cause=None)
    return patch,dict(summary=note, prior_failure=prior, batch_behavior=checks, by_run=results)


def envelope():
    manifest={}
    for line in (D/'SHA256SUMS').read_text().splitlines():
        h,f=line.split('  ')
        need(valid(h) and f not in manifest and re.fullmatch('[a-zA-Z0-9_.-]+',f), 'manifest row')
        manifest[f]=h
    files=['selected157.json','restore153.zb64','report164.zb64']
    need(set(manifest)=={'README.md','capture.py','verify.py','tests.py','inputs.xz64','publication.patch',
                        'receipts.json','result.json',*files},'manifest set')
    for f,h in manifest.items():
        need(not (D/f).is_symlink() and sha((D/f).read_bytes())==h,f)
    raw=base64.b64decode((D/'inputs.xz64').read_bytes().strip(),validate=True)
    return json.loads(lzma.decompress(raw)),json.loads((D/'receipts.json').read_bytes()),{f:(D/f).read_bytes()for f in files}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--stage',type=Path,help='optional local read-only capture from the audit directory')
    args=parser.parse_args()
    data,rc,files=envelope()
    patch,result=assess(data,rc,files)
    need(patch==(D/'publication.patch').read_text() and result==json.loads((D/'result.json').read_bytes()), 'computed files')
    if args.stage:
        fresh=runpy.run_path(str(D/'capture.py'))['capture'](args.stage.resolve())
        need(fresh==(data,rc,files), 'original receipts')
    print('PASS evidence',ANCHORS[-1][0])
    for key in ['149','157','164']:
        row=result['by_run'][key]
        print(key, str(row['passed'])+'/'+str(row['total']), 'test max exit',row['terminal'])


if __name__=='__main__':
    main()
