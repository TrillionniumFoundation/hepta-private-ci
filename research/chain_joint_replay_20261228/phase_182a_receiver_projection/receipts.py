"""Recover original test log bytes. Check source, native job envelopes, direct archives and boundaries."""
from pathlib import Path
import sys,base64,zlib,json,re,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from pair import sha,meta,need,CASE,CFG,LOCK
from witness import root
PARENT='d24e368386b7adad3c1a445a640aa65316685761'
TREE='c03bb6a767fdc308c39582d8583620c2dad2fea4'
OLD='4cedd332746486be9c26a3b798cb4ce66d5ff461'
NEW='81ce53c1def31cdbd4bd5af23b8d9afa6e237974'
GRID='store::growth::tests::confirmation::growth_receiver_grid_and_both_recovery_entries'
ORDER='store::growth::tests::confirmation::growth_receivers_converge_after_opposite_admission_orders_and_restart'
def digest(x):return type(x)is str and re.fullmatch('[0-9a-f]{64}',x)is not None
def inflate(s):return zlib.decompress(base64.b64decode(s,validate=True))
def read(path):return (D/path).read_bytes()
def detail(raw):return dict(bytes=len(raw),sha256=sha(raw))
def prior():
    b=read('prior.zb64');need(sha(b)=='b95300abfea87b248082ff2224de9f30a5d86228d5b91f277642a86820db0ea9','prior transport')
    a={k:v.encode()for k,v in json.loads(inflate(b.strip())).items()}
    manifest=a.pop('phase165.SHA256SUMS')
    need(sha(manifest)=='02e4eeede6c0032007bac791f5f20d05c3e5834ce7c824cf61ec9a06ea0aa219','reference archive')
    pins={v.split('  ',1)[1]:v.split('  ',1)[0]for v in manifest.decode().splitlines()}
    need(all(pins[k]==sha(v)for k,v in a.items()),'reference items')
    return a
def recover():
    payload=read('jobs.json')
    need(sha(payload)=='f554941ec1072c1c291f169dc1bf13bb306e800b750ce552d11c8f5d9e335049','jobs transport')
    jobs=json.loads(payload);output={}
    need(len({x['job_id']for x in jobs.values()})==len(jobs)==11,'independent observations')
    for k,r in jobs.items():
        need(r['tag']=='s125bzgrid'+k and r['host']=='rog'and digest(r['record_sha256'])and digest(r['transcript_sha256']),'scheduler identifier')
        need((r['exit'],r['state'])==((1,'failed')if k in {'launch1','local1'}else(0,'succeeded')),'scheduler result')
    def frame(job,prefix):
        line,=[v for v in jobs[job]['lines']if v.startswith(prefix+' ')]
        _,h,s=line.split();body=inflate(s);need(sha(body)==h,'native frame');return body
    for name,group in [('files1','source'),('tests1','tests'),('owner1','owner')]:
        item=json.loads(frame(name,'EXPORT'))
        need(item['group']==group and item['collector']==sha(read('export.py')),'export identity')
        for k,v in item['exports'].items():
            need(Path(k).name==k and k not in output,'unique export')
            body=inflate(v['body'])
            need(detail(body)=={i:v[i]for i in ['bytes','sha256']},'native record')
            output[k]=body
    output['prep.json']=frame('prepare1','PREP')
    need(output['staged.json']==frame('launch1','STAGED')and output['binary.json']==frame('single1','PROGRAM'),'two archives')
    return jobs,output
