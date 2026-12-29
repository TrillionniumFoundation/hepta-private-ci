"""Verify cold process F32 capture, the adopted data path and the source delta."""
from pathlib import Path
import struct, base64, hashlib, json, lzma, re, zlib

ROOT=Path(__file__).resolve().parent
DA='trillionnium/crates/trnm-data-availability/src/cell/'
API=DA+'tensor.rs'
PROCESS=DA+'adoption/tests/selected_files/process.rs'
FIXTURE=DA+'release_snapshot/tests.rs'
TEST=DA+'adoption/tests/selected_files.rs'
LOADER=DA+'release_snapshot.rs'
PARENT='be3cd7c404918897d789106458623f90a126c6f7'
BASE='4e522fd27eb8e3012049c660e66b9c0dc6869919'
TARGET='e72ef809bce72ef4d52233447f89414a33c11798'
SEL='cell::adoption::tests::selected_files::process::fresh_process_consumes_adjacent_batches_after_each_choice'
GROUP='cell::tensor_tests::adjacent_verified_f32_batches_use_one_file_scan'
ADOPT='cell::adoption::tests::selected_files::verified_f32_files_match_adopted_resident_values_across_rollback'

def check(condition,field):
    if not condition:
        raise ValueError(field)

def sha(v):
    return hashlib.sha256(v.encode() if isinstance(v,str) else v).hexdigest()

