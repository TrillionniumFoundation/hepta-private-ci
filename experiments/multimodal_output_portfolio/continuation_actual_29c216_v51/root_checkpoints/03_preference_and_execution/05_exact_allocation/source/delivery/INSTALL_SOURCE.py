"""Create-only source installation from formal stdin; AST/bytes only."""
from pathlib import Path,PurePosixPath
import ast,base64,hashlib,io,json,os,resource,signal,stat,sys,time,traceback,zipfile

ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-joint-allocation-exact-29c21622-v1')
WORK,CLOSE,TOTAL=60,15,75

def need(x,m):
    if not x:raise ValueError(m)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def encode(x):return json.dumps(x,sort_keys=True,indent=2,allow_nan=False).encode('ascii')+b'\n'
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def directory(p):
    p.mkdir(mode=0o700,parents=False,exist_ok=False);sync(p.parent)
def write(p,b):
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as f:f.write(b);f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==len(b)
        and p.read_bytes()==b,'Whole created source file readback')
def safe(n):
    p=PurePosixPath(n)
    need(type(n) is str and len(n)<=512 and not p.is_absolute() and p.as_posix()==n
        and '..' not in p.parts and '\\' not in n and '\x00' not in n,'Canonical source name')
    return p

def main():
    start=time.monotonic();closing=None;rows=[];asts=[];primary=None;result=None
    def hard(*a):os._exit(124)
    def close():
        nonlocal closing
        if closing is None:closing=min(start+TOTAL,time.monotonic()+CLOSE)
        signal.signal(signal.SIGALRM,hard);signal.signal(signal.SIGXCPU,hard)
        left=closing-time.monotonic()
        if left<=0:hard()
        signal.setitimer(signal.ITIMER_REAL,left)
    def expired(*a):close();raise TimeoutError('Source install work deadline; absolute close armed')
    def check():
        if closing is not None:
            if time.monotonic()>=closing:hard()
        elif time.monotonic()>=start+WORK:expired()
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired)
    signal.setitimer(signal.ITIMER_REAL,WORK)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(60,75))
    try:
        need(ROOT.parent.resolve(strict=True)==ROOT.parent and not ROOT.exists(),'New canonical source-only root')
        raw=sys.stdin.buffer.read((1<<20)+1);need(len(raw)<=1<<20,'Formal stdin at most1MiB')
        packet=json.loads(raw);need(set(packet)=={'schema','source_manifest','archive','payload_count'}
            and packet['schema']=='ndu.joint-allocation.exact.source-install.v1','Fixed install packet')
        arc=packet['archive'];body=base64.b64decode(arc['base64'],validate=True)
        need(pin(body)=={k:arc[k] for k in ('bytes','sha256')} and len(body)<=768<<10,'Whole source archive pin')
        files={};total=0
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            need(not z.comment and len(z.infolist())<=64,'Finite complete source ZIP')
            for i in z.infolist():
                check();safe(i.filename)
                need(i.filename not in files and not i.is_dir() and not i.flag_bits&1
                    and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) and i.file_size<=1<<20,
                    'Unique bounded regular source member')
                b=z.read(i);total+=len(b);need(total<=2<<20,'Complete expanded source cap');files[i.filename]=b
        mf=json.loads(files['SOURCE_MANIFEST.json'])
        need(pin(files['SOURCE_MANIFEST.json'])==packet['source_manifest']
            and len(mf['files'])==packet['payload_count'] and set(files)==set(mf['files'])|{'SOURCE_MANIFEST.json'}
            and all(pin(files[n])==p for n,p in mf['files'].items()),'Every complete frozen source member')
        directory(ROOT);directory(ROOT/'source_package');dirs={ROOT/'source_package'}
        for name,b in sorted(files.items()):
            check();p=ROOT/'source_package'/name;q=ROOT/'source_package'
            for part in PurePosixPath(name).parts[:-1]:
                q=q/part
                if q not in dirs:directory(q);dirs.add(q)
            write(p,b);rows.append({'name':name,**pin(b)})
            if name.endswith('.py'):
                t=ast.parse(b,filename=name);compile(t,name,'exec');asts.append(name)
        for q in sorted(dirs,key=lambda p:len(p.parts),reverse=True):check();sync(q)
        actual={p.relative_to(ROOT/'source_package').as_posix() for p in (ROOT/'source_package').rglob('*') if p.is_file()}
        need(actual==set(files),'Complete final installed namespace')
        for name,b in files.items():check();need((ROOT/'source_package'/name).read_bytes()==b,'Final whole source readback')
        result={'passed':True,'source_manifest':packet['source_manifest'],'files':rows,'AST':asts,
                'source_bytes':total,'candidate_or_qualification_functions_called':0}
    except BaseException as e:primary={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    finally:
        close();out={'schema':'ndu.joint-allocation.exact.source-install-result.v1',
            'passed':primary is None and result is not None,'error':primary,'complete_result':result,
            'completed_prefix':rows,'completed_AST':asts,'elapsed_seconds':time.monotonic()-start,
            'deadline_preserves_only_durable_prefix':True,'solver_verifier_or_model_executions':0}
        if ROOT.exists():check();write(ROOT/'INSTALL_RESULT.json',encode(out));sync(ROOT)
        check();print(json.dumps({'passed':out['passed'],'files':len(rows),'AST':len(asts),
            'error':primary},sort_keys=True),flush=True);check();os._exit(0 if out['passed'] else 1)

if __name__=='__main__':main()
