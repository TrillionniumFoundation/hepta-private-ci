"""Fresh isolated consumer. Only source/AST checks are authorized at author time."""
import hashlib,json,os,resource,signal,sys,time,stat
from pathlib import Path
ENTRY_CLOCK=time.monotonic()
ROOT=Path(__file__).resolve().parent.parent
SOURCE=ROOT/'source'
if not(sys.flags.isolated and sys.flags.dont_write_bytecode and sys.flags.no_site):
    raise RuntimeError('Use python3 -I -B -S')
# These literal external caps act before any new-package import.
signal.signal(signal.SIGALRM,lambda *_:os._exit(124))
signal.signal(signal.SIGXCPU,lambda *_:os._exit(125))
signal.setitimer(signal.ITIMER_REAL,240)
resource.setrlimit(resource.RLIMIT_CPU,(200,230))
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
def source_identity():
    raw=(ROOT/'SOURCE_MANIFEST.json').read_bytes()
    if len(raw)>65536:raise ValueError('Bounded source manifest')
    mf=json.loads(raw);files=mf['files']
    if type(files) is not dict or not 1<=len(files)<=200:raise ValueError('Bounded exact source members')
    total=0
    for name,info in files.items():
        if type(name) is not str or name.startswith('/') or any(x in ('','.', '..') for x in name.split('/')):raise ValueError('Relative source namespace')
        p=ROOT/name
        if p.is_symlink() or not p.is_file() or p.stat().st_size>4*1024**2:raise ValueError('Exact source namespace')
        b=p.read_bytes();total+=len(b)
        if len(b)!=info['bytes'] or hashlib.sha256(b).hexdigest()!=info['sha256']:raise ValueError('Source member changed '+name)
    if total>2*1024**2:raise ValueError('Frozen complete source-copy budget')
    observed=set()
    for p in SOURCE.rglob('*'):
        if p.is_symlink():raise ValueError('No source symlinks')
        if p.is_file():observed.add(p.relative_to(ROOT).as_posix())
    if observed!={k for k in files if k.startswith('source/')}:raise ValueError('No undeclared importable source')
    return hashlib.sha256(raw).hexdigest(),mf
def request_bytes(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<before.st_size<=65536:raise ValueError('Bounded original request')
        raw=b''
        while True:
            block=os.read(fd,65537)
            if not block:break
            raw+=block
            if len(raw)>65536:raise ValueError('Request grew')
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):raise ValueError('Request changed')
        return raw
    finally:os.close(fd)
class WorkDeadline(BaseException):pass
class Budget:
    def __init__(self,profile):
        self.P=profile;self.entry=ENTRY_CLOCK;self.math_deadline=self.entry+profile.MATH_SECONDS
        self.deadline=None;self.expired=False
        signal.signal(signal.SIGALRM,self.signal)
        signal.setitimer(signal.ITIMER_REAL,max(.000001,self.math_deadline-time.monotonic()))
    def close(self):
        if self.deadline is None:self.deadline=min(self.entry+self.P.TOTAL_SECONDS,time.monotonic()+self.P.CLOSE_SECONDS)
        signal.setitimer(signal.ITIMER_REAL,max(.000001,self.deadline-time.monotonic()))
    def signal(self,*_):
        if self.deadline is not None:os._exit(124)
        self.expired=True;self.close()
        raise WorkDeadline('Work deadline; same bounded closing interval already armed')
    def guard(self):
        now=time.monotonic()
        if self.deadline is not None:
            if now>=self.deadline:os._exit(124)
        elif self.expired or now>=self.math_deadline:self.signal()
def main():
    if len(sys.argv)!=3 or sys.argv[1]!='--request':raise ValueError('One frozen explicit request')
    request_raw=request_bytes(sys.argv[2]);request=json.loads(request_raw)
    source_sha,manifest=source_identity()
    if request.get('source_manifest_sha256')!=source_sha:raise ValueError('Exact source before package import')
    if any(x in sys.modules for x in ('profile','words','dyadic')):raise RuntimeError('Fresh strict-module namespace')
    sys.path.insert(0,str(SOURCE))
    import profile as P
    from de_contract import json_document
    request=json_document(request_raw)
    required={'schema','profile','request_key','source_manifest_sha256','output_directory','capsule_root','capsule_pin','origin_admission_root','origin_admission_pin'}
    if set(request)!=required or request['schema']!='ndu.digital-endpoint.run.v1' or request['profile']!=P.SCHEMA or request['request_key']!=P.KEY:raise ValueError('Exact new request')
    if (P.MATH_SECONDS,P.CLOSE_SECONDS,P.TOTAL_SECONDS,P.CPU_LIMIT,P.AS_LIMIT)!=(180,60,240,(200,230),512*1024**2):raise ValueError('Same literal outer caps')
    budget=Budget(P);budget.guard()
    cpus=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(cpus)})
    current=os.getpriority(os.PRIO_PROCESS,0)
    if current<15:os.nice(15-current)
    for key in ('output_directory','capsule_root','origin_admission_root'):
        if type(request[key]) is not str or not Path(request[key]).is_absolute():raise ValueError('Actual absolute paths; null template rejected')
    out=Path(request['output_directory'])
    if out.exists() or out.with_suffix('.original.zip').exists():raise ValueError('Create-only output/archive; no implicit retry')
    st=os.statvfs(out.parent)
    if st.f_bavail*st.f_frsize<P.FREE_DISK:raise ValueError('Independent complete evidence disk budget')
    import de_run
    return de_run.execute(ROOT,manifest,source_sha,request_raw,request,budget,source_identity)
if __name__=='__main__':
    try:code=main()
    except BaseException:
        import traceback
        traceback.print_exc();sys.stderr.flush();os._exit(1)
    sys.stdout.flush();sys.stderr.flush();os._exit(code)
