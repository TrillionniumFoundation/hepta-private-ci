"""Conditional, local-only #181 paired-volume runner. No writes or compilation by default."""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time

D=Path(__file__).resolve().parent
V=runpy.run_path(str(D/'verify.py'))
need,sha,TREE,LOCK,ROSTER=(V[k] for k in ('need','sha','TREE','LOCK','ROSTER'))
ARGS=['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']
CWD='trillionnium/crates/trnm-data-availability'


def commands():
    return [('dev',['bash','scripts/project-preflight.sh','--dev']),
            ('fmt',['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability','--','--check']),
            ('staged',['bash','scripts/project-preflight.sh','--staged']),
            ('build',['cargo','test',*ARGS,'--lib','--no-run']),
            ('lint',['cargo','clippy',*ARGS,'--lib','--tests','--','-D','warnings'])]


def schedule(doc):
    tests=list(csv.DictReader(io.StringIO(doc['journalproof181']['tests.csv'])))
    shape=lambda h:[(int(t['index']),t['selector'],t['mode'],t['label'])for t in tests if t['host']==h]
    rows=shape('desktop')
    need(rows==shape('rog') and len(rows)==26,'same cases')
    ordered=[]
    for pos,(i,name,mode,label) in enumerate(rows):
        argv=[name,'--exact','--nocapture','--test-threads=1']+(['--ignored'] if i==11 else [])
        for target in (('a','b')if pos%2==0 else ('b','a')):
            ordered.append(dict(volume=target,position=pos,index=i,mode=mode,label=label,argv=argv))
    return ordered


