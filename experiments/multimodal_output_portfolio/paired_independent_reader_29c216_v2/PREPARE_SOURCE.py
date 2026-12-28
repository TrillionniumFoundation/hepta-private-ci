"""Create-only source materialization. No reader/candidate import or call."""
from pathlib import Path
import ast,base64,hashlib,json,os,resource,signal,sys,zipfile
ROOT=Path('/home/qian-qi/work/ndu-hard-lower-paired-independent-readback-29c21622-v2')
PACKET=Path(str(ROOT)+'.SOURCE_PACKET.json')
PACKET_BYTES=213681
PACKET_SHA='eb55569c7ea9e74052046fd93c9dd07c5d4a3757fdef082d21a7c076c124e8a8'
MF_SHA='5549e845f2f5412df7a31febaf9aa2dc4fc85bc5a72a1229c461062e63184414'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def js(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def directory(p):
    if p.exists():
        if p.is_symlink() or not p.is_dir():raise ValueError('Real source-only directory')
        return
    directory(p.parent);p.mkdir();sync(p);sync(p.parent)
def write(p,b):
    directory(p.parent)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    sync(p.parent)
    if p.read_bytes()!=b:raise OSError('Whole source-only original readback')
def main():
    resource.setrlimit(resource.RLIMIT_CPU,(60,60));resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    def expired(_s,_f):raise TimeoutError('Source-only90s ceiling')
    signal.signal(signal.SIGALRM,expired);signal.alarm(90)
    if len(sys.argv)!=1 or PACKET.is_symlink() or PACKET.stat().st_size!=PACKET_BYTES:raise ValueError('One exact source packet')
    raw=PACKET.read_bytes()
    if pin(raw)!={'bytes':PACKET_BYTES,'sha256':PACKET_SHA}:raise ValueError('Exact packet SHA')
    value=json.loads(raw);members={}
    if value['schema']!='paired.reader.create-only-source-packet.v2' or len(value['files'])!=23:raise ValueError('Exact23 source payloads')
    for item in value['files']:
        name=item['name'];rel=Path(name)
        if rel.is_absolute() or '..' in rel.parts or name in members or rel.as_posix()!=name:raise ValueError('Confined unique source name')
        body=base64.b64decode(item['base64'],validate=True)
        if pin(body)!={k:item[k] for k in ('bytes','sha256')}:raise ValueError('Whole source member SHA')
        members[name]=body
    if sum(len(b) for b in members.values())>1<<20:raise ValueError('Small full source closure')
    if pin(members['SOURCE_MANIFEST.json'])['sha256']!=MF_SHA:raise ValueError('Frozen reader MF')
    mf=json.loads(members['SOURCE_MANIFEST.json'])
    if set(members)!={'SOURCE_MANIFEST.json'}|set(mf['files']):raise ValueError('Complete manifest membership')
    for n,p in mf['files'].items():
        if pin(members[n])!=p:raise ValueError('All22 manifest members')
    # The unique owned root itself must not already exist. No retry or overlay.
    ROOT.mkdir();sync(ROOT);sync(ROOT.parent)
    original_error=None;report=None
    try:
        source=ROOT/'source_package';directory(source)
        write(ROOT/'SOURCE_PACKET.original.json',raw)
        write(ROOT/'PREPARE_SOURCE.original.py',Path(__file__).read_bytes())
        asts=[]
        for n,b in members.items():
            write(source/n,b)
            if n.endswith('.py'):compile(ast.parse(b,filename=n),n,'exec');asts.append(n)
        if len(asts)!=14:raise ValueError('Exactly14 AST/compile checks, no imports')
        report={'passed':True,'source_manifest_sha256':MF_SHA,'files':{n:pin(b) for n,b in members.items()},
                'python_AST_compile':asts,'reader_calls':0,'candidate_imports':0,'model_native_target_calls':0}
        write(ROOT/'STATIC_REPORT.json',js(report))
        output=ROOT/'STATIC.original.zip'
        originals={p.relative_to(ROOT).as_posix():p for p in ROOT.rglob('*') if p.is_file()}
        with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for n,p in sorted(originals.items()):z.write(p,n)
        with output.open('rb') as f:os.fsync(f.fileno())
        sync(ROOT)
        with zipfile.ZipFile(output) as z:
            if set(z.namelist())!=set(originals):raise ValueError('Complete static archive')
            for n,p in originals.items():
                if z.read(n)!=p.read_bytes():raise ValueError('Complete static archive SHA/CRC/EOF')
        receipt={'passed':True,'archive':{'path':str(output),**pin(output.read_bytes())},
                 'files':len(members),'python_AST_compile':len(asts),'new_scientific_calls':0}
        write(ROOT/'STATIC_RECEIPT.json',js(receipt));print(json.dumps(receipt,sort_keys=True),flush=True)
        return 0
    except BaseException as error:
        original_error={'type':type(error).__name__,'message':str(error),'reader_calls':0,'candidate_calls':0}
        write(ROOT/'PREPARATION_FAILED.json',js(original_error));raise
    finally:signal.alarm(0)
if __name__=='__main__':raise SystemExit(main())
