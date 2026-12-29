"""Read-only reconstruction for the local 131-point diagnostic.

No compilation, libtest execution, trial launch, or journal modifications.
Use /usr/bin/python3 -IBS validate131.py {status|deep|capture|report} BASE DRIVER [PIN]
with the four hash-pinned modules in this directory. Requires Python >=3.11.
For deep, capture and report, supply the independent package digest from the seal.
The default build receipt tags are c c. Optional CLI_TAG TEST_TAG may follow PIN.
"""
import hashlib,json,os,re,sys,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
SOURCE='baaeff95b54b626647a57da1eaa26b810672ba65'
DEPS={
    "audit.py": "a1c97cb419f02a6c6d411d3cf4c284273147faf3bc7f1dc35322da4259a63cb1",
    "cache.py": "c2d17b744a525f54544f061e07b454c346c8cf0362a7f0812a5227e355383bb4",
    "replay.py": "69dffc67d24b1c1fb991365b89fc4b8b210579364f6241706106d19ab9940b11",
    "pressure.py": "34fc0802548b407f1c156cadae8abaa30bf22c980142a1961ed80d74bdd0f365"
}
OVERLAY={
    "apps/hepta-ui-shared/chat_transport.rs": "c878e1ec581247f92c5c5db2c6ff1f4bb537b83153ed1b2dda52ca249bc282d5",
    "docs/modules/MODULES.json": "be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5",
    "codex-rs/hepta-agentd/Cargo.toml": "7195a20afcc1d05214f5a2ac6f81a594b63cc30c33c6b04d7398e7129fdb70de",
    "codex-rs/hepta-agentd/src/authbus_dispatch_tests.rs": "41fbff6e026f5d8a649599473194b9962a4cd9764c24b3d5811dfe3646298193",
    "codex-rs/hepta-agentd/src/objective_empty_schema_tests.rs": "0c499299d0327ba11fdf74697dc340bdb30772d32666fb9328f819644b8aff55",
    "codex-rs/hepta-agentd/src/objective_published_commit_tests.rs": "a51f09f4d015afb29b86600062b567b101a81b2c0254b4f7dfb048c20fa1d644",
    "codex-rs/hepta-agentd/src/objective_published_sample_tests.rs": "3132290d273f7afdedbd80567fabc605a423f49a1e12dafbec825d4914025f35",
    "codex-rs/hepta-agentd/src/objective_published_terminal_tests.rs": "db709dde24bc4668c889bc66db6e9feb08d67454b29c3df0066e6931c337f619",
    "justfile": "74f869224eba12fc4212b043428e7f5b35b551d26f5b06161c25d8aca525f124",
    "scripts/just-shell.py": "444d6b328d44abf6453b77b6acce2a0c881fc162ff30b20f352c85067797fbe9",
    "scripts/run-nextest.py": "45c4e35d1ff24840d9e1e05331af0b89475bfe1aec3231afc56fecb8cea66127"
}
HISTORICAL_ACCEPT='060916d6cb28dbd4416fee4f5b8ed525377238b6f1891f98e3f637675cfac306'
CASES='c75a0d4debf522d0940c4c3608e7aca7ce41f9e889461fa8c76d9330710de7c0'
EMIT=('codex-hepta-agentd','authbus_dispatch::tests::empty_schema::reg130::fresh_batch_transport')
def check(cond,why):
    if not cond:raise ValueError(why)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def file_ok(p):
    return p.resolve()==p and p.is_file()
def obj(p,limit=4194304):
    check(file_ok(p) and p.stat().st_size<=limit,'invalid file or size')
    return p.read_bytes()
def sid(cases):
    return sha(json.dumps(sorted(cases),separators=(',',':')).encode())
def fullhex(s):
    return isinstance(s,str) and bool(re.fullmatch(r'[0-9a-f]{64}',s))
def directory(p):
    check(p.is_dir() and p.resolve()==p,'invalid directory')
    return p
def scripts(protocol):
    directory(protocol)
    check(all(file_ok(p) and p.suffix in ('.py','.json','.rs') for p in protocol.iterdir()),'unexpected protocol file')
    mp={p.name:sha(obj(p)) for p in protocol.iterdir() if p.suffix in ('.py','.json','.rs') and p.name!='pin130.json'}
    check(len(mp)==29 and sha(replay.wire(mp))==replay.PROTOCOL,'protocol')
    return mp
def scan(root,driver):
    directory(root)
    check(sha(obj(driver))==replay.DRIVER,'driver')
    check(sha(obj(root/'.cargo/config.toml'))==replay.PROFILE,'signedcheck profile')
    for f,h in OVERLAY.items():
        check(sha(obj(root/f))==h,'candidate source')
    scripts(root/'protocol')
    receipt=obj(root/'cache-check.json')
    r=json.loads(receipt)
    c=r['copy']
    prior=r['source']
    check(r['candidate']==replay.TRIAL and prior['revision']==cache.PRIOR and
          prior['pin']==cache.PIN and prior['profile']==cache.PROFILE and
          prior['cli']==cache.CLI and prior['program']==cache.UNIT and
          prior['archive']==cache.ARCHIVE and prior['binaries']==25,'cache source')
    check(c['shared_files']==0 and c['same_device'] is True and c['quarantined']>=25 and
          c['free_after']>cache.FREE and c['distinct_files']>0,'cache copy')
    return dict(cache_sha=sha(receipt),driver=replay.DRIVER,protocol=replay.PROTOCOL,
                trial=replay.TRIAL,profile=replay.PROFILE,cache_at_copy=c)
