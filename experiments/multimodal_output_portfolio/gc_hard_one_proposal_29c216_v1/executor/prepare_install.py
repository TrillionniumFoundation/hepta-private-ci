"""Create-only install, full SHA/CRC readback and AST/compile only."""
from pathlib import Path,PurePosixPath
import argparse,ast,hashlib,json,os,resource,signal,stat,time,traceback,zipfile
MAX_TOTAL=64<<20


def pin(data):return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:os.fsync(fd)
    finally:os.close(fd)
def directory(path,exclusive=False):
    path=Path(path)
    if path.exists() or path.is_symlink():
        if exclusive or not stat.S_ISDIR(path.lstat().st_mode):raise FileExistsError(str(path))
        return
    directory(path.parent);path.mkdir(mode=0o700);sync(path);sync(path.parent)
def write(path,data):
    path=Path(path);directory(path.parent)
    with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    sync(path.parent)
    if path.read_bytes()!=data:raise OSError('Complete source/control readback')
    return pin(data)
def save(path,value):return write(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())


def main(a):
    started=time.monotonic();out=Path(a.report_dir);directory(out,True)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(40,45))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_TOTAL,MAX_TOTAL))
    def stop(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop);signal.alarm(60)
    save(out/'REQUEST.original.json',vars(a));installed=[];syntax=[];error=None;archive=None
    try:
        path=Path(a.archive)
        if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_TOTAL:raise ValueError('Whole source packet only')
        raw=path.read_bytes();archive=pin(raw)
        if archive!={'bytes':a.archive_bytes,'sha256':a.archive_sha}:raise ValueError('Exact uploaded source packet')
        with zipfile.ZipFile(path) as z:
            names=z.namelist()
            if (len(names)>768 or len(set(names))!=len(names) or 'SOURCE_MANIFEST.json' not in names
                or any(n.endswith('/') or '\\' in n or len(n.encode())>300 or str(PurePosixPath(n))!=n
                    or PurePosixPath(n).is_absolute() or any(p in ('..','.') for p in PurePosixPath(n).parts) for n in names)
                or sum(i.file_size for i in z.infolist())>MAX_TOTAL):raise ValueError('Complete bounded confined source members')
            mraw=z.read('SOURCE_MANIFEST.json');manifest=json.loads(mraw)
            if pin(mraw)['sha256']!=a.source_sha:raise ValueError('Source MF pin')
            wanted=dict(manifest['files']);wanted['SOURCE_MANIFEST.json']=pin(mraw)
            if set(wanted)!=set(names) or pin(Path(__file__).read_bytes())!=wanted['executor/prepare_install.py']:
                raise ValueError('Whole source and same installer')
            for name in names:
                if pin(z.read(name))!=wanted[name]:raise ValueError('Source member SHA/EOF/CRC '+name)
            save(out/'SOURCE_ARCHIVE_READBACK.json',{'archive':archive,'source_manifest_sha256':a.source_sha,
                'files':wanted,'full_members_EOF_CRC_SHA':True,'candidate_imports':0})
            dst=Path(a.destination)
            if str(dst)!="/home/qian-qi/work/ndu-gc-hard-one-proposal-29c21622-v1/source_package":raise ValueError("New exact source-only namespace")
            directory(dst,True)
            for name in names:
                data=z.read(name);actual=write(dst/name,data)
                if actual!=wanted[name]:raise ValueError('Installed original word identity')
                installed.append({'name':name,**actual})
            for name in names:
                if name.endswith('.py'):
                    data=(dst/name).read_bytes();tree=ast.parse(data,filename=name)
                    compile(tree,name,'exec',dont_inherit=True)
                    syntax.append({'name':name,**pin(data),'AST_compile_only':True})
            for name in names:
                path=dst/name;path.chmod(0o444)
                with path.open('rb') as f:os.fsync(f.fileno())
                sync(path.parent)
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    result={'schema':'ndu.gc-hard.source-installation.v1','passed':error is None,
        'source_manifest_sha256':a.source_sha,'archive':archive,'installed':installed,'AST_compile_only':syntax,
        'error':error,'wall_seconds':time.monotonic()-started,'candidate_import_or_scientific_calls':0,
        'source_installation_is_not_run_authorization':True,'automatic_retry':False}
    save(out/'RESULT.json',result)
    print(json.dumps({'passed':result['passed'],'installed':len(installed),'AST':len(syntax),'output':str(out),'error':error},sort_keys=True),flush=True)
    return 0 if result['passed'] else 1


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('archive','archive-sha','source-sha','destination','report-dir'):p.add_argument('--'+name,required=True)
    p.add_argument('--archive-bytes',type=int,required=True)
    raise SystemExit(main(p.parse_args()))
