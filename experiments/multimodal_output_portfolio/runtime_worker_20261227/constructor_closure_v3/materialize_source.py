"""Create-only V3 source materialization and AST/compile-only, zero candidate imports."""
import ast,base64,gzip,hashlib,io,json,os,re,resource,stat,sys,tarfile,time,traceback,zipfile
from pathlib import Path

ROOT=Path('/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v3')
KEY='ndu-numeric-worker-hook-source-29c21622-20261226-v3'
SOURCE_COUNT=241
AST_COUNT=116

def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def ref(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def regular(path,cap):
    path=Path(path)
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('Nonsymlink original')
    with path.open('rb') as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError('Bounded single-link input')
        b=f.read(cap+1);z=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if token(a)!=token(z) or len(b)!=a.st_size:raise ValueError('Input changed while reading')
    return b
def put(path,b):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('Nonsymlink output')
    with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    if regular(path,len(b))!=b:raise OSError('Full original readback differs')
    return ref(b)
def rel(name):
    if type(name) is not str or name.startswith('/') or any(x in ('','.','..') for x in name.split('/')):raise ValueError('Canonical source member')
    return name

def main():
    os.umask(0o077);started=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(60,60))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    raw=sys.stdin.buffer.read((1<<20)+1)
    if not 0<len(raw)<=1<<20:raise ValueError('Bounded complete preparation stdin')
    original=json.loads(raw)
    parent=os.environ.get('HEPTA_RUNTIME_JOB_ID')
    if type(parent) is not str or re.fullmatch('[0-9a-f]{1,32}-[0-9a-f]{1,8}-[0-9a-f]{1,16}',parent) is None:raise ValueError('Actual normal parent identity')
    if original['normal_request_without_stdin']['idempotency_key']!=KEY:raise ValueError('Single preparation key')
    if not ROOT.is_absolute() or ROOT.resolve()!=ROOT or any(p.is_symlink() for p in ROOT.parents):raise ValueError('Canonical owned source root')
    ROOT.mkdir(mode=0o700,exist_ok=False)
    out=ROOT/'source_preparation_v3';out.mkdir(mode=0o700)
    put(ROOT/'PREPARATION_STDIN.original.json',raw)
    put(ROOT/'NORMAL_SOURCE_REQUEST.original.json',canonical(dict(original['normal_request_without_stdin'],stdin=raw.decode())))
    put(ROOT/'PREPARE_SOURCE.py',original['materializer_source'].encode())
    put(out/'NORMAL_PARENT.original.json',canonical({'job_id':parent,'key':KEY,'actual_environment':True}))
    error=None;final_errors=[];passed=False;mf=None;result=None;archive=None;before={}
    try:
        packed=base64.b64decode(original['tar_gz_base64'],validate=True)
        if ref(packed)!=original['archive']:raise ValueError('Exact complete source archive')
        put(ROOT/'SOURCE_PREPARATION.tar.gz',packed)
        expanded=gzip.decompress(packed)
        if len(expanded)>16<<20:raise ValueError('Fixed source expansion bound')
        with tarfile.open(fileobj=io.BytesIO(expanded),mode='r:') as tar:
            rows=tar.getmembers();names=[r.name for r in rows]
            if len(names)!=SOURCE_COUNT+1 or len(set(names))!=len(names):raise ValueError('Exact complete source domain')
            values={}
            for row in rows:
                name=rel(row.name)
                if not row.isfile() or not 0<=row.size<=1<<20:raise ValueError('Source-only regular member')
                b=tar.extractfile(row).read((1<<20)+1)
                if len(b)!=row.size:raise ValueError('Complete member bytes')
                values[name]=b
        mraw=values.pop('PREPARATION_MANIFEST.json')
        if ref(mraw)!=original['preparation_manifest']:raise ValueError('Preparation manifest identity')
        mf=json.loads(mraw)
        if set(mf['files'])!=set(values) or len(values)!=SOURCE_COUNT:raise ValueError('Exact source manifest membership')
        put(ROOT/'PREPARATION_MANIFEST.json',mraw)
        ast_names=[]
        for name,b in values.items():
            if ref(b)!=mf['files'][name]:raise ValueError('Source bytes differ: '+name)
            put(ROOT/'source'/name,b);before[name]=ref(b)
            if name.endswith('.py'):
                compile(ast.parse(b,filename=name),name,'exec');ast_names.append(name)
        if len(ast_names)!=AST_COUNT:raise ValueError('Exact AST-only file count')
        result={'schema':'ndu.numeric-hook.source-static.v3','passed':True,'source_members':len(before),
                'AST_compile_only_files':ast_names,'AST_compile_only_count':len(ast_names),
                'candidate_imports':0,'new_constructor_calls':0,'new_numeric_dispatches':0,'new_Rust_compiles':0,
                'new_identity_tests':0,'new_model_native_FD_VJP_target_calls':0,'all_source_bytes_verified':True}
        put(out/'STATIC_RESULT.json',canonical(result));passed=True
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        put(out/'FAILURE.json',canonical(error))
    finally:
        try:
            after={n:ref(regular(ROOT/'source'/n,1<<20)) for n in before}
            put(out/'SOURCE_AFTER.json',canonical({'unchanged':after==before,'files':after}))
            if after!=before:raise ValueError('Source changed during AST preparation')
        except BaseException as exc:final_errors.append({'stage':'source_after','message':repr(exc)})
        use=resource.getrusage(resource.RUSAGE_SELF)
        put(out/'PROCESS.json',canonical({'body_passed':passed,'error':error,'finalization_errors':final_errors,
            'wall_seconds':time.monotonic()-started,'cpu_seconds':use.ru_utime+use.ru_stime,
            'max_rss_kib':use.ru_maxrss,'normal_job_id':parent,'candidate_imports':0,'scientific_calls':0}))
        try:
            names=[p for p in sorted(ROOT.rglob('*')) if p.is_file()]
            rows={p.relative_to(ROOT).as_posix():ref(regular(p,16<<20)) for p in names}
            if sum(r['bytes'] for r in rows.values())>32<<20:raise ValueError('Static original inventory bound')
            mref=put(out/'FILE_MANIFEST.json',canonical({'files':rows,'complete_source_and_request':True}))
            rows['source_preparation_v3/FILE_MANIFEST.json']=mref
            zpath=out/'COMPLETE_SOURCE_STATIC.zip'
            with zipfile.ZipFile(zpath,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for n in rows:z.write(ROOT/n,n)
            with zpath.open('rb') as f:os.fsync(f.fileno())
            with zipfile.ZipFile(zpath) as z:
                if z.namelist()!=list(rows):raise ValueError('Exact static archive member order')
                for n,r in rows.items():
                    if ref(z.read(n))!=r:raise ValueError('Full static archive SHA/CRC/EOF differs: '+n)
            archive={'path':str(zpath),**ref(regular(zpath,32<<20)),'members':len(rows),'full_SHA_CRC_EOF':True}
            put(out/'ARCHIVE_RECEIPT.json',canonical(archive))
        except BaseException as exc:final_errors.append({'stage':'archive','message':repr(exc)})
    terminal={'schema':'ndu.numeric-hook.source-preparation.actual.v3','passed':passed and error is None and not final_errors,
        'error':error,'finalization_errors':final_errors,'archive':archive,'source_members':len(before),
        'AST_compile_only_count':0 if result is None else result['AST_compile_only_count'],
        'scientific_calls':0,'normal_terminal_separately_required':True,'wall_seconds':time.monotonic()-started}
    put(out/'OUTER_RESULT.json',canonical(terminal));print(json.dumps(terminal,sort_keys=True),flush=True)
    if not terminal['passed']:raise SystemExit(1)

if __name__=='__main__':main()