def builds(root,tags):
    logs=directory(root/'isolated_logs')
    out={}
    for mode,tag in zip(('cli','suite'),tags,strict=True):
        check(re.fullmatch('[a-zA-Z0-9]{1,24}',tag),'build tag')
        stem=logs/(mode+'_'+tag)
        receipt=obj(stem.with_suffix('.json'))
        meta=json.loads(receipt)
        log=obj(stem.with_suffix('.log'),16<<20)
        check(meta['mode']==mode and meta['exit']==0 and meta['elapsed_ns']>0 and
              meta['candidate']==replay.TRIAL and meta['profile']==replay.PROFILE and
              fullhex(meta['cli']) and meta['package_gate'] is False and
              meta['log']==sha(log),'build receipt')
        out[mode+'_receipt']=sha(receipt)
        out[mode+'_log']=sha(log)
        if mode=='cli':out['cli']=meta['cli']
    check(out['cli']==meta['cli'],'CLI changed during suite')
    xml=obj(stem.with_suffix('.xml'),16<<20)
    check(sha(xml)==meta['junit'],'JUnit')
    address=meta['junit_relative']
    check(address in ('codex-rs/target/nextest/local/junit.xml','trial130Build/nextest/local/junit.xml')
          and meta['before_junit'].get(address)!=meta['junit'],'fresh JUnit')
    cases=list(ET.fromstring(xml).iter('testcase'))
    tested={(e.attrib['classname'],e.attrib['name']) for e in cases}
    check(len(cases)==len(tested)==479 and EMIT in tested and sid(tested)==CASES,'case map')
    check(all(e.find(k) is None for e in cases for k in ('failure','error','skipped')),'JUnit disposition')
    hist=json.loads(obj(root/'protocol/reg119_suite.json'))
    check(sid(tested-{EMIT})==hist['cases'] and len(hist['ignored'])==13,'prior test set')
    text=log.decode()
    rows=re.findall(r'^ *PASS +\[ *[0-9.]+s\] +\( *([0-9]+)/479\) +(\S+) +(\S+) *$',text,re.M)
    check(len(rows)==479 and {int(i) for i,_,_ in rows}==set(range(1,480)) and
          {(k,t) for _,k,t in rows}==tested,'PASS sequence')
    summaries=[s.strip() for s in text.splitlines() if s.strip().startswith('Summary [')]
    check(len(summaries)==1 and re.search(r'479 tests run: 479 passed(?: \([1-9][0-9]* slow\))?, 13 skipped$',summaries[0])
          and not re.search(r'^ *(?:FAIL|TRY [0-9]+|RETRY) ',text,re.M),'nextest summary or retry')
    out.update(tests=479,skipped=13,cases=CASES,junit=sha(xml),log=sha(log))
    return out,{c for c,n in tested}
def package(root,pin,build,labels):
    check(fullhex(pin),'expected package seal digest')
    info=replay.setup(root,pin)
    check(info['previous_tree']==cache.PUBLIC and
          info['helper']==OVERLAY['codex-rs/hepta-agentd/src/objective_empty_schema_tests.rs'] and
          all(info[k]==build[k] for k in ('cases','log','junit','cli')),'build/package mismatch')
    inv=info['inventory']
    check(len(inv)==25 and set(inv)==labels and
          len({v[0] for v in inv.values()})==25 and
          inv['codex-hepta-agentd']==[info['program'],info['unit']],'test inventory')
    for label,(name,h) in inv.items():
        stem=label.split('::')[-1].replace('-','_')
        check(re.fullmatch('[a-z_0-9]+',stem) and re.fullmatch(stem+'-[a-f0-9]{16}',name)
              and fullhex(h),'test binary')
    archive=root/'protocol-only.zip'
    digest=sha(obj(archive))
    with zipfile.ZipFile(archive,'r') as f:
        names=['protocol/'+x for x in sorted([*info['scripts'],'pin130.json'])]
        check(names==f.namelist(),'archive names')
        for name in names:
            raw=obj(root/name)
            check(f.getinfo(name).file_size==len(raw) and f.read(name)==raw,'archive payload')
    return dict(pin=pin,unit=info['unit'],binaries=len(inv),inventory_sha=cache.digest(inv),
                archive=digest),info
