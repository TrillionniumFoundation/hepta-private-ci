"""Verify local TCA1 file observations and a two-file Unix test delta."""
from pathlib import Path
import base64, hashlib, json, lzma, re, zlib

ROOT=Path(__file__).resolve().parent
DA='trillionnium/crates/trnm-data-availability/src/cell/'
MOD=DA+'adoption/tests.rs'
TEST=DA+'adoption/tests/selected_files.rs'
PARENT='2881e99bc7ba822ef4abeb30efca517dcc3b97b7'
BASE='c921d023ee14c019c676a5ed604606614430c7db'
TARGET='c9545dcf488403f5c1b5177703973a0a122046d8'
SEL='cell::adoption::tests::selected_files::read_only_handles_follow_adoption_and_rollback'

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
    check(sha(raw)=='acceea1702f56aa2bb372072835d3accc7e504616c6878cc1e4a2eb8dee56adf','archive payload')
    d=json.loads(raw)
    check(sha((ROOT/'source.zb64').read_bytes())==d['source_archive'],'source bundle')
    check(sha((ROOT/'selected-files.patch').read_bytes())==d['patch_hash'],'patch')
    return d,json.loads(zlib.decompress(decode('source.zb64')))

def trees(d,code):
    check((d['head'],d['tree'],d['candidate'])==(PARENT,BASE,TARGET),'source identity')
    check(set(code)==set(d['blobs'])=={MOD,TEST},'two test files')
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
    check(diff[TEST][0] is None,'file must be new')
    old=code[MOD].replace('mod retention;\n#[cfg(unix)]\nmod selected_files;', 'mod retention;')
    check(old!=code[MOD] and diff[MOD][0]==(b'100644',oid(b'blob',old.encode())),'module insertion')
    for p,s in code.items():
        h=oid(b'blob',s.encode())
        check(diff[p][1]==(b'100644',h) and d['blobs'][p]==h,'candidate blob')
    for path,s in d['fixtures'].items():
        h=BASE
        for component in path.split('/'):
            mode,h=obj[h][component]
        check(mode==b'100644'and oid(b'blob',s.encode())==h,'fixture '+path)
    for k,tree,n in (('parent',BASE,5688),('after',TARGET,5689)):
        info=d[k]
        check((info['tree'],info['files'],info['index_only'])==(tree,n,36222),'index')
        check(info['lock']=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e','lock')
        check(len(info['missing'])==8 and all(not path.startswith('trillionnium/')for path,h in info['missing']),'index-only inputs')
    check(d['parent']['missing']==d['after']['missing'],'materialization')
    return old

def commands(d):
    a,b=d['before_roster'].splitlines(),d['after_roster'].splitlines()
    check(a[-1]=='1011 tests, 0 benchmarks' and b[-1]=='1012 tests, 0 benchmarks','test counts')
    check(d['selector']==SEL and sorted(a[:-2]+[SEL+': test'])==sorted(b[:-2]),'test delta')
    check(d['versions']['rustc'].startswith('rustc 1.95.0 ')and d['fs']=='ext4 259:2','toolchain')
    check(d['binary']=='a31cff51af22894f1874a152029d8d45686a7f0d7b403eceba9bf05a37c29360','program')
    records={row['log']:row for row in d['commands']}
    check(len(records)==len(d['commands'])==12 and all(r['rc']==0 for r in records.values()),'return codes')
    for k in ('parent-dev','first-staged'):
        check(json.loads(records[k+'.log']['text'])['result']=='PASS','preflight')
    for k in ('base-build','first-build','first-lint'):
        cmd=records[k+'.log']['cmd']
        check(all(flag in cmd for flag in ('--offline','--locked','--lib','-j','1','trnm-data-availability')),'build flags')
    check(records['first-lint.log']['cmd'][-3:]==['--','-D','warnings'],'strict lint')
    check(records['first-check.log']['cmd'][-1]=='--check','format')
    for i,name in enumerate([SEL]+d['controls']):
        row=records['first-native.log'if not i else 'control-'+str(i-1)+'.log']
        text=row['text']
        check(row['cmd'][1:]==[name,'--exact','--nocapture','--test-threads=1'],'selector')
        check(sha(text)==row['sha256']and len(text.encode())==row['bytes'],'native log')
        check('test '+name+' ...'in text and 'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1011 filtered out;'in text,'real execution')
    return records['first-native.log']['text']

def observations(log):
    events=[dict(z.split('=',1)for z in payload.split())for payload in re.findall(r'ADOPTED_FILE ([^\n]+)',log)]
    check(len(events)==3,'receipt count')
    def seq(key):
        return [v[key]for v in events]
    check(seq('revision')==['1','2','3']and seq('generation')==['2','3','2'],'journal')
    check(seq('runtime_generation')==['1']*3 and len(set(seq('runtime')))==1,'frozen environment')
    check(seq('held')==['0','1','2'] and seq('reread')==['false','false','true'],'open handle order')
    for k in ('version','content','manifest','payload'):
        a,b,last=seq(k)
        check(a==last and a!=b,'round trip '+k)
    for k,n in [('runtime',64),('version',128),('content',128),('manifest',64),('payload',64)]:
        check(all(re.fullmatch('[0-9a-f]{'+str(n)+'}',x)for x in seq(k)),k+' shape')
    original=bytes((21+i%251)%256 for i in range(32769))
    revised=bytes([81])*32769
    check(seq('bytes')==['32769']*3 and seq('payload')==list(map(sha,[original,revised,original])),'fixture byte check')
    return events

def review(d,code):
    old=trees(d,code)
    check('successor(&store, &anchor, 81)'in old,'candidate seed')
    original=d['fixtures'][DA+'version/tests.rs']
    check('seed.wrapping_add((i % 251) as u8)'in original and '21,\n            "base.bin"'in original,'original fixture')
    check('vec![seed; 32769]'in d['fixtures'][DA+'adoption_boundary/tests.rs'],'candidate fixture')
    test=code[TEST]
    for token in ('OFlags::RDONLY','meta.dev(), meta.ino()','with_selected_guard','open_read_only','verify_cached','pin.verify_manifest',
                  'identity(prior) == id','file.read_exact_at','pin.verify_chunk','fs::read(&cache).unwrap(), before','CellAdoptionActionV1::Rollback'):
        check(token in test,'function boundary '+token)
    return observations(commands(d))

if __name__=='__main__':
    d,code=load()
    print(json.dumps(dict(tree=TARGET,selector=SEL,observations=review(d,code)),sort_keys=True,indent=2))
