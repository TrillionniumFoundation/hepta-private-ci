"""Verify two F32 data paths and the source delta."""
from pathlib import Path
import struct, base64, hashlib, json, lzma, re, zlib

ROOT=Path(__file__).resolve().parent
DA='trillionnium/crates/trnm-data-availability/src/cell/'
API=DA+'tensor.rs'
MIX=DA+'tensor_tests.rs'
BOUND=DA+'adoption_boundary/tests.rs'
FIXTURE=DA+'release_snapshot/tests.rs'
TEST=DA+'adoption/tests/selected_files.rs'
PARENT='23df6c2f4dd36052c767390dbe6e566ee7005c36'
BASE='c9545dcf488403f5c1b5177703973a0a122046d8'
TARGET='15ace45f64b5473bf3adcfa4fadc426062ee2c63'
SEL='cell::adoption::tests::selected_files::verified_f32_files_match_adopted_resident_values_across_rollback'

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
    check(sha(raw)=='9de91bc181959907213d78b82cd1debb1ae6ce732da9d33eb6dc781222f89490','archive payload')
    d=json.loads(raw)
    check(sha((ROOT/'source.zb64').read_bytes())==d['source_archive'],'source bundle')
    check(sha((ROOT/'typed-files.patch').read_bytes())==d['patch_hash'],'patch')
    return d,json.loads(zlib.decompress(decode('source.zb64')))

def trees(d,code):
    check((d['head'],d['tree'],d['candidate'])==(PARENT,BASE,TARGET),'source identity')
    check(set(code)==set(d['blobs'])=={API,MIX,BOUND,TEST},'four changed files')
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
    i=api.index('    /// Verify a dense file against a TMA1 pin')
    j=api.index('    pub fn encode(',i)
    check(api[:i]+api[j:]==d['fixtures'][API],'library addition only')
    for marker in ('require(self.id() == pinned','verify_reader_layout(', 'CellTensorDTypeV1::F32','Cursor::new(bytes)','check_deadline(deadline)?','chunks_exact(4)','f32::from_le_bytes'):
        check(marker in api[i:j],marker)
    for marker in ('with_adopted_version(','read_exact_at','CellStoreV1::open_read_only','pin.verify_chunk','tensor.read_f32','verified_f32_values(',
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
    check(a[-1]=='1012 tests, 0 benchmarks' and b[-1]=='1014 tests, 0 benchmarks','test counts')
    check(sha(d['before_roster'])=='9f9f69c60f904dec1004b9a6b3f61ac7aba3ecbe13cb60e01b19ea2dd532d8be','parent roster')
    extra='cell::tensor_tests::named_f32_view_selects_only_the_dense_f32_values'
    check(d['controls'][0]==extra and d['selector']==SEL and sorted(a[:-2]+[SEL+': test',extra+': test'])==sorted(b[:-2]),'test delta')
    check(d['versions']['rustc'].startswith('rustc 1.95.0 ') and d['fs']=='ext4 259:2','host profile')
    check(d['binary']=='061677e296eb1aa1d3c20f106873243d9eb975b75017efd132b89df12b947ffd','program')
    records={r['log']:r for r in d['commands']}
    check(len(records)==len(d['commands'])==19 and all(r['rc']==0 for r in records.values()),'return codes')
    for k in ('base-dev','first-staged','final-staged'):
        check(json.loads(records[k+'.log']['text'])['result']=='PASS','preflight')
    for arm in ('first','final'):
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
        check('test '+name+' ...'in text and 'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1013 filtered out;'in text,'real execution')
    check(len(d['controls'])==5,'control count')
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

def review(d,code):
    trees(d,code)
    r=commands(d)
    last=observations(r['final-native.log']['text'],d['fixtures'][FIXTURE])
    first=observations(r['first-native.log']['text'].replace(' count=',' bytes='),d['fixtures'][FIXTURE])
    check(last==first and d['intermediate']['tree']!=TARGET,'separate initial run')
    return last

if __name__=='__main__':
    d,code=load()
    print(json.dumps(dict(tree=TARGET,selector=SEL,observations=review(d,code)),sort_keys=True,indent=2))
