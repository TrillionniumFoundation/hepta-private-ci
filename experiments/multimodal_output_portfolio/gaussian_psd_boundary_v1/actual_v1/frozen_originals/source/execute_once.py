"""Single <=60s/256MiB local mathematical qualification and immutable archive."""
from pathlib import Path
import hashlib,json,os,resource,signal,subprocess,sys,time,traceback,zipfile

SECONDS=60
MEMORY=256*1024*1024
RAW_CAP=4*1024*1024

def pin(p):
    if p.is_symlink() or not p.is_file():raise ValueError('Regular immutable file required')
    d=p.read_bytes();return {'path':str(p),'bytes':len(d),'sha256':hashlib.sha256(d).hexdigest()}
def save(p,v):
    d=v if isinstance(v,bytes) else (json.dumps(v,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
    with p.open('xb') as f:f.write(d);f.flush();os.fsync(f.fileno())
    return pin(p)
def sources(root):
    mf=json.loads((root/'SOURCE_MANIFEST.json').read_bytes());rows=[]
    for m in mf['members']:
        rel=Path(m['name'])
        if rel.is_absolute() or '..' in rel.parts:raise ValueError('Safe source member')
        rec=pin(root/'source'/rel)
        if (rec['bytes'],rec['sha256'])!=(m['bytes'],m['sha256']):raise ValueError('Frozen source changed')
        rows.append({'name':m['name'],'bytes':rec['bytes'],'sha256':rec['sha256']})
    return {'manifest':pin(root/'SOURCE_MANIFEST.json'),'members':rows}
def limits():
    resource.setrlimit(resource.RLIMIT_AS,(MEMORY,MEMORY));resource.setrlimit(resource.RLIMIT_CPU,(SECONDS,SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE,(RAW_CAP,RAW_CAP));resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.setsid()
def raw_size(root):
    files=[p for p in root.rglob('*') if p.is_file()]
    if len(files)>150 or any(p.is_symlink() for p in files):raise ValueError('Fixed output member domain')
    return sum(p.stat().st_size for p in files)
def main():
    if len(sys.argv)!=2:raise ValueError('Task root required')
    root=Path(sys.argv[1]).resolve(strict=True);out=root/'actual_v1';out.mkdir(exist_ok=False)
    before=sources(root);save(out/'SOURCE_BEFORE.json',before)
    input_before=pin(root/'FIXTURE_INPUTS.json');save(out/'INPUT_BEFORE.json',input_before)
    frozen=out/'frozen_originals';frozen.mkdir()
    for m in before['members']:
        p=frozen/'source'/m['name'];p.parent.mkdir(parents=True,exist_ok=True);save(p,(root/'source'/m['name']).read_bytes())
    for n in ('SOURCE_MANIFEST.json','FIXTURE_INPUTS.json','PROTOCOL.json','THEORY_ZH.md','ISAACS_POSITIVE_ROUTE_ZH.md','INTERFACE_ZH.md'):
        save(frozen/n,(root/n).read_bytes())
    argv=[sys.executable,'-B',str(root/'source/qualify_gaussian.py'),str(out/'returns'),str(root/'FIXTURE_INPUTS.json')]
    env={'PATH':os.defpath,'LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1','PYTHONHASHSEED':'0'}
    save(out/'REQUEST.original.json',{'schema':'ndu.gaussian-psd.local-request.v1','argv':argv,'cwd':str(root/'source'),
         'environment':env,'wall_seconds':SECONDS,'cpu_seconds':SECONDS,'address_space_bytes':MEMORY,
         'raw_output_cap':RAW_CAP,'only_one_qualification':True,'source_manifest':before['manifest']})
    start=time.monotonic();p=None;err=None;rc=None
    stdout_path,stderr_path=out/'stdout.original.txt',out/'stderr.original.txt'
    try:
        with stdout_path.open('xb') as stdout,stderr_path.open('xb') as stderr:
            p=subprocess.Popen(argv,cwd=root/'source',env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,preexec_fn=limits)
            save(out/'START.original.json',{'pid':p.pid,'monotonic_started':start})
            while p.poll() is None:
                if time.monotonic()-start>SECONDS:raise TimeoutError('Frozen wall cap')
                if raw_size(out)>RAW_CAP:raise RuntimeError('Frozen raw-output cap')
                time.sleep(.05)
            rc=p.returncode;stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
    except BaseException as exc:
        err={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        if p is not None and p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.wait()
        rc=None if p is None else p.returncode
    elapsed=time.monotonic()-start;after=None;input_after=None;after_error=None
    try:
        after=sources(root);save(out/'SOURCE_AFTER.json',after)
        input_after=pin(root/'FIXTURE_INPUTS.json');save(out/'INPUT_AFTER.json',input_after)
    except BaseException as exc:
        after_error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    result_path=out/'returns/RESULT.json';result=json.loads(result_path.read_bytes()) if result_path.is_file() else None
    ok=rc==0 and err is None and after_error is None and result is not None and result['passed'] and before==after and input_before==input_after
    status={'status':'SUCCEEDED' if ok else 'FAILED','exit_code':rc,'error':err,'elapsed_seconds':elapsed,
            'max_child_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'stdout':pin(stdout_path),'stderr':pin(stderr_path),
            'source_unchanged':before==after,'input_unchanged':input_before==input_after,'source_after_error':after_error,
            'new_model_target_native_cloud_calls':0}
    save(out/'STATUS.original.json',status)
    archive=root/'ACTUAL.original.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(out.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(out).as_posix())
    with archive.open('rb') as f:os.fsync(f.fileno())
    members=[]
    with zipfile.ZipFile(archive,'r') as z:
        if z.testzip() is not None:raise ValueError('CRC')
        if len({x.filename for x in z.infolist()})!=len(z.infolist()):raise ValueError('Duplicate ZIP members')
        for info in z.infolist():
            data=z.read(info)
            if data!=(out/info.filename).read_bytes() or len(data)!=info.file_size:raise ValueError('Full byte/EOF mismatch')
            members.append({'name':info.filename,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'crc32':info.CRC})
    save(root/'ARCHIVE_REPORT.json',{'archive':pin(archive),'members':members,'complete_SHA_CRC_EOF_passed':True,'actual_status':status['status']})
    print(json.dumps({'status':status['status'],'archive':pin(archive),'members':len(members),'elapsed_seconds':elapsed},sort_keys=True),flush=True)
    return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
