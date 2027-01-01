"""Create-only source transport and AST parsing; never imports science code."""
import sys,time
STARTED=time.monotonic()
import argparse,ast,base64,hashlib,io,json,os,resource,signal,stat,traceback,zipfile
from pathlib import Path,PurePosixPath
CAP=1024**2
ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/wsp-pred-fresh-seed-bd719729-v4')

def need(ok,msg):
    if not ok:raise ValueError(msg)
def unique(pairs):
    result={}
    for k,v in pairs:need(k not in result,'DUPLICATE_KEY');result[k]=v
    return result
def load(raw):
    def bad(x):raise ValueError('NONFINITE_JSON:'+x)
    return json.loads(raw,object_pairs_hook=unique,parse_constant=bad)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def identity(raw):return {'bytes':len(raw),'sha256':digest(raw)}
def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def write(p,raw):
    need(len(raw)<=2*CAP,'FILE_BYTE_BOUND')
    with p.open('xb') as f:os.fchmod(f.fileno(),0o600);f.write(raw);f.flush();os.fsync(f.fileno())
    need(p.read_bytes()==raw,'FULL_BYTE_READBACK')
def main():
    resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_AS,(256*CAP,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(2*CAP,)*2)
    def alarm(*_):raise TimeoutError('STAGE_ABSOLUTE_30_SECONDS')
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+30-time.monotonic()))
    p=argparse.ArgumentParser();p.add_argument('--payload-sha256',required=True);args=p.parse_args()
    raw=sys.stdin.buffer.read(CAP+1)
    need(len(raw)<=CAP and digest(raw)==args.payload_sha256,'BOUNDED_EXACT_INPUT_PAYLOAD')
    v=load(raw);need(v['schema']=='hepta.pred-fresh-source-materialization.v4' and v['root']==str(ROOT),'FIXED_ROOT_AND_SCHEMA')
    need(sys.implementation.name=='cpython' and sys.version_info[:3]==(3,12,3),'EXPECTED_SOURCE_PARSER')
    need(ROOT.is_absolute() and ROOT.resolve()==ROOT and not ROOT.exists(),'CREATE_ONLY_NEW_SOURCE_ROOT')
    zipped=base64.b64decode(v['archive_base64'],validate=True)
    need(identity(zipped)==v['archive'] and len(zipped)<=CAP,'FROZEN_ARCHIVE_IDENTITY')
    expected={d['path']:{k:d[k] for k in ('bytes','sha256')} for d in v['files']}
    need(len(expected)==len(v['files'])==35,'COMPLETE_35_MEMBER_SOURCE_ARCHIVE')
    with zipfile.ZipFile(io.BytesIO(zipped)) as z:
        need(len(z.infolist())==35 and set(z.namelist())==set(expected),'EXACT_ARCHIVE_MEMBER_SET')
        need(sum(x.file_size for x in z.infolist())<=4*CAP,'TOTAL_UNCOMPRESSED_BOUND')
        contents={}
        for info in z.infolist():
            name=info.filename;pp=PurePosixPath(name)
            need(name==str(pp) and not pp.is_absolute() and '\\' not in name and '..' not in pp.parts and not info.is_dir(),'SAFE_NORMALIZED_MEMBER')
            need(stat.S_ISREG(info.external_attr>>16) and info.file_size<=2*CAP and not info.flag_bits&1,'REGULAR_BOUNDED_UNENCRYPTED_MEMBER')
            b=z.read(info);need(identity(b)==expected[name],'EVERY_MEMBER_SHA_AND_LENGTH');contents[name]=b
        need(z.testzip() is None,'ALL_MEMBER_CRC')
    need(identity(contents['SOURCE_FREEZE.v4.json'])==v['source_freeze'],'FREEZE_MEMBER_IDENTITY')
    freeze=load(contents['SOURCE_FREEZE.v4.json'])
    need(freeze['files_count']==34 and len(freeze['files'])==34,'FREEZE_COUNT')
    need({d['path']:{k:d[k] for k in ('bytes','sha256')} for d in freeze['files']}==
         {k:d for k,d in expected.items() if k!='SOURCE_FREEZE.v4.json'},'FROZEN_PACKAGE_CLOSURE')
    parsed=[]
    for name,b in contents.items():
        if name.endswith('.py'):ast.parse(b,filename=name);parsed.append(name)
    need(len(parsed)==18,'ALL_DECLARED_PYTHON_AST_PARSES')
    ROOT.mkdir(mode=0o700,parents=False);fsync_dir(ROOT.parent)
    write(ROOT/'STAGE_INTENT.json',wire({'schema':'hepta.pred-fresh-stage-intent.v4','payload_sha256':args.payload_sha256,
          'archive':v['archive'],'source_freeze':v['source_freeze'],'source_files':35,'scientific_execution':0}))
    package=ROOT/'package';package.mkdir(mode=0o700)
    try:
        for name,b in sorted(contents.items()):
            need(time.monotonic()<STARTED+30,'STAGE_DEADLINE')
            target=package/name;target.parent.mkdir(parents=True,exist_ok=True,mode=0o700);write(target,b)
        actual={str(p.relative_to(package)):identity(p.read_bytes()) for p in package.rglob('*') if p.is_file()}
        need(actual==expected and not any(p.is_symlink() for p in package.rglob('*')),'ACTUAL_EXACT_SOURCE_CLOSURE')
        for d in sorted((p for p in package.rglob('*') if p.is_dir()),reverse=True):fsync_dir(d)
        fsync_dir(package)
        result={'schema':'hepta.pred-fresh-source-materialized.v4','completed':True,'source_freeze':v['source_freeze'],
          'source_archive':v['archive'],'payload_sha256':args.payload_sha256,'package_root':str(package),'files':actual,
          'AST_parsed':sorted(parsed),'actor_imports':0,'numpy_imports':0,'samples_generated':0,'model_calls':0,
          'SDK_VM_native_calls':0,'scientific_execution_admitted':False,'elapsed_before_receipt_fsync_seconds':time.monotonic()-STARTED}
        write(ROOT/'SOURCE_MATERIALIZATION.json',wire(result));fsync_dir(ROOT)
        need(time.monotonic()<STARTED+30,'AFTER_FSYNC_STAGE_DEADLINE')
        signal.setitimer(signal.ITIMER_REAL,0)
        print(wire({'completed':True,'receipt':identity((ROOT/'SOURCE_MATERIALIZATION.json').read_bytes()),'scientific_execution':0}).decode(),end='',flush=True)
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL,0)
        write(ROOT/'STAGE_FAILURE.json',wire({'error':repr(exc),'traceback':traceback.format_exc(),'partial_source_preserved':True,'automatic_retry':False,'scientific_execution':0}))
        raise

if __name__=='__main__':main()