def source(o,p):
    current=json.loads(o['staged.json']);before=json.loads(o['prep.json']);published=json.loads(p['order165-published.json'])
    need(published['dest']==published['after']=='da71c6c86b853fae7dd2bf0fcce020b9ca704e67'and published['tree']==PARENT and published['files']==[[CASE,OLD]],'parent identity')
    need(current['preparation']==sha(o['prep.json'])and before['collector']==sha(read('preflight.py')),'preparation')
    old=inflate(p['prior.zb64'].strip())+p['only.rs'];new=old+read('formatted.rs')
    need(meta(old)==current['original']==before['test']and meta(old)['blob']==OLD,'parent test bytes')
    need(o['formatted.rs']==read('formatted.rs')and current['change']==meta(o['formatted.rs'])and current['input']==meta(read('append.rs')),'one increment')
    need(meta(new)==current['file']and meta(new)['blob']==NEW,'new module')
    need(o['formatted.rs'].count(b'#[test]')==1 and b'#[ignore = 'in o['formatted.rs']and GRID.split('::')[-1].encode()in new,'selected only')
    d=json.loads(o['proof.json']);need(sha(o['proof.json'])==before['witness'],'witness transport')
    need(root(d,{})==PARENT==before['tree']['tree']and root(d,{CASE:['100644',NEW]})==TREE==current['candidate']['tree'],'tree relation')
    for k,v in [(CASE,meta(old)),(CFG,meta(p['register.json'])),(LOCK,before['lock'])]:
        parent,_,item=k.rpartition('/')
        need(d[parent][item]==['100644',v['blob']],'source membership')
    need(before['lock']['sha256']=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e','pinned lock observation')
    need(before['register']==meta(p['register.json']),'historical register')
    for info in (before['tree'],current['candidate']):
        need(info['index']==41916 and info['missing_evidence']==36222,'materialized denominator')
    need(current['qualification']==json.loads(o['gate-before.json']),'qualification replay')
    for opt in ('-B','-BO'):
        for flag,rc,key in [('--check',0,'gate-check.json'),('--require-qualified',3,'gate-require-qualified.json')]:
            z=current['qualification'][opt+' '+flag]
            need(z['rc']==rc and z['stdout']==meta(p[key])and z['stderr_sha256']==sha(b''),'original gate output identity')
    for k in ('dev','staged'):
        row=json.loads(o[k+'.log'])
        need(row['mode']=='--'+k and row['result']=='PASS'and row['packages']==26 and not row['remote_policy_mutated'],'local preflight')
    return dict(parent=PARENT,tree=TREE,leaf=NEW,materialized=5694,unmaterialized_evidence=36222,gate_runs=8,
      qualification_requested_exits=[3]*4,prior=published['after'],module=CASE,append_bytes=len(o['formatted.rs']))
def plan(o):
    graph=json.loads(o['inputs.json']);node=graph['fingerprint'];kinds=graph['direct']
    need(len(kinds)==len(node['deps'])==22 and not node['rustflags'],'previous Cargo unit')
    features=json.loads(node['features'])
    need(graph['features']==features==['default','pq-native-openssl','pq-root-v3'],'declared flags')
    names=set()
    for _,crate,_,h in node['deps']:
        d=kinds[crate];names.add(crate)
        pin=h.to_bytes(8,'little').hex()
        need(d['hash64']==pin and d['bytes']>0 and digest(d['sha256']),'dependency record')
        need([name for name,fp in d['available']if fp==pin]==[d['archive']],'unique match')
        need(re.fullmatch('lib'+crate+'-[0-9a-f]{16}[.]rlib',d['archive']),'link input')
    need(names==set(kinds),'dependency coverage')
    d='$D/archived-inputs/debug/deps'
    args=['--test','--crate-name','trnm_pon_node','--edition=2021','src/lib.rs','-C','embed-bitcode=no',
       '-C','strip=debuginfo','-C','codegen-units=1','-L','dependency='+d]
    for feat in features:args+=['--cfg','feature="'+feat+'"']
    for name,v in sorted(kinds.items()):args+=['--extern',name+'='+d+'/'+v['archive']]
    return args
def timeline(jobs,o,p):
    reports=[json.loads(v)for v in o['timeline.jsonl'].splitlines()]
    ledger={x['name'][:-4]:x for x in reports}
    order=['dev','rustfmt','stage','staged','format','native-build','native-recheck','native-local','test-link','roster','order','grid','test-lint']
    need(list(ledger)==order and len(reports)==len(ledger),'timeline')
    native=[]
    for k in ('dev1','launch1','recheckdep1','local1','single1','trial1','lint1'):
        native.extend([line for line in jobs[k]['lines']if line.startswith('CALL ')])
    failures=json.loads(o['failed-summary.json'])
    guard=[json.loads(v)for v in o['compiles.jsonl'].splitlines()]
    need([x['package']for x in guard]==['shlex','shlex','trnm-sqlite-io-boundary']and all(not x['allowed']and not x['test']for x in guard),'declined dependency rebuilds')
    need(set(failures)=={s+'.log'for s in order[5:8]}and failures['native-recheck.log']['causes']['PathToSourceChanged']>0,'three retained failures')
    elf=json.loads(o['binary.json']);b=elf['elf']
    origin=json.loads(p['native.json'])['independent']
    need(json.loads(o['prep.json'])['binary']['sha256']==origin['executable_sha256']and
        elf['length']==1711 and b['sha256']=='3adfc8295dd37bc62df6641104c69d3e992574b90f4c17f5fd7195a10e247cf2','single test artifact')
    need('TESTED '+TREE+' '+b['sha256']+' 'in ' '.join(jobs['trial1']['lines']),'tested tree and binary')
    need(len(native)==len(reports),'one receipt per call')
    previous=json.loads(o['prep.json'])['done']
    for v,line in zip(reports,native):
        name=v['name'];raw=v['raw']
        need(v['begin']>=previous and v['end']>=v['begin']and v['nanoseconds']>0 and v['nice']==12 and v['jobs']==1,'local limits')
        need(line.split()==['CALL',name[:-4],str(v['code']),v['begin'],v['end'],str(raw['bytes']),raw['sha256']],'process envelope')
        if name in failures:
            failure=failures[name]
            need(failure['exit']==v['code']==101 and failure['raw']==raw and v['args'][:4]==['cargo','test','--locked','--offline'],'Cargo guard')
        else:need(v['code']==0 and raw==(elf['roster']if name=='roster.log'else detail(o.get(name,b''))),'successful call')
        previous=v['end']
    test=plan(o);path='$D/test-bin/debug/deps/grid-single-link'
    need(ledger['test-link']['args']==['rustc',*test,'-o',path],'single Rust invocation')
    need(ledger['test-lint']['args']==['clippy-driver',*test,'--emit=metadata','-o','$D/test-bin/grid.rmeta','-D','warnings'],'Clippy on test unit')
    for k,selector in [('order',ORDER),('grid',GRID)]:
        need(ledger[k]['args']==[path,selector,'--exact','--nocapture','--test-threads=1']+(['--ignored']if k=='grid'else[]),'selector')
    need(ledger['format']['args'][-2:]==['--','--check'],'formatting')
    return dict(calls=len(reports),scheduler_failures=sum(bool(j['exit'])for j in jobs.values()),cargo_exits=[v['code']for v in reports[5:8]],
        serial_jobs=1,nice=12,rustc_link_rc=0,direct_archives=22,binary=b,isolated_lint_rc=0,roster=elf['length'],
        grid_started=ledger['grid']['begin'],grid_ended=ledger['grid']['end'],cargo_build_verified=False,
        root_workspace_clippy_verified=False)
