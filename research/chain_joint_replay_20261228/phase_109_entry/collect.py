"""Reopen one retained positive PNH1 chain, one local CLI process per call.
Requires the original public tree and the original recorded CLI, no rebuild.
"""
from pathlib import Path
import hashlib, json, os, shutil, subprocess as sp, sys, tempfile, time, zipfile
D=Path(__file__).resolve().parent
R=D.parents[1]
X=R/'step97/exchange'
U=X/'src878'
B=X/'build/debug/trnm-pon-node'
T='trillionnium/crates/trnm-pon-node'
Q='config/pon/joint-consensus-qualification-v1.json'
C='878b8f9bbdd03b642ff9745283126232fa83210e'
TREE='e8c27b7b1dc739044b3caece4ee346994e826513'
CLI='fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9'
DIR='evidence/pon-actual-certificates-20261107/integration/attempt-04-complete-components/native-owner-score-bridge'
HIST='8b7f9e6d8cd8f50275ca3f0f6f7d43c87b46847df878b36de37664525d40a728'
SOURCE_FILES=['AGENTS.md',Q,'config/pon/devnet-v1.json',T+'/examples/support/native_owner_scenario.rs']
SOURCE_FILES += [T+'/src/'+s for s in ['main.rs','lib.rs','ingress.rs','growth_cli.rs','store.rs','store/growth.rs','store/growth/confirmation.rs','store/operator_continuous_owner.rs']]
ENV=dict(os.environ,GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='file',GIT_NO_LAZY_FETCH='1',PYTHONDONTWRITEBYTECODE='1',CARGO_NET_OFFLINE='true')
def need(v,m):
    if not v: raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(j):return (json.dumps(j,sort_keys=True,separators=(',',':'))+'\n').encode()
def mark(b):
    return {'sha256':sha(b),'bytes':len(b),'blob':hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()}
def cmd(*a):return sp.check_output(a,env=ENV,cwd=U)
def obj(p):return cmd('git','cat-file','blob',C+':'+p)
def save(d,n,b):
    p=d/n;p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('xb') as f:f.write(b)
