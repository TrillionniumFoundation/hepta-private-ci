"""One new owned namespace, source bytes and AST only; no reader/model import."""
from pathlib import Path,PurePosixPath
import argparse,ast,hashlib,json,os,resource,signal,stat,time,traceback,zipfile
ROOT=Path('/home/qian-qi/work/ndu-h2-saved-recovery-29c21622-v2')
CAP=16<<20


def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def sync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:os.fsync(fd)
    finally:os.close(fd)
def write(p,b,readonly=False):
    with p.open('xb') as f:
        f.write(b);f.flush()
        if readonly:os.fchmod(f.fileno(),0o444)
        os.fsync(f.fileno())
    sync_dir(p.parent)
    if p.read_bytes()!=b:raise OSError('Full installed source/control readback')
    return pin(b)
def save(p,v):return write(p,(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())


def main(a):
    entry=time.monotonic()
    if Path(__file__)!=ROOT/'prepare_install.py' or Path(a.archive)!=ROOT/'SOURCE_ORIGINALS.zip':
        raise ValueError('Exact new recovery source/control namespace')
    if ROOT.is_symlink() or not ROOT.is_dir():raise ValueError('Root creates only this explicit parent first')
    resource.setrlimit(resource.RLIMIT_CPU,(90,120));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(CAP,CAP));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]})
    def expired(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(150)
    out=ROOT/'source_install_once_v2';out.mkdir(mode=0o700);sync_dir(ROOT)
    save(out/'REQUEST.json',vars(a));installed=[];syntax=[];error=None
    try:
        archive=Path(a.archive)
        if archive.is_symlink() or not archive.is_file() or archive.stat().st_size>CAP:raise ValueError('Whole bounded source ZIP')
        raw=archive.read_bytes()
        if pin(raw)!={'bytes':a.archive_bytes,'sha256':a.archive_sha}:raise ValueError('Uploaded original ZIP identity')
        with zipfile.ZipFile(archive) as z:
            names=z.namelist()
            if (len(names)>512 or len(set(names))!=len(names) or 'SOURCE_MANIFEST.json' not in names
                or sum(i.file_size for i in z.infolist())>CAP):raise ValueError('Bounded complete source members')
            for n in names:
                p=PurePosixPath(n)
                if (p.is_absolute() or str(p)!=n or '\\' in n or n.endswith('/')
                    or any(x in ('.','..','') for x in p.parts)):raise ValueError('Source path confinement')
            mraw=z.read('SOURCE_MANIFEST.json');mf=json.loads(mraw)
            if pin(mraw)['sha256']!=a.source_sha:raise ValueError('Exact new source manifest')
            wanted=dict(mf['files']);wanted['SOURCE_MANIFEST.json']=pin(mraw)
            if set(wanted)!=set(names) or pin(Path(__file__).read_bytes())!=wanted['executor/prepare_install.py']:
                raise ValueError('Whole source closure and exact same installer')
            for n in names:
                if pin(z.read(n))!=wanted[n]:raise ValueError('Source member SHA/CRC/EOF '+n)
            save(out/'SOURCE_ARCHIVE_ADMISSION.json',{'archive':pin(raw),'files':wanted,'full_EOF_CRC_SHA':True})
            dst=ROOT/'source_package';dst.mkdir(mode=0o700);sync_dir(ROOT)
            made={dst}
            for n in names:
                path=dst/n
                for parent in reversed(path.parents):
                    if parent==dst or dst in parent.parents:
                        if parent not in made:
                            parent.mkdir(mode=0o700);sync_dir(parent.parent);made.add(parent)
                data=z.read(n);actual=write(path,data,readonly=True)
                installed.append({'name':n,**actual,'mode':oct(stat.S_IMODE(path.lstat().st_mode))})
                if n.endswith('.py'):
                    tree=ast.parse(data,filename=n);compile(tree,n,'exec',dont_inherit=True)
                    syntax.append({'name':n,**actual,'AST_compile_only':True})
            (ROOT/'first_recovery_v2').mkdir(mode=0o700);sync_dir(ROOT)
            for n in names:
                if pin((dst/n).read_bytes())!=wanted[n] or stat.S_IMODE((dst/n).lstat().st_mode)!=0o444:
                    raise ValueError('Final source identity/mode '+n)
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    result={'schema':'ndu.H2.recovery.source-install.v2','passed':error is None,'source_manifest_sha256':a.source_sha,
        'installed':installed,'syntax':syntax,'error':error,'wall_seconds':time.monotonic()-entry,
        'candidate_imports':0,'saved_reader_calls':0,'science_calls':0,'automatic_retry':False,
        'installation_is_not_worker_launch_authorization':True}
    save(out/'RESULT.json',result)
    print(json.dumps({'passed':error is None,'installed':len(installed),'AST':len(syntax),'output':str(out)}),flush=True)
    os._exit(0 if error is None else 1)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('archive','archive-sha','source-sha'):p.add_argument('--'+n,required=True)
    p.add_argument('--archive-bytes',type=int,required=True)
    main(p.parse_args())