def oid(kind,b):
    return hashlib.sha1(kind+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()

def decode(name):
    return base64.b64decode((ROOT/name).read_bytes().strip(),validate=True)

def load():
    raw=lzma.decompress(decode('inputs.xz64'))
    check(sha(raw)=='c2f4d5add6c887b25aef2025e1edd5ce41dea738e4901520589696e7fc1a709e','archive payload')
    d=json.loads(raw)
    check(sha((ROOT/'source.zb64').read_bytes())==d['source_archive'],'source bundle')
    check(sha((ROOT/'batch.patch').read_bytes())==d['patch_hash'],'patch')
    return d,json.loads(zlib.decompress(decode('source.zb64')))

def trees(d,code):
    check((d['head'],d['tree'],d['candidate'])==(PARENT,BASE,TARGET),'source identity')
    check(set(code)==set(d['blobs'])=={PROCESS,TEST},'two changed files')
    obj={}
    for h,v in d['objects'].items():
        s=base64.b64decode(v,validate=True)
        check(oid(b'tree',s)==h,'tree object')
        entries={}
        while s:
            mode,s=s.split(b' ',1)
            name,s=s.split(b'\0',1)
            name=name.decode()
            check(name not in entries and '/' not in name and len(s)>=20,'tree entry')
            entries[name]=(mode,s[:20].hex())
            s=s[20:]
        obj[h]=entries
    def delta(a,b,p=''):
        result={}
        for k in obj[a].keys()|obj[b].keys():
            before=obj[a].get(k)
            after=obj[b].get(k)
            if before==after: continue
            if before and after and after[0]==before[0]==b'40000':
                result.update(delta(before[1],after[1],p+k+'/'))
            elif before is None and after[0]==b'40000':
                check(p+k==PROCESS.rsplit('/',1)[0] and list(obj[after[1]])==['process.rs'],'new test folder')
                result[PROCESS]=(None,obj[after[1]]['process.rs'])
            else:
                result[p+k]=(before,after)
        return result
    diff=delta(BASE,TARGET)
    check(set(diff)==set(code),'unexpected edits')

    for path,text in code.items():
        original=d['fixtures'].get(path)
        before,after=diff[path]
        check(before==(None if path==PROCESS else (b'100644',oid(b'blob',original.encode()))) and after==(b'100644',oid(b'blob',text.encode())),path+' blob')
        check(after[1]==d['blobs'][path],'candidate object')
    for path,text in d['fixtures'].items():
        h=BASE
        for component in path.split('/'):
            mode,h=obj[h][component]
        check(mode==b'100644' and oid(b'blob',text.encode())==h,'fixture')
    check(code[TEST]==d['fixtures'][TEST].replace('fn identity(file:', 'mod process;\n\nfn identity(file:'),'test module only')
    def ordered(text,tokens):
        text=re.sub(r'\s+', '', text)
        p=0
        for token in tokens:
            token=re.sub(r'\s+', '', token)
            check(token in text[p:],token)
            p=text.index(token,p)+len(token)
    ordered(d['fixtures'][LOADER],['pub fn with_adopted_version','self.with_local(task, current',
             'choice.owner.with_selected_commitment_guard','self.with_local(task, current, consume)'])
    ordered(d['fixtures'][API],['pub fn verified_f32_batches', 'self.capture_f32_ranges', 'check_deadline(deadline)?;',
             'Ok(CellVerifiedF32BatchesV1 { bytes, ends })','fn capture_f32_ranges', 'self.contract.verify_reader_impl',
             'let bytes = pending.bytes;', 'bytes.len() == count as usize * 4','check_deadline(deadline)?;', 'Ok(bytes)'])
    ordered(code[PROCESS],['impl Read for SelectedFile','self.file.read(buf)?','copy_from_slice(&buf[..n])','self.used += n;',
             'fn consume_in_child','CellReleaseSnapshotV1::decode_pinned(', 'CellAdoptionOwnerV1::open(', 'assert_eq!(current, floor)',
             'let selected = current.selected()', 'CellReleaseSnapshotV1::decode_pinned(', 'owner_pin("TRNM_TEST_F32_SNAPSHOT")',
             'CellStoreV1::open_read_only', 'session(1)', 'content.verify_cached(', 'prepare_cached_release_snapshot(',
             'admit_local_release_snapshot(', 'with_adopted_version(', 'view.version().commitment(), selected', 'File::open(',
             'identity(&file)', 'pin_for_owner(', 'verified_f32_batches(', 'view.tensors().manifest_id()', '&[0..1, 1..2]',
             'source.used, source.chunk.len()', 'pin.verify_chunk(base.manifest, 0, &source.chunk)',
             'grouped.batches().enumerate()', 'Instant::now() < end', 'output[i] = batch.next().unwrap().to_bits()',
             'tensor.read_f32(', 'Instant::now() < end', 'reader.snapshot().unwrap(), current', 'F32_CHILD',
             'fn fresh_process_consumes_adjacent_batches_after_each_choice', 'consume_in_child(', 'fixture()', 'swapped_release',
             'materialize_until', 'drop(store)', '[0usize, 1, 0, 1]', 'CellAdoptionActionV1::Rollback', 'writer.decide(',
             'drop(writer)', '0..=u8::from(step == 2)', 'Command::new(env::current_exe().unwrap())', '.args([SELECTOR, "--exact"',
             '.env(FLOOR, hex::encode(floor.encode()))', 'child.id()', 'assert_ne!(pid, std::process::id())','child.wait_with_output()',
             'output.status.success()', 'log.matches("F32_CHILD ").count(), 1', 'F32_CHILD {pid}', 'F32_COLD task={task}',
             'fs::read(&cache).unwrap(), before', 'CellAdoptionOwnerV1::open(', 'writer.snapshot().unwrap(), floor'])
    for k,h in [('parent',BASE),('after',TARGET)]:
        info=d[k]
        check((info['tree'],info['files'],info['index_only'])==(h,5689 if k=='parent' else 5690,36222),'materialization')
        check(info['lock']=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e','lock')
        check(len(info['missing'])==8 and all(not p.startswith('trillionnium/')for p,h in info['missing']),'input scope')
    check(d['parent']['missing']==d['after']['missing'],'index only')

def commands(d):
    a,b=d['before_roster'].splitlines(),d['after_roster'].splitlines()
    check(a[-1]=='1016 tests, 0 benchmarks' and b[-1]=='1017 tests, 0 benchmarks','test counts')
    check(sha(d['before_roster'])=='633c7c238af0fcc9eb38139ee89173f2ce06baa1108a303233f4907c89fc2f6e','parent roster')
    extra='cell::adoption::tests::selected_files::read_only_handles_follow_adoption_and_rollback'
    readopt='cell::adoption::tests::a_retained_child_can_be_explicitly_readopted_after_rollback_at_a_new_revision'
    check(d['controls']==[GROUP,ADOPT,extra,readopt] and d['selector']==SEL and sorted(a[:-2]+[SEL+': test'])==sorted(b[:-2]),'test delta')
    check(d['versions']['rustc'].startswith('rustc 1.95.0 ') and d['fs']=='ext4 259:2','host profile')
    check(d['binary']=='71f17511c9cdc00b69be894bb00f75fa26d54a7b9133be5b06e5a8b7b289c4ea','program')
    records={r['log']:r for r in d['commands']}
    check(len(records)==len(d['commands'])==12 and all(r['rc']==0 for r in records.values()),'return codes')
    for k in ('base-dev','final-staged'):
        check(json.loads(records[k+'.log']['text'])['result']=='PASS','preflight')
    for arm in ('final',):
        for k in ('build','lint'):
            cmd=records[arm+'-'+k+'.log']['cmd']
            check(all(flag in cmd for flag in ('--offline','--locked','--lib','-j','1','trnm-data-availability')),'build flags')
        check(records[arm+'-lint.log']['cmd'][-3:]==['--','-D','warnings'],'strict lint')
        check(records[arm+'-check.log']['cmd'][-1]=='--check','format')
    for i,name in enumerate([SEL]+d['controls']):
        row=records['final-native.log'if not i else 'final-reg-'+str(i-1)+'.log']
        text=row['text']
        check(row['cmd'][1:]==[name,'--exact','--nocapture','--test-threads=1'],'selector')
        check(sha(text)==row['sha256']and len(text.encode())==row['bytes'],'native log')
        check('test '+name+' ...'in text and 'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1016 filtered out;'in text,'real execution')
    check(len(d['controls'])==4,'control count')
    return records

def observations(log,fixture):
    events=[dict(z.split('=',1)for z in payload.split())for payload in re.findall(r'ADOPTED_F32 ([^\n]+)',log)]
    check(len(events)==3,'events')
    def seq(key):
        return [v[key]for v in events]
    check(seq('revision')==['1','2','3']and seq('generation')==['2','3','2'],'journal')
    check(len(set(seq('runtime')))==1,'environment')
    check(seq('old')==['false','false','true'],'old reader')
    for k in ('version','payload'):
        a,b,last=seq(k)
        check(a==last and a!=b,'round trip '+k)
    for k,n in [('runtime',64),('version',128),('payload',64)]:
        check(all(re.fullmatch('[0-9a-f]{'+str(n)+'}',x)for x in seq(k)),k+' shape')
    header=re.search(r'fn dense_file\(\).*?let header = br#"(.*?)"#;',fixture,re.S).group(1).encode()
    check(json.loads(header)=={'weight':dict(dtype='F32',shape=[2],data_offsets=[0,8])},'dense header')
    check('for value in [1.25f32, -2.0]'in fixture,'base vector')
    for item,values in zip(events,[(1.25,-2.0),(-2.0,1.25),(1.25,-2.0)]):
        data=struct.pack('<ff',*values)
        file=struct.pack('<Q',len(header))+header+data
        check(len(file)==int(item['bytes'])==75 and sha(file)==item['payload'],'fixture content')
        check(item['bits']==','.join('%08x'%x for x in struct.unpack('<II',data)),'exact F32')
    return events



def cold(d,text,prior):
    events=[dict(z.split('=',1)for z in payload.split())for payload in re.findall(r'F32_COLD ([^\n]+)',text)]
    check(len(events)==5,'children')
    def seq(key):
        return [v[key]for v in events]
    check(seq('task')==['2','4','6','7','8'],'fresh tasks')
    check(seq('revision')==['1','2','3','3','4'],'floor order')
    check(len(set(seq('history')))==4 and seq('history')[2]==seq('history')[3] and
          all(re.fullmatch('[0-9a-f]{128}',h)for h in seq('history')),'journal history')
    source=d['fixtures'][FIXTURE]
    rules=re.search(r'const RULES: &\[u8\] = br#"(.*?)"#;',source).group(1).encode()
    runtime=re.search(r'b"(.*?)",\s*"runtime.bin"',source).group(1).encode()
    token_literal=re.search(r'b("(?:[^"\\]|\\.)*"),\s*"tokenizer.json"',source).group(1)
    token=json.loads(token_literal).encode()
    size=int(prior[0]['bytes'])
    files=[size,len(rules),len(token),len(runtime)]
    check(files==[75,64,27,21] and '.chunks(16384)' in source,'contents')
    chunks=sum((n+16383)//16384 for n in files)
    for row,index in zip(events,[0,1,2,2,1]):
        for name in ('generation','version','payload','bits'):
            check(row[name]==prior[index][name],'same selection '+name)
        check(int(row['read'])==size and int(row['retained'])==8,'selected file')
        check(int(row['reserved'])==sum(files) and int(row['chunks'])==chunks,'cache reservation')
    check({k:v for k,v in events[2].items() if k!='task'}==
          {k:v for k,v in events[3].items() if k!='task'},'same revision')
    return events

def review(d,code):
    trees(d,code)
    r=commands(d)
    prior=observations(r['final-reg-1.log']['text'],d['fixtures'][FIXTURE])
    check('F32_GROUPS batches=4 elements=16384 separate=1600320 combined=400080 retained=262144 capacity=262144 requested=65536'
          in r['final-reg-0.log']['text'],'group control')
    return cold(d,r['final-native.log']['text'],prior)

if __name__=='__main__':
    d,code=load()
    events=review(d,code)
    print(json.dumps(dict(tree=TARGET,selector=SEL,observations=events,
        selected_file_read_bytes=sum(int(e['read'])for e in events),
        reserved_cache_bytes=sum(int(e['reserved'])for e in events),
        reserved_cache_chunks=sum(int(e['chunks'])for e in events),
        decoded_elements=sum(int(e['retained'])//4 for e in events)),sort_keys=True,indent=2))
