"""One saved-result implication; zero CSR, solver, model or policy access."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,os,re,resource,signal,stat,struct,sys,time

ROOT=Path(__file__).resolve().parent
CPU0,WALL0=time.process_time(),time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(2,2));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(128<<10,128<<10));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.nice(15)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});sys.set_int_max_str_digits(6000)
def need(ok,why):
    if not ok:raise ValueError(why)
def stop(_a,_b):raise TimeoutError('fixed internal 4 second alarm')
signal.signal(signal.SIGALRM,stop);signal.alarm(4)
def check():need(time.process_time()-CPU0<2 and time.monotonic()-WALL0<4,'whole operation budget')
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
READS=[];READ_BYTES=0;OPS=0;MAX_BITS=0;WRITTEN=0;ALLOWED=set();OUTPUT=set();OPENS=[];DIRS=set()
def read(path,identity):
    global READ_BYTES
    need(path.is_absolute() and not path.is_symlink(),'absolute nonsymlink input')
    size=identity['bytes'];need(size<=128<<10 and READ_BYTES+size<=1<<20,'pre-read total cap');READ_BYTES+=size
    check();fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==size,'regular exact extent')
        parts=[];left=size
        while left:
            check();b=os.read(fd,min(left,65536));need(bool(b),'complete input');parts.append(b);left-=len(b)
        z=os.fstat(fd);need(all(getattr(a,k)==getattr(z,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable descriptor')
    finally:os.close(fd)
    raw=b''.join(parts);need(pin(raw)==identity,'complete input SHA');READS.append(dict(path=str(path),**identity));return raw
def unique(raw):
    def pairs(rows):
        d={}
        for k,v in rows:need(k not in d,'unique JSON keys');d[k]=v
        return d
    def integer(s):need(len(s.lstrip('-'))<=4933,'bounded JSON integer');return int(s)
    def floating(s):x=float(s);need(math.isfinite(x),'finite JSON scalar');return x
    return json.loads(raw,object_pairs_hook=pairs,parse_int=integer,parse_float=floating,parse_constant=lambda _:need(False,'finite JSON'))
def unwrap(x):
    if x.get('status')=='fulfilled':x=x['value']
    need(x.get('isError') is not True,'successful saved tool response');return unique(x['content'][0]['text'].encode())
def debit(bits):
    global OPS,MAX_BITS
    need(bits<=16384 and OPS<100000,'pre-operation integer/operation cap');OPS+=1;MAX_BITS=max(MAX_BITS,bits)
    if OPS%128==0:check()
def valid(x):need(type(x) is F and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=16384,'bounded Fraction');return x
def exact(s):
    need(type(s) is str and re.fullmatch(r'-?[0-9]+(?:/[0-9]+)?',s),'Fraction lexical form')
    p=s.split('/');need(all(len(x.lstrip('-'))<=4933 for x in p),'pre-int digit cap');debit(16384)
    x=valid(F(int(p[0]),int(p[1]) if len(p)==2 else 1));need(str(x)==s,'canonical Fraction');return x
def add(a,b,subtract=False):
    valid(a);valid(b);debit(max(abs(a.numerator).bit_length()+b.denominator.bit_length(),abs(b.numerator).bit_length()+a.denominator.bit_length(),a.denominator.bit_length()+b.denominator.bit_length())+1)
    return valid(a-b if subtract else a+b)
def mul(a,b):
    valid(a);valid(b);debit(max(abs(a.numerator).bit_length()+abs(b.numerator).bit_length(),a.denominator.bit_length()+b.denominator.bit_length()));return valid(a*b)
def word(w):
    e=(w>>52)&2047;need(e!=2047,'finite raw multiplier');n=w&((1<<52)-1)
    if e:n|=1<<52;p=e-1023-52
    else:p=-1074
    if w>>63:n=-n
    debit(2100);return valid(F(n<<p,1) if p>=0 else F(n,1<<(-p)))
def audit(event,args):
    need(not(event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.forkpty','os.posix_spawn','os.exec','ctypes.dlopen')),'no external execution/network')
    if event!='open':return
    p,mode,flags=args;need(type(p) in (str,bytes),'no descriptor reopen');p=os.fsdecode(p)
    write=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_APPEND|os.O_TRUNC))
    need(p in (OUTPUT if write else ALLOWED) or (not write and p in DIRS and flags&os.O_DIRECTORY),'closed read/write scope')
    need(len(OPENS)<128,'bounded open log');OPENS.append(dict(path=p,write=write))
def save(name,data):
    global WRITTEN
    check();raw=(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False,default=str)+'\n').encode()
    need(WRITTEN+len(raw)<=128<<10,'pre-write total cap');WRITTEN+=len(raw);p=OUT/name;OUTPUT.add(str(p))
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        v=memoryview(raw)
        while v:n=os.write(fd,v);need(n>0,'whole output write');v=v[n:]
        os.fsync(fd)
    finally:os.close(fd)
    return dict(path=str(p),**pin(raw))

need(len(sys.argv)==2 and re.fullmatch('[0-9a-f]{64}',sys.argv[1]),'fixed protocol SHA')
proto=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();need(len(proto)<=128<<10 and hashlib.sha256(proto).hexdigest()==sys.argv[1],'frozen protocol')
P=unique(proto);READ_BYTES+=len(proto);need(P['status']=='FROZEN_REVIEWED_ONCE' and P['margin']=='1/1099511627776','fixed criterion')
read(ROOT/'run_once.py',P['source']);ALLOWED={x['path'] for x in P['inputs'].values()};need(len(ALLOWED)==6,'six fixed saved inputs')
OUT=ROOT/'output_once';OUT.mkdir(mode=0o700);DIRS.update((str(OUT),str(ROOT)));sys.addaudithook(audit)
lock=OUT/'ONCE.lock';OUTPUT.add(str(lock));fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.fsync(fd);os.close(fd)
save('START.json',dict(event=P['event'],protocol_sha256=sys.argv[1],original_event_replayed=False))
try:
    raw={k:read(Path(v['path']),{q:v[q] for q in ('bytes','sha256')}) for k,v in P['inputs'].items()}
    r,w=unique(raw['result']),unique(raw['witness']);s,l=unwrap(unique(raw['status'])),unwrap(unique(raw['logs']))
    need(s['job_id']==l['job_id']==P['original_job_id'] and s['state']=='succeeded' and s['exit_code']==0 and s['output_complete'] and s['output_durable'] and s['terminal_publication_confirmed'] and not s['timed_out'] and not s['cancelled'],'original durable success')
    for name in ('stdout','stderr'):
        x=l[name];data=bytes.fromhex(x['bytes_hex']);need(data==x['text'].encode() and x['offset']==0 and x['eof'] and x['size']==x['next_offset']==len(data),'full original log')
        need(s['log_bytes'][name]==dict(seen=len(data),stored=len(data)) and s['log_synced'][name] and not s['log_truncated'][name] and s['log_errors'][name] is None,'synced original log')
    outer=unique(l['stdout']['text'].encode());need(outer['complete'] and outer['event']==P['original_event'] and {k:outer['result'][k] for k in ('bytes','sha256')}==pin(raw['result']),'original log binds result')
    need(r['complete'] and r['verified'] and r['witness']==w and w['verified'] and not w['lambda_clipped'] and r['new_dual_calls']==1 and r['original_primal_replayed'] is False,'original exact interval result')
    need(pin(raw['lambda'])=={k:r['multiplier'][k] for k in ('bytes','sha256')} and len(raw['lambda'])==36552,'unchanged full multiplier')
    total=F(0);positive=0
    for (bits,) in struct.iter_unpack('<Q',raw['lambda']):
        v=word(bits);need(v>=0,'nonnegative multiplier');total=add(total,v);positive+=v>0
    need(positive==w['lambda_positive_count']==23 and total==exact(w['lambda_sum_exact']),'saved word sum matches original Fraction')
    delta=exact(w['delta_lower']);need(delta>0,'positive original gap');margin=F(1,1<<40)
    threshold=mul(margin,total);gap=add(delta,threshold,subtract=True)
    result=dict(complete=True,event=P['event'],original_job_id=P['original_job_id'],delta_lower=delta,
        lambda_sum_exact=total,margin=margin,margin_times_sum=threshold,delta_minus_margin_times_sum=gap,
        margin_free_same_affine_box_infeasible=gap>0,positive_lambda=positive,lambda_word_count=4569,
        lambda_normalization_assumed=False,theory=P['inputs']['theory'],no_CSR_LP_model_DP_candidate=True,
        scope='fixed teacher support/directional coordinate box, zero-margin weak exact affine constraints only',
        does_not_prove_actual_F64_argmax_impossible=True)
except Exception as exc:
    result=dict(complete=False,error_type=type(exc).__name__,error=str(exc)[:2048],automatic_retry=False)
result.update(Fraction_operations=OPS,max_pre_integer_bits=MAX_BITS,read_bytes=READ_BYTES,
    CPU_before_result_serialization=time.process_time()-CPU0,wall_before_result_serialization=time.monotonic()-WALL0)
save('INPUT_READS.json',READS);save('OPEN_AUDIT.json',OPENS);ref=save('RESULT.json',result)
for directory in (OUT,ROOT):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
print(json.dumps(dict(complete=result['complete'],result=ref,output_bytes=WRITTEN,
    CPU_after_fsync_before_stdout_flush=time.process_time()-CPU0,
    wall_after_fsync_before_stdout_flush=time.monotonic()-WALL0),sort_keys=True),flush=True)
raise SystemExit(0 if result['complete'] else 1)