def binaries(old,root,info,cache_sha):
    # Frozen cache "verify" checks both git trees and hashes the previous
    # installation, logs, profile, CLI and all 25 prior libtest programs.
    v=cache.main('verify',old,root)
    check(v['old_verified'] and v['cache_receipt']==cache_sha,'previous installation')
    oldpin=replay.get(old/'protocol/pin130.json')
    files={'codex':info['cli'],**{'deps/'+k:h for k,h in info['inventory'].values()}}
    prior=['codex']+['deps/'+k for k,h in oldpin['inventory'].values()]
    stats={(q.st_dev,q.st_ino) for p in prior for q in [(old/cache.BUILD/p).stat()]}
    for part,h in files.items():
        path=root/cache.BUILD/part
        check(cache.file_sha(path)==h and (path.stat().st_dev,path.stat().st_ino) not in stats,'binary integrity')
    check(info['unit']!=cache.UNIT,'prior test executable')
    return dict(source_verified=True,old_logs_verified=True,candidate_binaries_verified=len(files),
                inventory_source='sealed libtest listing and file digests',separate_from_old=True)
def prefix(journal):
    if not journal.exists() and not journal.is_symlink():return 0
    directory(journal)
    names={p.name for p in journal.iterdir()}
    labels=['LocalTrial%02d'%i for i in range(len(replay.ORDER))]
    n=sum(s+'.checked' in names for s in labels)
    expected={'actor','scorer'}|{s+'.'+t for s in labels[:n] for t in ('checked','relay','intent')}
    check(n>0 and names==expected,'stop: occupied or incomplete series, no retry')
    for role in ('actor','scorer'):
        folder=directory(journal/role)
        check({d.name for d in folder.iterdir()}==set(labels[:n]),'noncontiguous role journal')
        for name in labels[:n]:
            directory(folder/name)
    return n
def compact(a):
    result=dict(complete=a['complete'],source=a['source'],rows=len(a['trials']))
    if not a['complete']:return result
    result.update(formal_lanes=128,paired_actor_deltas_ns=[r['actor_ns'] for r in a['T_minus_R']],
                  expand_diagnostic_trial=a['expand_diagnostic_trial'],
                  window_limit_ns=4_000_000_000,optimistic_actor_ns=audit.TARGET)
    result['arms']={arm:dict(actor_ns=v['charge']['actor_ns'],
        post_B_ns=v['charge']['after_B_group_ns'],max_window_ns=v['worst_window_ns'],
        passes_window=v['passes_window']) for arm,v in a['means'].items()}
    return result
def run(op,base,driver,pin=None,*tags):
    check(op in ('status','deep','capture','report'),'mode')
    if not tags:tags=('c','c')
    check(len(tags)==2 and all(re.fullmatch('[a-zA-Z0-9]{1,24}',t) for t in tags),'tags')
    old=directory(base/'trial')
    root=directory(base/'trial131')
    journal=base/'pairb'
    result=dict(qualification=False,mode=op,measurement_launched=False,source_commit=SOURCE,
                original_accept_recovered=False,driver_order=replay.ORDER,**scan(root,driver))
    result['checked_prefix']=n=prefix(journal)
    logs=directory(root/'isolated_logs')
    expected={mode+'_'+tag+ext:logs/(mode+'_'+tag+ext)
              for mode,tag in zip(('cli','suite'),tags,strict=True)
              for ext in (('.log','.json') if mode=='cli' else ('.log','.json','.xml'))}
    absent=[k for k,v in expected.items() if not file_ok(v)]
    seal=[k for k in ('protocol/pin130.json','protocol-only.zip') if not file_ok(root/k)]
    if not absent:
        result['build'],labels=builds(root,tags)
    if absent or seal:
        check(op=='status' and n==0,'missing build or package')
        result.update(next_slot=None,missing=absent+seal,deep_verified=False)
        return result
    if op=='status' and not pin:
        result.update(next_slot=None,missing=['external seal digest'],deep_verified=False)
        return result
    result['package'],info=package(root,pin,result['build'],labels)
    if op=='deep':
        result['integrity']=binaries(old,root,info,result['cache_sha'])
    result.update(deep_verified=op=='deep',next_slot=n if op=='deep' and n<10 else None)
    if n:
        data=replay.capture(root,journal,pin,n)
        a=audit.summarize(data)
        check(prefix(journal)==n,'journal changed during replay')
        result.update(numeric=compact(a))
        if op=='capture':
            line=replay.compress(data)
            check(replay.unpack(line)==data,'compressed round trip')
            return line
        if op=='report':
            check(n==10,'incomplete diagnostic')
            result.update(analysis=a,pressure=pressure.report(data))
    else:check(op in ('status','deep'),'no complete rows to export')
    check(prefix(journal)==n,'journal changed during verification')
    return result

check(__debug__ and sys.flags.dont_write_bytecode and sys.flags.isolated and sys.flags.no_site,
      'use isolated Python with -I -B -S')
for k,h in DEPS.items():check(sha(obj(HERE/k))==h,'module')
sys.path.insert(0,str(HERE))
import replay,audit,cache,pressure
if __name__=='__main__':
    os.nice(15)
    op,root,driver,*args=sys.argv[1:]
    data=run(op,directory(Path(root).absolute()),Path(driver).absolute(),*args)
    print(data if isinstance(data,str) else json.dumps(data,sort_keys=True,allow_nan=False))
