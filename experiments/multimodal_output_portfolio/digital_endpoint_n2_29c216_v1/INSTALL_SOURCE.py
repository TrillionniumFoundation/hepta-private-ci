"""Create-only source installation. Hash/ZIP/AST only; no candidate import.
Future CLI: --archive FILE --archive-sha SHA --manifest-sha SHA --directory NEW --report FILE
"""
import argparse,ast,hashlib,json,os,resource,signal,sys,traceback,zipfile
from pathlib import Path
def dump(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def put(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError('Short source write')
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    sync(path.parent)
    if path.read_bytes()!=raw:raise ValueError('Full original source readback')
def safe(name):
    if type(name) is not str or name.startswith('/') or '\\' in name or any(x in ('','.', '..') for x in name.split('/')):raise ValueError('Fixed archive namespace')
    return name
def main():
    signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.setitimer(signal.ITIMER_REAL,55)
    signal.signal(signal.SIGXCPU,lambda *_:os._exit(125))
    resource.setrlimit(resource.RLIMIT_CPU,(50,55))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    p=argparse.ArgumentParser()
    for x in ('archive','archive-sha','manifest-sha','directory','report'):p.add_argument('--'+x,required=True)
    a=p.parse_args();result={'schema':'ndu.digital-endpoint.source-install.v1','passed':False,'installed':[],'AST':[],'candidate_imports':0,'candidate_calls':0}
    code=1
    try:
        archive=Path(a.archive)
        if archive.is_symlink() or not archive.is_file() or archive.stat().st_size>3*1024**2:raise ValueError('Bounded pinned source ZIP')
        raw=archive.read_bytes()
        if digest(raw)!=a.archive_sha:raise ValueError('Whole source ZIP identity')
        with zipfile.ZipFile(archive) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or not 2<=len(names)<=201 or any(safe(x)!=x or x.endswith('/') for x in names):raise ValueError('Complete exact source members')
            if any(x.file_size>4*1024**2 for x in z.infolist()) or sum(x.file_size for x in z.infolist())>2*1024**2+65536:raise ValueError('Source expansion cap')
            mfraw=z.read('SOURCE_MANIFEST.json')
            if digest(mfraw)!=a.manifest_sha:raise ValueError('Exact source MF')
            mf=json.loads(mfraw)
            if set(names)!=set(mf['files'])|{'SOURCE_MANIFEST.json'}:raise ValueError('No omitted or extra member')
            originals={}
            for name in names:
                b=z.read(name) # CRC and complete EOF
                if name!='SOURCE_MANIFEST.json':
                    info=mf['files'][name]
                    if len(b)!=info['bytes'] or digest(b)!=info['sha256']:raise ValueError('Source member hash '+name)
                originals[name]=b
                if name.endswith('.py'):
                    tree=ast.parse(b,filename=name);compile(tree,name,'exec');result['AST'].append(name)
        out=Path(a.directory);out.mkdir(exist_ok=False);sync(out.parent)
        for name,b in originals.items():
            path=out/name;current=out
            for part in path.relative_to(out).parts[:-1]:
                nxt=current/part
                if not nxt.exists():nxt.mkdir();sync(current)
                elif nxt.is_symlink() or not nxt.is_dir():raise ValueError('Source directories only')
                current=nxt
            put(path,b);result['installed'].append({'path':name,'bytes':len(b),'sha256':digest(b)})
        result.update(passed=True,source_manifest_sha256=a.manifest_sha,archive_sha256=a.archive_sha);code=0
    except BaseException as error:
        result['error']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    put(Path(a.report),dump(result))
    print(json.dumps({'passed':result['passed'],'files':len(result['installed']),'AST':len(result['AST']),'report':a.report},sort_keys=True),flush=True)
    sys.stdout.flush();sys.stderr.flush();os._exit(code)
if __name__=='__main__':main()
