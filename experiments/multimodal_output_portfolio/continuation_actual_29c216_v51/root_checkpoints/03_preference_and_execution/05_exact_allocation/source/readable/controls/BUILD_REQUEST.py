"""Create only the exact finite normal after root has reviewed frozen source."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import signal
import stat

ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-joint-allocation-exact-29c21622-v1')
KEY=ROOT.name


def need(ok,message):
    if not ok:raise ValueError(message)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def read(path):
    need(path.is_absolute() and path.resolve(strict=True)==path,'Canonical metadata/source path')
    with path.open('rb') as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=1<<20,'Bounded single-link source')
        raw=f.read((1<<20)+1);b=os.fstat(f.fileno())
    need(len(raw)==a.st_size and (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
         (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),'Stable full original EOF')
    return raw
def write(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as f:
            need(f.write(raw)==len(raw),'Whole metadata write');f.flush();os.fsync(fd)
    finally:os.close(fd)
    need(read(path)==raw,'Whole created metadata readback')
    return {'path':str(path),**pin(raw)}
def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def main():
    signal.signal(signal.SIGALRM,lambda *unused:os._exit(124));signal.setitimer(signal.ITIMER_REAL,30)
    parser=argparse.ArgumentParser()
    for name in ('source','source-sha','output'):parser.add_argument('--'+name,required=True)
    args=parser.parse_args();source=Path(args.source)
    need(source==ROOT/'source_package','Exact installed source root')
    raw=read(source/'SOURCE_MANIFEST.json');need(pin(raw)['sha256']==args.source_sha,'Full frozen source manifest')
    mf=json.loads(raw);need(type(mf.get('files')) is dict and len(mf['files'])+1<=64,'Finite source closure')
    total=len(raw)
    for name,expected in mf['files'].items():
        path=PurePosixPath(name);need(not path.is_absolute() and '..' not in path.parts and path.as_posix()==name,'Exact source name')
        original=read(source/name);need(pin(original)==expected,'Every frozen source byte');total+=len(original)
    need(total<=2<<20,'Full source cap')
    request=json.loads(read(source/'templates/NORMAL_REQUEST.template.json'))
    need(request=={'host':'desktop','executable':'/usr/bin/python3','args':[],'cwd':str(ROOT),
        'idempotency_key':KEY,'timeout_seconds':90,'memory_max_bytes':256<<20,'cpu_quota_percent':100,'nice':15},
        'Exact stdlib finite normal, not a model job')
    request['args']=['-I','-B','-S',str(source/'source/run_once.py'),'--root',str(source),
        '--source-sha',args.source_sha,'--output',str(ROOT/'first_exact_v1')]
    output=Path(args.output);need(output==ROOT/'finalized_metadata_v1' and ROOT.resolve(strict=True)==ROOT,
                                 'One create-only metadata namespace')
    output.mkdir(mode=0o700,exist_ok=False);sync(ROOT)
    raw=(json.dumps(request,sort_keys=True,indent=2)+'\n').encode('ascii')
    made=write(output/'NORMAL_REQUEST.json',raw);sync(output)
    print(json.dumps({'passed':True,'request':made,'source_manifest_sha256':args.source_sha,
        'solver_or_verifier_called':False,'normal_started':False,'root_review_inferred':False},sort_keys=True),flush=True)
    os._exit(0)


if __name__=='__main__':main()
