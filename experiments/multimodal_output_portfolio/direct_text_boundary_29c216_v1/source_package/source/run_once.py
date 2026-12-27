"""Bounded create-only readback wrapper; root is the sole future launcher."""
from pathlib import Path
import argparse, hashlib, json, os, resource, signal, shutil, subprocess, sys, time, zipfile
PACKAGE=Path(__file__).resolve().parent.parent

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(path,value):
    raw=json.dumps(value,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'
    with Path(path).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(raw)
def sources():
    raw=(PACKAGE/'SOURCE_MANIFEST.json').read_bytes();v=json.loads(raw)
    for n,p in v['members'].items():
        if pin((PACKAGE/n).read_bytes())!=p:raise ValueError('Frozen source '+n)
    return {'manifest':pin(raw),'members':v['members']}
def child_limits():
    os.setsid();resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(90,100));resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))

def main(a):
    start=time.monotonic();out=Path(a.output);out.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    # Child inherits hard100; only parent lowers its hard limit after fork.
    resource.setrlimit(resource.RLIMIT_CPU,(20,100))
    process=None;passed=False;error=None;returncode=None;reason=None
    try:
        if shutil.disk_usage(out).free<32<<20:raise ValueError('32 MiB free output-space admission')
        before=sources();save(out/'SOURCE_BEFORE.json',before)
        raw=Path(a.binding).read_bytes();binding=json.loads(raw)
        if binding['source_manifest_sha256']!=before['manifest']['sha256']:raise ValueError('Actual source binding')
        with (out/'BINDING.original.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        command=[sys.executable,str(PACKAGE/'source/extract_text_tapes.py'),'--binding',str(Path(a.binding).resolve()),'--output',str(out/'science')]
        env=dict(os.environ);env.update(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        save(out/'REQUEST.json',{'argv':command,'parent_cpu':[20,25],'child_cpu':[90,100],
            'child_wall_seconds':120,'AS_bytes':1<<30,'stream_cap_each':8192,'scientific_calls_authorized':0})
        with (out/'stdout.original').open('xb') as stdout,(out/'stderr.original').open('xb') as stderr:
            process=subprocess.Popen(command,stdout=stdout,stderr=stderr,env=env,preexec_fn=child_limits)
            resource.setrlimit(resource.RLIMIT_CPU,(20,25));save(out/'START.json',{'pid':process.pid,'monotonic_start':start})
            while process.poll() is None:
                if time.monotonic()-start>120:reason='wall_limit'
                if (out/'stdout.original').stat().st_size>8192 or (out/'stderr.original').stat().st_size>8192:reason='stream_limit'
                if reason:os.killpg(process.pid,signal.SIGKILL);break
                time.sleep(.05)
            returncode=process.wait(timeout=5)
            stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
        if (out/'stdout.original').stat().st_size>8192 or (out/'stderr.original').stat().st_size>8192:reason='stream_limit'
        after=sources();save(out/'SOURCE_AFTER.json',after)
        if before!=after:raise ValueError('Source changed')
        if returncode!=0 or reason is not None:raise RuntimeError('Child failed '+str((returncode,reason)))
        r=json.loads((out/'science/RESULT.json').read_bytes())
        if r.get('passed') is not True or r['counts']['text_tapes']!=4 or r['counts']['rows']!=2:raise ValueError('Four complete tapes')
        if any(r['counts'][k]!=0 for k in ('generator_calls','codec_calls','new_target_source_reads','live_restores')):raise ValueError('Read-only scope')
        passed=True
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc)}
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid,signal.SIGKILL);returncode=process.wait(timeout=5)
        save(out/'STATUS.json',{'passed':passed,'error':error,'exit_code':returncode,
            'elapsed_seconds':time.monotonic()-start,'reason':reason,'automatic_retry':False})
    return finish(out,passed,error)

def finish(out,passed,error):
    archive=out.parent/(out.name+'.original.zip');members=[];archive_error=None
    try:
        files=sorted(x for x in out.rglob('*') if x.is_file())
        if len(files)>96 or sum(x.stat().st_size for x in files)>12<<20:raise ValueError('Artifact bound')
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for f in files:
                raw=f.read_bytes();name=f.relative_to(out).as_posix();z.writestr(name,raw);members.append({'name':name,**pin(raw)})
        if archive.stat().st_size>12<<20:raise ValueError('Archive ceiling')
        with zipfile.ZipFile(archive) as z:
            if len(z.infolist())!=len(members):raise ValueError('Archive count')
            for m in members:
                if pin(z.read(m['name']))!={k:m[k] for k in ('bytes','sha256')}:raise ValueError('Archive full readback')
        archive_pin=pin(archive.read_bytes())
    except BaseException as exc:
        archive_error={'type':type(exc).__name__,'message':str(exc)};archive_pin=None;passed=False
    receipt={'passed':passed,'error':error,'archive_error':archive_error,'archive':archive_pin,'members':members,
             'all_member_length_sha_crc_checked':archive_error is None,'no_automatic_retry':True}
    save(out.parent/(out.name+'.RECEIPT.json'),receipt)
    print(json.dumps({'passed':passed,'archive':archive_pin,'error':error,'archive_error':archive_error},sort_keys=True))
    return 0 if passed else 1
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--binding',required=True);p.add_argument('--output',required=True)
    raise SystemExit(main(p.parse_args()))
