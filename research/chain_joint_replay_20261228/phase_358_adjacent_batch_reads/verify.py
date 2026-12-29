"""Verify adjacent F32 capture, the adopted data path and the source delta."""
from pathlib import Path
import struct, base64, hashlib, json, lzma, re, zlib

ROOT=Path(__file__).resolve().parent
DA='trillionnium/crates/trnm-data-availability/src/cell/'
API=DA+'tensor.rs'
MIX=DA+'tensor_tests.rs'
FIXTURE=DA+'release_snapshot/tests.rs'
TEST=DA+'adoption/tests/selected_files.rs'
EXPORT=DA[:-1]+'.rs'
PARENT='b1caebb1cd19d7fc6e841bff9b1c29571df25829'
BASE='29e7c65a8af73df2c650b40e7e0eba790b6f8b39'
TARGET='4e522fd27eb8e3012049c660e66b9c0dc6869919'
SINGLE='cell::tensor_tests::verified_f32_batch_crosses_stream_boundaries_in_one_scan'
SEL='cell::tensor_tests::adjacent_verified_f32_batches_use_one_file_scan'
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
    check(sha(raw)=='f7670035ce287b598a584623b26941e71ec1f3af5b754dfe7ec6731ba3e50278','archive payload')
    d=json.loads(raw)
    check(sha((ROOT/'source.zb64').read_bytes())==d['source_archive'],'source bundle')
    check(sha((ROOT/'batch.patch').read_bytes())==d['patch_hash'],'patch')
    return d,json.loads(zlib.decompress(decode('source.zb64')))

