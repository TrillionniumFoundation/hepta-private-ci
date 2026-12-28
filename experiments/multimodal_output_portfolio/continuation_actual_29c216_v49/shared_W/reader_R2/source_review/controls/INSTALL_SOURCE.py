"""Create-only installation of a root-reviewed reader. AST only; never execute it."""
from pathlib import Path, PurePosixPath
import argparse, ast, base64, hashlib, io, json, os, resource, signal, stat, sys, time, traceback, zipfile


def main():
    start=time.monotonic()
    signal.signal(signal.SIGALRM,lambda a,b:os._exit(124));signal.setitimer(signal.ITIMER_REAL,120)
    resource.setrlimit(resource.RLIMIT_CPU,(40,50));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--zip-sha',required=True)
    p.add_argument('--source-sha',required=True);a=p.parse_args()
    root=Path(a.root)
    if root!=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-trial-readback-29c21622-v1r2'):
        raise ValueError('Fixed independent installation namespace')
    root.mkdir(mode=0o700,parents=False,exist_ok=False)
    def check():
        if time.monotonic()-start>=120:os._exit(124)
    def sync(path):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    sync(root);sync(root.parent)
    def put(path,raw):
        check()
        # Only a newly created directory changes its parent's directory entries.
        # Every new file still fsyncs its own fd and direct parent below.
        relative=path.parent.relative_to(root)
        current=root
        for component in relative.parts:
            check();child=current/component
            if child.exists():
                if child.is_symlink() or not child.is_dir():
                    raise ValueError('Only existing regular installation directories')
            else:
                child.mkdir(mode=0o700,parents=False,exist_ok=False)
                sync(child);sync(current)
            current=child
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            at=0
            while at<len(raw):
                check();n=os.write(fd,raw[at:at+(1<<20)])
                if n<=0:raise OSError('No write progress')
                at+=n
            os.fsync(fd)
        finally:os.close(fd)
        sync(path.parent)
        if path.read_bytes()!=raw:raise ValueError('Complete source readback')
    error=None
    try:
        body=sys.stdin.buffer.read((2<<20)+1)
        if len(body)>2<<20:raise ValueError('Bounded whole source stdin')
        raw=base64.b64decode(body,validate=True)
        if hashlib.sha256(raw).hexdigest()!=a.zip_sha:raise ValueError('Whole source ZIP SHA')
        put(root/'SOURCE_ORIGINALS.zip',raw)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist();names=[x.filename for x in infos]
            if len(names)!=len(set(names)) or len(names)>128 or sum(x.file_size for x in infos)>2<<20:
                raise ValueError('Bounded whole source namespace')
            for x in infos:
                path=PurePosixPath(x.filename)
                if (path.is_absolute() or path.as_posix()!=x.filename or any(c in ('','..','.') for c in path.parts)
                    or '\\'in x.filename or x.is_dir() or x.flag_bits&1
                    or stat.S_IFMT(x.external_attr>>16) not in (0,stat.S_IFREG)):
                    raise ValueError('Regular source-only member')
            mfraw=z.read('SOURCE_MANIFEST.json')
            if hashlib.sha256(mfraw).hexdigest()!=a.source_sha:raise ValueError('Pinned reader MF')
            mf=json.loads(mfraw)
            if set(names)!=set(mf['files'])|{'SOURCE_MANIFEST.json'}:raise ValueError('Exact source closure')
            count=0
            for name in names:
                check();value=z.read(name)
                if name!='SOURCE_MANIFEST.json' and {'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}!=mf['files'][name]:
                    raise ValueError('Source member full SHA/EOF/CRC')
                if name.endswith('.py'):ast.parse(value,filename=name);count+=1
                put(root/'source_package'/name,value)
        sync(root/'source_package');sync(root)
        result={'passed':True,'source_manifest_sha256':a.source_sha,'source_members':len(names),'AST_only':count,
                'reader_calls':0,'new_scientific_calls':0,'elapsed_seconds':time.monotonic()-start}
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        result={'passed':False,'error':error,'reader_calls':0,'new_scientific_calls':0}
    check();raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    put(root/'INSTALL_RESULT.json',raw);check();print(raw.decode(),end='',flush=True);check()
    os._exit(0 if result['passed'] and error is None else 1)


if __name__=='__main__':main()