def gather(d):
    dev=cmd('bash','scripts/project-preflight.sh','--dev')
    pf=json.loads(dev)
    need(pf['result']=='PASS' and pf['packages']==26 and not pf['remote_policy_mutated'],'preflight')
    need(cmd('git','rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[C,TREE],'fixed source')
    old=obj(DIR+'/native.json')
    need(sha(old)==HIST,'archive')
    native=json.loads(old)
    ref=native['confirmations'][0]
    need(ref['confirmed'] and ref['observed_now']==100 and ref['depth']==6 and ref['observed_height']==7,'retained first confirmation')
    save(d,'corpus/native.json',old)
    records=[];packets=[]
    tip=ref['genesis']
    for h,z in enumerate(native['packet_artifacts'][:7],1):
        path=f"packets/{z['id']}.{z['sha256']}.pnp1"
        need(z['path']==path and z['kind']=='native_produced_packet','canonical branch')
        b=obj(DIR+'/'+path);m=mark(b)
        need(m['bytes']==z['bytes'] and m['sha256']==z['sha256'],'packet')
        le=lambda at,n:int.from_bytes(b[at:at+n],'little')
        need(b[:4]==b'PNH1' and b[6:38].hex()==ref['network'] and b[38:70].hex()==ref['parameters'],'native profile')
        need(b[70:102].hex()==tip and le(102,8)==h and le(110,8)==10*h+1 and le(318,2)==int(h==1),'native chain')
        tip=z['id'];records.append(dict(path=path,**m,id=tip,height=h,timestamp=le(110,8),parent=b[70:102].hex()))
        packets.append(b);save(d,f'corpus/h{h}.pnp1',b)
    need(ref['included_block']==records[0]['id'] and ref['observed_tip']==tip,'endpoints')
    built=json.loads((X/'built.json').read_bytes())
    signed=json.loads((X/'build-verified97.json').read_bytes())
    need(signed['artifacts']==built and signed['second_build_success'] and not signed['production'],'build receipt')
    need(built['source']==C and built['tree']==TREE and built['cli']==dict(size=B.stat().st_size,sha256=CLI) and sha(B.read_bytes())==CLI,'CLI')
    files={}
    qual=json.loads(obj(Q))
    for f in sorted(set(SOURCE_FILES)|set(qual['source_sha256'])):
        z=obj(f);need(z==(U/f).read_bytes(),'source '+f);files[f]=mark(z)
    need(all(files[f]['sha256']==h for f,h in qual['source_sha256'].items()),'source register')
    save(d,'register.json',obj(Q))
    save(d,'devnet.json',obj('config/pon/devnet-v1.json'))
    save(d,'source.json',dump(dict(commit=C,tree=TREE,binary=built['cli'],features=built['features'],cargo=built['cargo'],rustc=built['rustc'],
        build_receipt=sha((X/'build-verified97.json').read_bytes()),preflight=pf,preflight_sha256=sha(dev),collector=sha(Path(__file__).read_bytes()),files=files,
        archive=DIR,archive_record=mark(old),archived_start=native['starting_source_commit'],confirmation=ref,packets=records)))
    return ref,packets
def stamp():
    a=time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    b=time.clock_gettime_ns(time.CLOCK_REALTIME)
    c=time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    return [a,b,c]
def exercise(d,ref,packets):
    with tempfile.TemporaryDirectory(dir=d)as t:
        root=Path(t)
        q=[dict(transaction=ref['transaction'],block=ref['included_block'])]
        query=dump(q)
        save(d,'queries.json',query)
        (root/'queries.json').write_bytes(query)
        env=dict(PATH='/usr/bin:/bin',LANG='C',LC_ALL='C',TMPDIR=t)
        serial=0
        def invoke(backend,action,h,explicit=False):
            nonlocal serial
            args=[action,'--development','--store',backend,'--workers','1','--genesis-time','1','--state-backend',backend]
            data=b''
            if action=='submit':
                data=packets[h-1];args+=['--packet-stdin']
            if action=='confirm':args+=['--block',q[0]['block'],'--transaction',q[0]['transaction']]
            if action=='confirm-batch':args+=['--queries','queries.json']
            if explicit:args+=['--logical-now','100']
            pre=stamp()
            run=sp.Popen([B,*args],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,cwd=root,env=env)
            out,err=run.communicate(data,timeout=60)
            post=stamp()
            serial+=1
            need(b'/home/' not in out+err,'unexpected private output')
            save(d,f'raw/{serial:02}.out',out)
            if err:save(d,f'raw/{serial:02}.err',err)
            row=dict(i=serial,argv=args,height=h,pid=run.pid,before=pre,after=post,stdin=sha(data),exit=run.returncode,
                     stdout=sha(out),stderr=sha(err))
            with (d/'records.jsonl').open('ab')as f:f.write(dump(row))
            need(run.returncode==0 and not err,'operation '+str(serial)+' '+err.decode()[:120])
            j=json.loads(out)
            need(j['production_activation'] is False and j['clock_scope']==('logical-test'if explicit else 'local-wall'),'development')
            return j['result']
        for backend in ['legacy-v2','authenticated-v1']:
            j=invoke(backend,'status',0)
            need(j['tip']==ref['genesis'] and j['height']==0,'genesis')
            for h in range(1,8):
                j=invoke(backend,'submit',h)
                need(j['state']['height']==h,'height')
                if h in (1,6,7):
                    invoke(backend,'confirm',h,True)
                    invoke(backend,'confirm-batch',h,True)
                    invoke(backend,'confirm-batch',h)
                    last=invoke(backend,'confirm',h)
            # Observe a later real second on exactly the same chain, without clock adjustment.
            for _ in range(100):
                if time.time_ns()//1_000_000_000>last['observed_now']:break
                time.sleep(0.015)
            invoke(backend,'recover',7)
            invoke(backend,'confirm',7)
            invoke(backend,'confirm-batch',7)
            invoke(backend,'confirm-batch',7,True)
            invoke(backend,'confirm',7,True)
            invoke(backend,'status',7)
        need(sha(B.read_bytes())==CLI,'CLI unchanged')
        print('CLI_CALLS',serial,flush=True)
def bundle(d,name,select):
    with zipfile.ZipFile(d/(name+'.zip'),'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9)as w:
        for p in sorted(d.rglob('*')):
            if not p.is_file() or p.suffix=='.zip':continue
            rel=p.relative_to(d)
            if select(rel):w.write(p,rel)
    z=(d/(name+'.zip')).read_bytes()
    print(name,len(z),sha(z),flush=True)
if __name__=='__main__':
    need(shutil.disk_usage(D).free>=54*2**30,'disk guard')
    label=sys.argv[1]
    need(label.isascii() and label.isalnum(),'new label')
    d=D/label;d.mkdir(mode=0o700)
    ref,packets=gather(d)
    exercise(d,ref,packets)
    bundle(d,'entry',lambda p:p.parts[0]!='corpus')
    bundle(d,'corpus',lambda p:p.parts[0]=='corpus')
