"""One isolated, offline, bounded build; no scientific model evaluation."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import tarfile
import time

ROOT = Path(__file__).resolve().parent
READER = ROOT/'reader-stage/qualification/fit53-fixed-reference-20261204/reader'
CARGO = '/home/qian-qi/.cargo/bin/cargo'
RUSTC = '/home/qian-qi/.cargo/bin/rustc'
PREFIX = b'hepta.fit53-physics-factorial-reader-source.v1\0'
WALL = 240


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    raw = path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}


def save(path, value):
    raw = (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return pin(path)


def source_identity():
    paths = re.findall(r'\(\s*"([^"]+)",\s*include_bytes!',(READER/'src/source_identity.rs').read_text())
    assert len(paths)==16 and len(set(paths))==16
    digest=hashlib.sha256(PREFIX);files=[]
    for name in paths:
        raw=(ROOT/'reader-stage'/name).read_bytes();encoded=name.encode()
        digest.update(len(encoded).to_bytes(8,'little'));digest.update(encoded)
        digest.update(len(raw).to_bytes(8,'little'));digest.update(raw)
        files.append({'path':name,'bytes':len(raw),'sha256':sha(raw)})
    return {'implementation_sha256':digest.hexdigest(),'files':files}


def limits():
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(180,180))
    resource.setrlimit(resource.RLIMIT_FSIZE,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def run(out, name, argv, env, start):
    then=time.perf_counter();proc=None;failure=None
    with (out/(name+'.stdout')).open('xb') as stdout,(out/(name+'.stderr')).open('xb') as stderr:
        proc=subprocess.Popen(argv,stdout=stdout,stderr=stderr,env=env,start_new_session=True,preexec_fn=limits)
        try:
            while proc.poll() is None:
                if time.perf_counter()-start>WALL or time.perf_counter()-then>150:
                    raise TimeoutError('bounded build deadline')
                if any((out/(name+'.'+s)).stat().st_size>8*1024**2 for s in ('stdout','stderr')):
                    raise RuntimeError('bounded compiler log exceeded 8 MiB')
                time.sleep(.25)
        except BaseException as error:
            failure=repr(error)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGKILL)
            returncode=proc.wait()
            stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
    row={'name':name,'argv':argv,'exit_code':returncode,'wall_seconds':time.perf_counter()-then,
         'stdout':pin(out/(name+'.stdout')),'stderr':pin(out/(name+'.stderr')),'error':failure}
    return row


def main():
    out=ROOT/'build_v2';out.mkdir(mode=0o700)
    start=time.perf_counter();cpu=time.process_time();children=resource.getrusage(resource.RUSAGE_CHILDREN)
    result={'schema':'hepta.physics-reader-build.v1','status':'running','model_calls':0,'commands':[],'execution_successor_reason':'v1 dependency LLD default thread creation failed; force one linker/codegen thread with same source and resource cap'}
    try:
        stage=json.loads((ROOT/'STAGE_MANIFEST.json').read_bytes())
        for item in stage['files']:
            if item['path'].startswith('reader-stage/'):continue
            got=pin(ROOT/item['path']);assert got['sha256']==item['sha256'] and got['bytes']==item['bytes'],item['path']
        available=next(int(s.split()[1])*1024 for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:'))
        disk=shutil.disk_usage(ROOT)
        result['preflight']={'memory_available':available,'disk_free':disk.free}
        assert available>=3*1024**3 and disk.free>=2*1024**3,'resource preflight failed closed'
        result['source_before_format']=source_identity()
        previous=(ROOT/'build/BUILD_RESULT.json').read_bytes()
        assert sha(previous)=='60570d5c5e476a909dd8d1b7b895bcaa35cb701730fc74baf2f9e04850990aa6'
        result['previous_build_failure_sha256']=sha(previous)
        assert result['source_before_format']==json.loads(previous)['source_identity']
        assert result['source_before_format']['implementation_sha256']=='07e7313308578cd8b4a18d22494d56d36b10c94763849b8c1ed6dacf56af7c04'
        tmp=ROOT/'tmp_v2';tmp.mkdir(mode=0o700)
        env=dict(os.environ,CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='1',CARGO_TARGET_DIR=str(out/'target'),
                 TMPDIR=str(tmp),RUSTFLAGS='-C codegen-units=1 -C link-arg=-Wl,--threads=1',RAYON_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
        commands=[('rustc',[RUSTC,'+1.95.0','-Vv']),('cargo',[CARGO,'+1.95.0','--version']),
                  ('fmt',[CARGO,'+1.95.0','fmt','--manifest-path',str(READER/'Cargo.toml'),'--all']),
                  ('test',[CARGO,'+1.95.0','test','--manifest-path',str(READER/'Cargo.toml'),'--locked','--offline','--jobs','1','--','--test-threads=1']),
                  ('release',[CARGO,'+1.95.0','build','--manifest-path',str(READER/'Cargo.toml'),'--release','--locked','--offline','--jobs','1'])]
        for name,argv in commands:
            row=run(out,name,argv,env,start);result['commands'].append(row)
            assert row['exit_code']==0 and row['error'] is None,name+' failed'
            if name=='rustc':
                assert (out/'rustc.stdout').read_text().startswith('rustc 1.95.0 (59807616e 2026-04-14)\n')
            if name=='fmt':
                actual=source_identity();prior=json.loads((ROOT/'SOURCE_PREPARATION.json').read_bytes())
                expected={p['path']:p for p in prior['compiled_sources']}
                for entry in actual['files']:
                    old=expected[entry['path']]
                    if not old['changed']:assert entry['sha256']==old['sha256'],entry['path']+' protected source changed'
                result['source_identity']=actual
                result['format_freeze']=save(out/'FORMATTED_SOURCE_FREEZE.json',actual)
        assert source_identity()==result['source_identity']
        result['binary']=pin(out/'target/release/fit53-fixed-reference-native-reader')
        with tarfile.open(out/'FORMATTED_SOURCE.tar.gz','w:gz') as archive:
            for item in result['source_identity']['files']:
                archive.add(ROOT/'reader-stage'/item['path'],arcname=item['path'],recursive=False)
        result['formatted_source_archive']=pin(out/'FORMATTED_SOURCE.tar.gz')
        result['test_summary']=re.findall(r'test result:.*',(out/'test.stdout').read_text())
        result['status']='PASS'
    except BaseException as error:
        result['status']='FAIL';result['error']=repr(error)
    finally:
        result['wall_seconds']=time.perf_counter()-start;result['parent_cpu_seconds']=time.process_time()-cpu
        used=resource.getrusage(resource.RUSAGE_CHILDREN)
        result['children_cpu_seconds']=used.ru_utime+used.ru_stime-children.ru_utime-children.ru_stime
        receipt=save(out/'BUILD_RESULT.json',result)
        print(json.dumps({'status':result['status'],'receipt':receipt,'error':result.get('error'),
                          'source_identity':result.get('source_identity'),'binary':result.get('binary'),
                          'test_summary':result.get('test_summary'),'wall_seconds':result['wall_seconds']},sort_keys=True),flush=True)
    if result['status']!='PASS':raise SystemExit(2)


if __name__=='__main__':main()
