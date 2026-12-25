"""Fixed-environment primitives; no scientific target imported here."""
from pathlib import Path
import hashlib,json,math,os,stat,sys,types

THREADS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
REMOTE='/home/qian-qi/wsp0b80-b49-matched-dual-gradient-v1'
REAL_KEY='wsp0b80-b49-matched-dual-gradient-reviewed-once-v1'
PHASES=('prepare', 'gradient_original', 'gradient_guarded', 'exact', 'actual')
PHASE_LIMITS=dict(prepare=(10,11,25,4<<20,5<<20,250000),
    gradient_original=(30,31,50,8<<20,2<<20,1000),
    gradient_guarded=(30,31,50,8<<20,2<<20,1000),
    exact=(20,21,35,4<<20,4<<20,1500000),actual=(25,26,45,4<<20,3<<20,100000))



def need(condition,message):
    if not condition:raise ValueError(message)


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()


def unique(raw):
    def pairs(rows):
        out={}
        for k,v in rows:need(k not in out,'unique control keys');out[k]=v
        return out
    def integer(s):
        need(len(s.lstrip('-'))<=4933,'pre-int digits');return int(s)
    def floating(s):
        v=float(s);need(math.isfinite(v),'finite control numbers');return v
    return json.loads(raw,object_pairs_hook=pairs,parse_int=integer,parse_float=floating,
        parse_constant=lambda _x:need(False,'finite JSON'))


class Bytes:
    def __init__(self,cap,budget=lambda:None):
        self.cap,self.budget=cap,budget;self.charged=self.completed=0;self.rows=[]

    def read(self,path,expected=None,cap=8<<20):
        self.budget();path=Path(path)
        need(path.is_absolute() and '..' not in path.parts,'absolute pinned path')
        for part in (path,*path.parents):need(not part.is_symlink(),'no path symlink')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            a=os.fstat(fd);n=a.st_size
            need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=n<=cap and self.charged+n<=self.cap,
                'regular bounded full read')
            if expected is not None:need(n==expected['bytes'],'expected extent')
            self.charged+=n;parts=[];left=n
            while left:
                self.budget();piece=os.read(fd,min(left,65536));need(bool(piece),'no short read')
                parts.append(piece);left-=len(piece);self.completed+=len(piece)
            b=os.fstat(fd)
            need(all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable fd')
        finally:os.close(fd)
        raw=b''.join(parts);identity=pin(raw)
        need(expected is None or identity=={k:expected[k] for k in ('bytes','sha256')},'full SHA')
        self.rows.append(dict(path=str(path),**identity));return raw


def write(path,raw,*,cap=8<<20):
    path=Path(path);need(type(raw) is bytes and len(raw)<=cap,'bounded create-only control write')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view[:65536]);need(n>0,'complete control write');view=view[n:]
        os.fsync(fd);need(os.fstat(fd).st_size==len(raw),'complete extent')
    finally:os.close(fd)
    return dict(path=str(path),**pin(raw))


def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def load(name,raw,root):
    need(type(raw) is bytes and name not in sys.modules,'one exact source module')
    module=types.ModuleType(name);module.__file__=str(root/(name+'.py'));module.__package__=''
    sys.modules[name]=module
    exec(compile(raw,module.__file__,'exec'),module.__dict__)
    return module


def resources():
    return dict(phases={k:dict(cpu_soft=v[0],cpu_hard=v[1],wall=v[2],output=v[3],research_reads=v[4],
        guarded_fraction_calls=v[5]) for k,v in PHASE_LIMITS.items()},
        controller_cpu_soft=4,controller_cpu_hard=5,controller_wall=170,
        total_cpu_soft=119,total_cpu_hard_sum=125,external_timeout=180,H_timeout=190,
        AS_bytes=768<<20,H_memory_bytes=960<<20,total_output_bytes=32<<20,
        single_cpu=True,nice=15,file_cap=8<<20,child_log_cap=64<<10,
        controller_output_cap=4<<20,controller_read_cap=64<<20,
        per_numeric_phase_runtime_hash_read_cap=256<<20,expansion_cap=256<<20,
        fraction_value_bits=16384,fraction_preoperation_bits=32770,
        parent_prefork_cpu_soft=4,parent_prefork_cpu_hard=31,parent_prefork_SIGXCPU_default_fatal=True,
        integrated_qualification_before_any_real_payload=True,
        phase_research_read_partition_sum=16<<20,numerical_phases=4,
        phase_output_partition_sum=28<<20,parent_and_logs_partition=4<<20)
