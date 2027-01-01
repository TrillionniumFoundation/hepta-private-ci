"""ROOT-only raw-byte materialization. No task module import or numeric decoder."""
import time
START=time.monotonic()
import argparse,base64,hashlib,io,json,os,resource,signal,stat,sys,zipfile
from pathlib import Path
MIB=1024**2
CASE=Path('/home/qian-qi/HeptaRuntimeTasks/wsp-representation48-fixed-head-bd719729-v3')
CUSTODY=Path('/home/qian-qi/HeptaRuntimeTasks/wsp-representation48-custody-bd719729-v1/bundle')
CUSTODY_MANIFEST_SHA='5a67933a99d046981ba3c6398937345a12f0b40a3f12010bb6c01d6673c06e89'

def need(ok,message):
    if not ok:raise RuntimeError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def guard():need(time.monotonic()<START+28,'materialization deadline')
def rel(s):
    p=Path(s);need(type(s)is str and not p.is_absolute() and p.as_posix()==s
                  and '..' not in p.parts and '.' not in p.parts,'safe archive path');return p
def sync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def create(p,raw,*,failure_tail=False):
    if failure_tail:need(time.monotonic()<START+30,'failure publication tail')
    else:guard()
    p=Path(p);need(len(raw)<=4*MIB,'per-file materialization cap')
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:
        need(f.write(raw)==len(raw),'complete write');f.flush();os.fsync(f.fileno())
    sync_dir(p.parent)
def read(p,d):
    guard();p=Path(p)
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        before=os.fstat(f.fileno());need(stat.S_ISREG(before.st_mode) and before.st_size<=4*MIB,'bounded input')
        b=f.read(4*MIB+1);after=os.fstat(f.fileno())
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns),'stable input')
    need(len(b)==d['bytes'] and sha(b)==d['sha256'],'whole input bytes');return b

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source-package-sha256',required=True)
    parser.add_argument('--source-package-bytes',type=int,required=True);args=parser.parse_args()
    def stop(*_):raise TimeoutError('materialization absolute wall/CPU deadline')
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+30-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_AS,(256*MIB,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,)*2);resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    need(not CASE.exists(),'unique source namespace; never resume unknown materialization')
    transport=sys.stdin.buffer.read(6*MIB+1);need(len(transport)<=6*MIB,'transport bound')
    raw=base64.b64decode(transport,validate=True)
    need(len(raw)==args.source_package_bytes<=4*MIB and sha(raw)==args.source_package_sha256,'source package')
    need(not any(x in sys.modules for x in ('numpy','scipy','torch')),'no numeric import')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        need(len(names)==len(set(names))<=256 and not z.comment,'exact unique source ZIP')
        need(all(not i.is_dir() and not i.flag_bits&1 and stat.S_ISREG(i.external_attr>>16)
                 and i.file_size<=4*MIB for i in infos),'regular bounded source members')
        need(sum(i.file_size for i in infos)<=8*MIB,'expanded source cap')
        bodies={i.filename:z.read(i) for i in infos}
    sf=json.loads(bodies['SOURCE_FREEZE.json']);inf=json.loads(bodies['INPUT_FREEZE.json'])
    need(sf['schema']=='hepta.representation48.source-freeze.v1'
         and inf['schema']=='hepta.representation48.input-freeze.v1','frozen metadata schemas')
    expected={d['path'] for d in sf['files']}|{'SOURCE_FREEZE.json','INPUT_FREEZE.json'}
    need(set(bodies)==expected,'all and only frozen source members')
    for d in sf['files']:
        b=bodies[d['path']];need(len(b)==d['bytes'] and sha(b)==d['sha256'],'source member exact bytes')
    manifest_raw=(CUSTODY/'BUNDLE_MANIFEST.json').read_bytes()
    need(len(manifest_raw)==12477 and sha(manifest_raw)==CUSTODY_MANIFEST_SHA,'completed custody manifest')
    original=json.loads(manifest_raw)
    selected={'selected/'+d['path']:dict(d,path='selected/'+d['path']) for d in original['files']}
    selected['selected/BUNDLE_MANIFEST.json']=dict(path='selected/BUNDLE_MANIFEST.json',bytes=12477,sha256=CUSTODY_MANIFEST_SHA)
    need(inf['files']==[selected[p] for p in sorted(selected)],'complete original 70 selected members')
    need(sum(d['bytes'] for d in sf['files']+inf['files'])<=8*MIB,'joint scientific package bound')
    CASE.mkdir(mode=0o700);package=CASE/'package';package.mkdir(mode=0o700)
    counts=dict(source_files_written=0,selected_files_copied=0,scientific_calls=0,array_or_label_values_decoded=0)
    try:
        create(CASE/'MATERIALIZATION_INTENT.json',wire(dict(source_package_sha256=sha(raw),
            source_package_bytes=len(raw),automatic_retry=False,custody_manifest_sha256=CUSTODY_MANIFEST_SHA)))
        for name,b in sorted(bodies.items()):
            create(package/rel(name),b);counts['source_files_written']+=1
        for d in inf['files']:
            p=rel(d['path']);need(p.parts[0]=='selected','selected namespace')
            b=read(CUSTODY/Path(*p.parts[1:]),d);create(package/p,b);counts['selected_files_copied']+=1
        for d in sf['files']+inf['files']:read(package/rel(d['path']),d)
        actual={p.relative_to(package).as_posix() for p in package.rglob('*') if p.is_file()}
        need(actual==expected|set(selected),'complete source/input namespace after materialization')
        need((CUSTODY/'BUNDLE_MANIFEST.json').read_bytes()==manifest_raw,'custody manifest unchanged')
        create(CASE/'MATERIALIZATION_RESULT.json',wire(dict(schema='hepta.representation48.materialization-result.v1',
            completed=True,counts=counts,source_freeze_sha256=sha(bodies['SOURCE_FREEZE.json']),
            input_freeze_sha256=sha(bodies['INPUT_FREEZE.json']),source_package_sha256=sha(raw),
            source_and_input_files=len(actual),elapsed_before_result_fsync=time.monotonic()-START,
            scientific_execution_admitted=False)))
        sync_dir(CASE);need(time.monotonic()<START+30,'materialization success deadline')
        print(wire(dict(completed=True,counts=counts,elapsed_after_fsync=time.monotonic()-START)).decode(),flush=True)
        return 0
    except BaseException as exc:
        create(CASE/'MATERIALIZATION_FAILURE.json',wire(dict(completed=False,error=repr(exc),counts=counts,
            automatic_retry=False,scientific_execution_admitted=False)),failure_tail=True)
        raise
if __name__=='__main__':raise SystemExit(main())