def trees(d,code):
    check((d['head'],d['tree'],d['candidate'])==(PARENT,BASE,TARGET),'source identity')
    check(set(code)==set(d['blobs'])=={API,MIX,TEST,EXPORT},'four changed files')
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
            else:
                result[p+k]=(before,after)
        return result
    diff=delta(BASE,TARGET)
    check(set(diff)==set(code),'unexpected edits')

    for path,text in code.items():
        original=d['fixtures'][path]
        before,after=diff[path]
        check(before==(b'100644',oid(b'blob',original.encode())) and after==(b'100644',oid(b'blob',text.encode())),path+' blob')
        check(after[1]==d['blobs'][path],'candidate object')
    for path,text in d['fixtures'].items():
        h=BASE
        for component in path.split('/'):
            mode,h=obj[h][component]
        check(mode==b'100644' and oid(b'blob',text.encode())==h,'fixture')
    api=code[API]
    old=d['fixtures'][API]
    tail="    pub fn verified_f32_values<'a>("
    check(old[old.index(tail):]==api[api.index(tail):],'old F32 interface')
    def ordered(text,tokens):
        text=re.sub(r'\s+', '', text)
        p=0
        for token in tokens:
            token=re.sub(r'\s+', '', token)
            check(token in text[p:],token)
            p=text.index(token,p)+len(token)
    ordered(api,["struct PendingF32<'a>",'fn verify_reader_impl','let mut window = 0..0;',
        'expected.dtype == CellTensorDTypeV1::F32','selected.elements.end <= (end - start) / 4',
        'start + selected.elements.start * 4..start + selected.elements.end * 4','covered == data_bytes',
        'batch.is_none() || !window.is_empty()', 'let mut buffer = [0; STREAM_BYTES]',
        'read_exact_until(reader, &mut buffer[..length], deadline)', 'hash.update(&buffer[..length])',
        'window.start.max(position)', 'window.end.min(position + length as u64)', 'if lo < hi',
        '&buffer[(lo - position) as usize..(hi - position) as usize]', 'remaining -= length as u64',
        'match reader.read(&mut extra)', 'reader.seek(SeekFrom::End(0))?', 'payload_sha256 == file.payload_sha256',
        'Ok(VerifiedTensorFileLayout'])
    check(api[:api.index('/// Adjacent batches captured')] == old[:old.index('/// TMA1 is')],'unchanged parser')
    ordered(api,['pub struct CellVerifiedF32BatchesV1','pub fn batches(&self,)', 'let bytes = self.bytes.as_slice()',
                 'bytes[start..ends[i]]','chunks_exact(4)','f32::from_le_bytes'])
    ordered(api,['pub const MAX_F32_BATCH_ELEMENTS: u64 = 16_384;', 'pub fn verified_f32_batch',
        'self.capture_f32_ranges(', 'std::slice::from_ref(&elements)', 'Ok((0..bytes.len() / 4).map(move |i|', 'f32::from_le_bytes',
        'pub const MAX_F32_BATCHES: usize = 4;', 'pub fn verified_f32_batches', 'self.capture_f32_ranges(',
        '(range.end - ranges[0].start) as usize * 4', 'check_deadline(deadline)?;', 'Ok(CellVerifiedF32BatchesV1 { bytes, ends })',
        'fn capture_f32_ranges', 'check_deadline(deadline)?;', '(1..=Self::MAX_F32_BATCHES).contains(&ranges.len())',
        'let start = ranges[0].start;', 'let mut stop = start;', 'for range in ranges', 'range.start == stop',
        '(1..=Self::MAX_F32_BATCH_ELEMENTS).contains(&range.end.saturating_sub(range.start))', 'stop = range.end;',
        'let elements = start..stop;', 'let count = stop - start;', 'self.validate()?;', 'require(self.id() == pinned',
        'Vec::with_capacity(count as usize * 4)', 'self.contract.verify_reader_impl::<false, _>(',
        'Some(&mut pending)', 'let bytes = pending.bytes;', 'bytes.len() == count as usize * 4',
        'check_deadline(deadline)?;', 'Ok(bytes)'])
    ordered(code[TEST],['for source in std::iter::once(&file).chain(held.get(index))', 'pin.verify_chunk(', 'verified_f32_values(',
                       'verified_f32_batch(', 'verified_f32_batches(', 'view.tensors().manifest_id(), 0, "weight", &[0..1, 1..2]',
                       'grouped.retained_bytes(), 8', 'grouped.batches().map(|v| v.len()).eq([1, 1])',
                       'grouped.batches().flatten().map(f32::to_bits).eq(resident.map(f32::to_bits))'])
    check("CellVerifiedF32BatchesV1," in code[EXPORT],"export")
    for marker in ('verified_f32_batch(', 'eq([resident[1].to_bits()])','with_adopted_version(','read_exact_at','CellStoreV1::open_read_only','pin.verify_chunk','tensor.read_f32','verified_f32_values(',
                   'assert_eq!(identity(old) == id','CellAdoptionActionV1::Rollback','decoded.map(f32::to_bits).eq','assert_eq!(fs::read(&cache).unwrap(), before)'):
        check(marker in code[TEST],marker)
    for k,h in [('parent',BASE),('after',TARGET)]:
        info=d[k]
        check((info['tree'],info['files'],info['index_only'])==(h,5689,36222),'materialization')
        check(info['lock']=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e','lock')
        check(len(info['missing'])==8 and all(not p.startswith('trillionnium/')for p,h in info['missing']),'input scope')
    check(d['parent']['missing']==d['after']['missing'],'index only')

def commands(d):
    a,b=d['before_roster'].splitlines(),d['after_roster'].splitlines()
    check(a[-1]=='1015 tests, 0 benchmarks' and b[-1]=='1016 tests, 0 benchmarks','test counts')
    check(sha(d['before_roster'])=='8055e965c6d78b6d3940f69fa411abe6f5e69105482675268ae8b4a0e426161e','parent roster')
    extra='cell::tensor_tests::named_f32_view_selects_only_the_dense_f32_values'
    check(d['controls'][:3]==[SINGLE,ADOPT,extra] and d['selector']==SEL and sorted(a[:-2]+[SEL+': test'])==sorted(b[:-2]),'test delta')
    check(d['versions']['rustc'].startswith('rustc 1.95.0 ') and d['fs']=='ext4 259:2','host profile')
    check(d['binary']=='5b4c710708587900343864d2a109c9e83ecdd87c48ffe353269faf31c172c56f','program')
    records={r['log']:r for r in d['commands']}
    check(len(records)==len(d['commands'])==14 and all(r['rc']==0 for r in records.values()),'return codes')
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
        check('test '+name+' ...'in text and 'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1015 filtered out;'in text,'real execution')
    check(len(d['controls'])==6,'control count')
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


def geometry(d,code,text):
    check('const STREAM_BYTES: usize = 64 * 1024;'in code[API],'scan buffer')
    check('fs::write(&path, raw).unwrap();'in code[MIX]and 'bytes: fs::File::open(&path)' in code[MIX],'actual file')
    check('let start = 16_383;'in code[MIX]and 'values.all(|x| x.to_bits() == 0)'in code[MIX],'bounds')
    check('verified_f32_batch(pinned, 0, "a", 1..2, &mut file' in code[MIX],'mixed reader')
    header=re.search(r'r#"(.*?100000.*?400000.*?)"#',d['fixtures'][MIX]).group(1)
    spec=json.loads(header)['weight']
    data_size=spec['data_offsets'][1]
    check(data_size==400000 and spec['shape']==[100000]and spec['dtype']=='F32','input shape')
    wire=8+((len(header)+7)//8)*8+data_size
    count_groups,count,separate,combined,payload,capacity,chunk=map(int,re.search(
        r'F32_GROUPS batches=(\d+) elements=(\d+) separate=(\d+) combined=(\d+) retained=(\d+) capacity=(\d+) requested=(\d+)',text).groups())
    check(combined==wire==400080 and count_groups==4 and separate==wire*count_groups and
          chunk==65536 and count==16384 and payload==capacity==count_groups*count*4,'physical file')
    check('let start = count - 1 + i as u64 * count;' in code[MIX],'range progression')
    start=(count-1)*4
    end=start+payload
    occupied=[]
    for p in range(0,data_size,chunk):
        a=max(p,start)
        b=min(p+chunk,data_size,end)
        if a<b:
            occupied.append([a,b])
    check(occupied==[[65532,65536],[65536,131072],[131072,196608],[196608,262144],[262144,327676]],'retained slices')
    check(sum(b-a for a,b in occupied)==4*count*count_groups,'coverage')
    result=[[(count-1)+i*count,(count-1)+(i+1)*count]for i in range(count_groups)]
    check(result[-1][1]<=spec['shape'][0] and result[0][0]*4==start and result[-1][1]*4==end,'bounds')
    return dict(file_bytes=wire,separate_read_bytes=separate,grouped_read_bytes=combined,
                saved_read_bytes=separate-combined,saved_read_fraction=(separate-combined)/separate,
                max_read_request=chunk,flat_element_ranges=result,intersections_data_relative_bytes=occupied,
                retained_bytes=payload,capacity_bytes=capacity,stream_plus_retained_bytes=chunk+capacity)

def review(d,code):
    trees(d,code)
    r=commands(d)
    last=observations(r['final-reg-1.log']['text'],d['fixtures'][FIXTURE])
    check('F32_BATCH source=file file=400080 requested=65536 elements=16384'in r['final-reg-0.log']['text'],'single batch control')
    geometry(d,code,r['final-native.log']['text'])
    return last

if __name__=='__main__':
    d,code=load()
    print(json.dumps(dict(tree=TARGET,selector=SEL,observations=review(d,code),
       batch=geometry(d,code,commands(d)['final-native.log']['text'])),sort_keys=True,indent=2))