def placement(path):
    p=path.resolve(strict=True)
    need(p.is_dir() and os.access(p,os.W_OK),'writable folder')
    st=p.stat()
    dev=f'{os.major(st.st_dev)}:{os.minor(st.st_dev)}'
    fs,num=subprocess.check_output(['findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(p)],text=True,timeout=15).split()
    need(num==dev,'stat and findmnt disagree')
    node=(Path('/sys/dev/block')/dev).resolve(strict=True)
    if (node/'partition').is_file():
        node=node.parent
    need('/virtual/' not in str(node) and (node/'dev').is_file(),'simple direct block device required')
    return dict(device=dev,filesystem=fs,parent=node.joinpath('dev').read_text().strip())


def require_pair(a,b):
    need(a['filesystem']==b['filesystem']=='ext4','two ext4 volumes required for this test')
    need(a['device']!=b['device'],'same device')
    need(a['parent']!=b['parent'],'same block parent')


def pinned(source):
    need((source/'.git').is_dir() and not (source/'.git').is_symlink(),'standalone #181 tree required')
    need(sha((source/'trillionnium/Cargo.lock').read_bytes())==LOCK,'lock file')
    def git(*argv):
        return subprocess.check_output(['git',*argv],cwd=source,timeout=180)
    entries=git('ls-files','-s','-z').split(b'\0')[:-1]
    need(len(entries)==41916,'complete index')
    # Compute the index tree entirely in memory. Do not write even the original Git index.
    import hashlib
    def oid(kind,b):
        return hashlib.sha1(kind+b' '+str(len(b)).encode()+b'\0'+b).digest()
    def tree(h):
        sections=[]
        for key,v in sorted(h.items(),key=lambda kv:kv[0]+(b'/' if isinstance(kv[1],dict) else b'')):
            mode,ident=(b'40000',tree(v)) if isinstance(v,dict) else v
            sections.append(mode+b' '+key+b'\0'+ident)
        return oid(b'tree',b''.join(sections))
    full={}
    present=0
    for row in entries:
        meta,raw=row.split(b'\t',1)
        mode,h,stage=meta.split()
        need(stage==b'0' and mode in (b'100644',b'100755',b'120000'),'Git index')
        ident=bytes.fromhex(h.decode())
        node=full
        *parents,name=raw.split(b'/')
        for part in parents:
            node=node.setdefault(part,{})
        node[name]=(mode,ident)
        path=source/os.fsdecode(raw)
        if not path.is_symlink() and not path.exists():
            need(raw.startswith(b'evidence/'),'missing required source')
            continue
        actual=b'120000' if path.is_symlink()else b'100755' if path.stat().st_mode&0o111 else b'100644'
        content=os.fsencode(os.readlink(path))if path.is_symlink()else path.read_bytes()
        need(actual==mode and oid(b'blob',content)==ident,'changed tracked object')
        present+=1
    need(present==5694 and tree(full).hex()==TREE,'source content differs from #181')


def environment(cargo,target,tmp):
    env=dict(os.environ)
    for name in ('TRNM_TRACE_DISCOVERY_BUDGET','TC_LAB_JOURNAL','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS',
                 'RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','RUSTDOCFLAGS'):
        env.pop(name,None)
    env.update(PATH=str(Path.home()/'.cargo/bin')+':'+env['PATH'],RUSTUP_OFFLINE='1',CARGO_HOME=str(cargo),
        CARGO_TARGET_DIR=str(target),CARGO_NET_OFFLINE='true',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file',
        GIT_OPTIONAL_LOCKS='0',CARGO_TERM_COLOR='never',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',
        CARGO_PROFILE_TEST_DEBUG='0',CARGO_BUILD_JOBS='1',TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp))
    return env


def execute(args,plan,devices):
    os.umask(0o077)
    os.nice(10)
    out=args.out
    out.mkdir(mode=0o700)
    buildtmp=out/'build-tmp'
    buildtmp.mkdir(mode=0o700)
    source=out/'first'
    subprocess.run(['cp','-a','--reflink=auto',str(args.source),str(source)],check=True,timeout=2500)
    pinned(source)
    env=environment(args.cargo,out/'artifacts',buildtmp)
    (out/'plan.json').write_text(json.dumps(dict(devices=devices,tree=TREE,schedule=plan),indent=2)+'\n')
    def record(row):
        with (out/'attempts.jsonl').open('a')as f:
            f.write(json.dumps(row,sort_keys=True)+'\n')
    def gate(label,cmd):
        log=out/(label+'.log')
        with log.open('xb')as f:
            child=subprocess.run(cmd,cwd=source,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=4800)
        record(dict(gate=label,argv=cmd,rc=child.returncode,log=log.name,sha256=sha(log.read_bytes())))
        need(child.returncode==0,label+' failed')
    for name,cmd in commands()[:-1]:
        gate(name,cmd)
    pinned(source)
    [exe]=[p for p in (out/'artifacts/debug/deps').glob('trnm_data_availability-*')
           if p.is_file() and not p.suffix and os.access(p,os.X_OK)]
    case=out/'case-first'
    case.mkdir(mode=0o700)
    path=case/exe.name
    shutil.copyfile(exe,path)
    path.chmod(0o700)
    binary=sha(path.read_bytes())
    roster=subprocess.check_output([str(path),'--list','--format','terse'],env=env,cwd=source,timeout=260)
    need(sha(roster)==ROSTER and len(roster.splitlines())==1002 and
         all(roster.decode().splitlines().count(t['argv'][0]+': test')==1 for t in plan),'exact roster')
    record(dict(binary_sha256=binary,roster_sha256=ROSTER,source_tree=TREE))
    for name,cmd in [('rustc',['rustc','-Vv']),('cargo',['cargo','-V'])]:
        gate(name,cmd)
    codes=[]
    for entry in plan:
        target,label=entry['volume'],entry['label']
        folder=getattr(args,target)/(out.name+'-'+label)
        folder.mkdir(mode=0o700)
        mount=placement(folder)
        need(mount==devices[target] and sha(path.read_bytes())==binary,'pre-call binding')
        testenv=environment(args.cargo,out/'artifacts',folder)
        testenv.update(TRNM_TRACE_DISCOVERY_BUDGET='1',TC_LAB_JOURNAL='isolated-wal-2' if entry['mode']=='wal' else 'delete')
        log=out/(target+'-'+label+'.log')
        load=os.getloadavg()
        start=time.monotonic_ns()
        try:
            with log.open('xb')as f:
                rc=subprocess.run([str(path),*entry['argv']],cwd=source/CWD,stdout=f,stderr=subprocess.STDOUT,
                                  env=testenv,timeout=560).returncode
        except subprocess.TimeoutExpired:
            rc=124
        elapsed=time.monotonic_ns()-start
        raw=log.read_bytes()
        record(dict(**entry,rc=rc,invocation_ns=elapsed,load=load,mount=mount,binary_sha256=binary,
                    log=log.name,bytes=len(raw),log_sha256=sha(raw)))
        need(placement(folder)==mount and sha(path.read_bytes())==binary,'post-call binding')
        need(rc in (0,101) and ((b'test result: ok. 1 passed;' in raw)==(rc==0)),'unexpected runner exit')
        codes.append(rc)
    gate(*commands()[-1])
    pinned(source)
    need(len(codes)==52,'incomplete')
    summary=dict(tree=TREE,binary=binary,devices=devices,total=len(codes),codes=codes,max_exit=max(codes))
    (out/'result.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary))
    return max(codes)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute',action='store_true')
    for name in ('source','out','a','b','cargo'):
        parser.add_argument('--'+name,type=Path)
    args=parser.parse_args()
    V['verify_files']()
    doc=V['load']()
    V['bind'](doc)
    plan=schedule(doc)
    paths=('source','out','a','b','cargo')
    if all(getattr(args,k)is None for k in paths) and not args.execute:
        print(json.dumps(dict(run=False,tree=TREE,commands=commands(),schedule=plan),indent=2))
        return 0
    need(all(getattr(args,k)is not None for k in paths),'provide all five locations')
    for key in paths:
        p=getattr(args,key)
        need(p.is_absolute(),'absolute paths only')
        if key=='out':
            need(not p.exists() and not p.is_symlink() and p.parent.is_dir(),'fresh output')
            setattr(args,key,p.resolve())
        else:
            need(p.is_dir(),'existing input folders')
            setattr(args,key,p.resolve(strict=True))
    need(all(not p.is_relative_to(args.source) for p in (args.out,args.a,args.b)),'keep source isolated')
    need(shutil.disk_usage(args.out.parent).free>16*1024**3,'original build space check')
    devices={k:placement(getattr(args,k))for k in ('a','b')}
    require_pair(devices['a'],devices['b'])
    os.environ.update(GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file')
    pinned(args.source)
    if not args.execute:
        print(json.dumps(dict(run=False,tree=TREE,devices=devices,attempts=len(plan))))
        return 0
    return execute(args,plan,devices)


if __name__=='__main__':
    raise SystemExit(main())
