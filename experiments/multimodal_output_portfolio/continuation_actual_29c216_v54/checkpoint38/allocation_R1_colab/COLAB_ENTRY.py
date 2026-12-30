"""One exact original R1 producer under official private CPU600.
Complete original artifacts use continuous binary transport; no math imports.
"""
import time
START=time.monotonic()
import os
import signal
CHILD=None
def kill_child():
    if CHILD is not None and CHILD.poll() is None:
        try:os.killpg(CHILD.pid,signal.SIGKILL)
        except ProcessLookupError:pass


def hard_exit(*unused):
    try:kill_child()
    finally:os._exit(124)

signal.signal(signal.SIGALRM,hard_exit)
signal.setitimer(signal.ITIMER_REAL,max(.001,START+240-time.monotonic()))
import hashlib
import io
import json
from pathlib import Path,PurePosixPath
import re
import resource
import stat
import struct
import subprocess
import sys
import traceback
import zipfile
sys.dont_write_bytecode=True
MATH=PRODUCER=None
FILE_CAP=4<<20
CONTENT_CAP=40<<20
ARCHIVE_CAP=48<<20
TASK='ndu-four-modal-allocation-early-bounds-colab-29c21622-v1'
PROFILE='ndu.four-modal-allocation.early-bounds.private-colab.v1'
MATH_MF={'bytes': 6436, 'sha256': '03e8aea347a2ce85eaac45849180f48373c94fcf774e1eebb28165cf770b64fc'}
MATH_ZIP={'bytes': 108257, 'sha256': '9060f4d548d08d31e71d6e4bd237eacf783a84317d78385112b547e62d76b4a4'}
FLAGS=('mathematical_source_and_scope_reviewed', 'whole_carrier_and_failure_preservation_reviewed', 'official_private_CPU600_and_complete_parts_reviewed', 'independent_saved_math_and_lifecycle_boundary_reviewed')
PROCESS_PROFILE={'name': 'private-cpu-process-600-as16g-v1', 'wall_seconds': 600, 'cpu_soft_seconds': 550, 'cpu_hard_seconds': 560, 'address_space_bytes': 17179869184, 'file_bytes': 4194304, 'nofile': 64, 'core_bytes': 0, 'nice': 15, 'affinity_count': 1, 'scope': 'scientific-child-process', 'cgroup_enforced': False, 'aggregate_memory_or_CPU_quota_claimed': False}


def need(ok,message):
    if not ok:raise ValueError(message)


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def encode(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()


def parse(raw):
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'Unique original JSON field');result[key]=value
        return result
    def invalid(value):raise ValueError('Nonfinite JSON constant: '+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def token(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def real(path):
    p=Path(path)
    need(p.is_absolute() and '..' not in p.parts and p==p.resolve()
         and all(stat.S_ISDIR(os.lstat(x).st_mode) for x in p.parents),'Canonical path and real parent directories')
    return p


def safe(name):
    need(type(name) is str and 0<len(name)<=256 and name.isascii(),'Finite ASCII member name')
    p=PurePosixPath(name)
    need(p.as_posix()==name and not p.is_absolute() and '..' not in p.parts and '\\' not in name and '\0' not in name,'Safe member name')


class Clock:
    def __init__(self,role):
        self.work,self.close_seconds,self.total=((195,45,240) if role=='producer' else (105,45,150))
        self.end=START+self.work;self.closing=False
        signal.signal(signal.SIGALRM,self.alarm);signal.signal(signal.SIGXCPU,self.alarm);self.arm()
    def arm(self):signal.setitimer(signal.ITIMER_REAL,max(.001,self.end-time.monotonic()))
    def close(self):
        if not self.closing:
            self.closing=True;self.end=min(START+self.total,time.monotonic()+self.close_seconds);self.arm()
    def alarm(self,*unused):
        kill_child()
        if self.closing:os._exit(124)
        self.close();raise TimeoutError('Carrier work/CPU deadline; own child killed, close deadline locked')
    def check(self):
        if time.monotonic()>=self.end:self.alarm()


def limits(role):
    wanted={'CPU':(180,210) if role=='producer' else (120,150),'AS':(256<<20,256<<20),
            'FSIZE':(4<<20,4<<20),'NOFILE':(64,64),'CORE':(0,0)}
    for name,value in wanted.items():
        which=getattr(resource,'RLIMIT_'+name);old=resource.getrlimit(which)
        need(all(o==resource.RLIM_INFINITY or o>=v for o,v in zip(old,value)),'Inherited resource capacity: '+name)
        resource.setrlimit(which,value)
    allowed=sorted(os.sched_getaffinity(0));need(bool(allowed),'An actual allowed CPU')
    os.sched_setaffinity(0,{allowed[0]});current=os.nice(0)
    if current<15:os.nice(15-current)
    return {'actual_rlimits':{n:list(resource.getrlimit(getattr(resource,'RLIMIT_'+n))) for n in wanted},
            'allowed_before':allowed,'affinity':sorted(os.sched_getaffinity(0)),'nice':os.nice(0),
            'declared_normal_host':'colab-scientific-child','cloud_attestation':None,'cgroup_enforced_by_this_code':False}


def read(path,cap,clock,expected=None):
    clock.check();p=real(path);before=os.lstat(p)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_uid==os.geteuid()
         and 0<=before.st_size<=cap,'Owned bounded complete regular file')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        need(token(os.fstat(fd))==token(before),'Opened original descriptor')
        parts=[];count=0
        while True:
            clock.check();body=os.read(fd,min(65536,cap-count+1))
            if not body:break
            count+=len(body);need(count<=cap,'Whole file byte limit');parts.append(body)
        need(count==before.st_size and token(before)==token(os.fstat(fd))==token(os.lstat(p)),
             'Complete EOF and stable original; access time excluded')
    finally:os.close(fd)
    raw=b''.join(parts)
    if expected is not None:need(pin(raw)==expected,'Exact whole original pin')
    return raw,token(before)


def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def directory(path,clock):
    clock.check();p=real(path);p.mkdir(mode=0o700);sync(p.parent)
    need(os.lstat(p).st_uid==os.geteuid(),'New owned directory')


def put(path,body,clock,cap=2<<20):
    clock.check();p=real(path);need(type(body) is bytes and len(body)<=cap,'Bounded original byte artifact')
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        remaining=memoryview(body)
        while remaining:
            clock.check();n=os.write(fd,remaining);need(n>0,'Complete write progress');remaining=remaining[n:]
        os.fsync(fd)
    finally:os.close(fd)
    sync(p.parent);actual,unused=read(p,cap,clock);need(actual==body,'Create-only fsync/readback exact artifact')
    return pin(body)


def inventory(root,manifest_pin,clock):
    root=real(root);need(stat.S_ISDIR(os.lstat(root).st_mode),'Real source root')
    raw,t=read(root/'SOURCE_MANIFEST.json',128<<10,clock,manifest_pin);mf=parse(raw)
    need(type(mf['files']) is dict and 1<=len(mf['files'])<=64,'Finite full source manifest')
    paths=list(root.rglob('*'));need(len(paths)<=128,'Bounded source namespace')
    need(all(stat.S_ISDIR(os.lstat(p).st_mode) or stat.S_ISREG(os.lstat(p).st_mode) for p in paths),'No source links/devices')
    need({p.relative_to(root).as_posix() for p in paths if p.is_file()}==set(mf['files'])|{'SOURCE_MANIFEST.json'},'Exact source namespace')
    files={'SOURCE_MANIFEST.json':raw};rows={'SOURCE_MANIFEST.json':{'pin':pin(raw),'token':t}}
    for name,expected in sorted(mf['files'].items()):
        safe(name);body,t=read(root/name,2<<20,clock,expected);files[name]=body;rows[name]={'pin':expected,'token':t}
    need(sum(len(b) for b in files.values())<=4<<20,'Whole small source cap')
    return files,{'root':str(root),'manifest':manifest_pin,'files':rows}


def copy_files(files,destination,clock):
    directory(destination,clock);made={destination}
    for name,body in sorted(files.items()):
        safe(name);path=destination/name
        for parent in reversed(path.parents):
            if destination in parent.parents and parent not in made:
                directory(parent,clock);made.add(parent)
        put(path,body,clock)
    for parent in sorted(made,key=lambda p:len(p.parts),reverse=True):sync(parent)


def math_outputs(role,files,stdout,stderr,return_code):
    need(return_code==0 and stderr==b'' and len(stdout.splitlines())==1,'Actual child exit zero, complete single stdout, empty stderr')
    said=parse(stdout)
    if role=='producer':
        expected={'STATE.json','RESULT.json','SOURCE_BEFORE.json','SOURCE_AFTER.json'}|{'TRACE_'+format(i,'02d')+'.jsonl' for i in range(8)}
        need(set(files)==expected,'All twelve original producer artifacts')
        state=parse(files['STATE.json']);result=parse(files['RESULT.json'])
        need(said==state and state['passed'] is True and state['error'] is None and 'preservation_error' not in state
             and state['completed_cases']==8 and state['schema']=='four_modal_allocation.early_bounds.execution.v1','STATE/stdout complete and no preservation failure')
        need(set(state['outputs'])==expected-{'STATE.json'} and all(pin(files[n])==p for n,p in state['outputs'].items()),'Every original producer artifact pin')
        before=parse(files['SOURCE_BEFORE.json']);after=parse(files['SOURCE_AFTER.json'])
        need(before==after and before['SOURCE_MANIFEST.json']==MATH_MF,'Mathematical source before/after identity')
        need(result['passed'] is True and result['source_manifest']==MATH_MF and result['case_count']==len(result['cases'])==8
             and set(result['traces'])=={n for n in expected if n.startswith('TRACE_')}
             and all(result['traces'][n]==pin(files[n]) for n in result['traces']),'Complete original mathematical result')
        need(result['records']==sum(x['records'] for x in result['cases'])<=969
             and result['updates']==sum(x['updates'] for x in result['cases'])<=960
             and all(x['status'] in ('CONDITIONAL_GAP_CERTIFIED','BUDGET_HOLD') for x in result['cases'])
             and result['full_W_global_optimum_claim'] is False and result['hard_codec_gain_claim'] is False,'Finite counts and every original HOLD')
        return {'passed':True,'role':role,'result':pin(files['RESULT.json']),
                'case_statuses':[{k:x[k] for k in ('case','status','global_conditional_gap_upper','target_gap')} for x in result['cases']],
                'all_gaps_certified':all(x['status']=='CONDITIONAL_GAP_CERTIFIED' for x in result['cases']),
                'records':result['records'],'updates':result['updates'],'mathematical_saved_checker_pending':True}
    need(set(files)=={'RESULT.json'},'One complete independent checker report')
    result=parse(files['RESULT.json'])
    need(set(said)=={'passed','RESULT','error','preservation_error'} and said['passed'] is True
         and said['error'] is None and said['preservation_error'] is None and said['RESULT']==pin(files['RESULT.json']),
         'Actual checker exit/stdout/result and no preservation failure')
    need(result['schema']=='four_modal_allocation.early_bounds.saved_reader.v1' and result['passed'] is True and result['error'] is None
         and len(result['cases'])==8 and result['producer_imports']==result['new_solver_points']==result['new_sqrt_searches']==0
         and result['physical_model_kernel_codec_calls']==0 and result['runtime_normal_owned_lifecycle_root_admission'] is None,
         'Original independent saved arithmetic; external normal admission is separate')
    return {'passed':True,'role':role,'result':pin(files['RESULT.json']),'saved_checks':result['checks'],
            'case_statuses':result['cases'],'producer_imports':0,'new_solver_points':0,'new_sqrt_searches':0}


def execute_child(role,clock,work):
    global CHILD
    argv=child_argv(role);cap=180 if role=='producer' else 90
    request={'argv':argv,'cwd':str(MATH),'stdin':'DEVNULL','wall_timeout_seconds':cap,
             'environment':{'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8'},
             'source_manifest':MATH_MF,'new_child_session':True,'automatic_retry':False}
    put(work/'CHILD_REQUEST.json',encode(request),clock)
    need(not os.path.lexists(work/'math_output'),'One new child-owned mathematical output directory')
    outfd=os.open(work/'child.stdout',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    errfd=os.open(work/'child.stderr',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    sync(work);started=False;timed_out=False;return_code=None;failure=None;began=time.monotonic()
    try:
        clock.check();need(not clock.closing and CHILD is None,'Exactly one fresh child launch')
        CHILD=subprocess.Popen(argv,cwd=str(MATH),stdin=subprocess.DEVNULL,stdout=outfd,stderr=errfd,
                               env=request['environment'],close_fds=True,start_new_session=True)
        started=True
        try:return_code=CHILD.wait(timeout=max(.001,min(cap,clock.end-time.monotonic())))
        except subprocess.TimeoutExpired:
            timed_out=True;kill_child();return_code=CHILD.wait(timeout=5)
            raise TimeoutError('Fixed child hard wall deadline')
    except BaseException as exc:
        timed_out=timed_out or isinstance(exc,TimeoutError)
        failure={'type':type(exc).__name__,'message':str(exc)};kill_child()
        if CHILD is not None and return_code is None:
            try:return_code=CHILD.wait(timeout=5)
            except BaseException:pass
    finally:
        os.fsync(outfd);os.fsync(errfd);os.close(outfd);os.close(errfd);sync(work)
    stdout,unused=read(work/'child.stdout',4<<20,clock);stderr,unused=read(work/'child.stderr',4<<20,clock)
    process={'role':role,'argv':argv,'started':started,'pid':None if CHILD is None else CHILD.pid,
             'return_code':return_code,'timed_out':timed_out,'error':failure,'launch_attempts':1,
             'elapsed_seconds':time.monotonic()-began,'stdout':pin(stdout),'stderr':pin(stderr),
             'single_allowed_CPU_inherited':True,'automatic_retry':False}
    put(work/'CHILD_PROCESS.json',encode(process),clock)
    need(failure is None and started and return_code==0 and not timed_out,'Real child success; saved passed flag is insufficient')
    root=work/'math_output';files={};need(root.is_dir() and not root.is_symlink(),'Real child output directory')
    for path in sorted(root.iterdir()):
        need(path.is_file() and not path.is_symlink(),'Only mathematical output files');files[path.name]=read(path,4<<20,clock)[0]
    return math_outputs(role,files,stdout,stderr,return_code)


def bootstrap(clock, locations):
    private=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
    attpath=Path(os.environ['HEPTA_PRIVATE_INPUT_ATTESTATION'])
    out=real(attpath.parent);locations['out']=out
    need(attpath.name=='hepta-input-attestation.json' and private.is_absolute()
         and stat.S_ISDIR(os.lstat(private).st_mode),'Original private input paths')
    observed=locations.setdefault('observed',{})
    att_raw=read(attpath,128<<10,clock)[0];observed['platform/INPUT_BEFORE.original.json']=att_raw
    resource_raw=read(out/'hepta-process-resources.json',128<<10,clock)[0];observed['platform/PROCESS_BEFORE.original.json']=resource_raw
    code_raw=read(Path(__file__).absolute(),128<<10,clock)[0];observed['COLAB_ENTRY.original.py']=code_raw
    att,res=parse(att_raw),parse(resource_raw)
    identity={k:att[k] for k in ('job_id','payload_sha256','endpoint','kernel_id','session_id')}
    need(att['schema']=='hepta-colab-private-input-attestation-cpu600-v1'
         and att['all_file_bytes_verified_before_child'] is True
         and att['all_file_bytes_unchanged_after_child'] is None
         and att['input_root']==str(private)
         and att['router_binding']['task_id']==TASK,'Actual before-child private identity')
    need(set(att['router_binding'])=={'task_id','intent_sha256','account_identity_sha256'}
         and all(re.fullmatch('[0-9a-f]{64}',att['router_binding'][k]) for k in ('intent_sha256','account_identity_sha256')),
         'Exact task, account and router binding')
    maxima={'CPU':[550,560],'AS':[16<<30,16<<30],'FSIZE':[4<<20,4<<20],'NOFILE':[64,64],'CORE':[0,0]}
    need(res['schema']=='hepta-colab-private-process-resource-cpu600-v1'
         and res['identity']==identity and res['code_sha256']==pin(code_raw)['sha256']
         and res['profile']==PROCESS_PROFILE and res['actual_rlimits']==maxima
         and res['source_imports_before_limits'] is False and res['cgroup_enforced'] is False
         and res['python_executable']==sys.executable and res['python']==sys.version,
         'Official unmodified CPU600 resource/code attestation')
    need({k:list(resource.getrlimit(getattr(resource,'RLIMIT_'+k))) for k in maxima}==maxima
         and sorted(os.sched_getaffinity(0))==res['affinity'] and len(res['affinity'])==1
         and os.nice(0)==res['nice']>=15,'Actual inherited process limits')
    declared={}
    for row in att['files']:
        need(type(row) is dict and set(row)=={'name','bytes','sha256'} and row['name'] not in declared,'Unique private fields')
        declared[row['name']]={k:row[k] for k in ('bytes','sha256')}
    need(set(declared)=={'MATH_SOURCE_ORIGINALS.zip','ROOT_REVIEW.json'}=={p.name for p in private.iterdir()}
         and declared['MATH_SOURCE_ORIGINALS.zip']==MATH_ZIP
         and len(declared)<=16 and att['total_bytes']==sum(v['bytes'] for v in declared.values())<=8<<20,
         'Two complete private inputs under unchanged official caps')
    bodies={}
    for n,p in declared.items():
        body=read(private/n,4<<20,clock)[0];observed['private/'+n]=body
        need(pin(body)==p,'Exact complete attested private member');bodies[n]=body
    review=parse(bodies['ROOT_REVIEW.json'])
    need(set(review)=={'schema','passed','flags','carrier_entry','private_sources','math_manifest','carrier_source_manifest','actual_execution'}
         and review['schema']==PROFILE+'.root-review' and review['passed'] is True
         and review['flags']=={k:True for k in FLAGS}
         and review['carrier_entry']==pin(code_raw)
         and review['private_sources']=={'MATH_SOURCE_ORIGINALS.zip':MATH_ZIP}
         and review['math_manifest']==MATH_MF and review['actual_execution'] is None,'Root approval of this exact source-only profile')
    m=review['carrier_source_manifest']
    need(type(m) is dict and set(m)=={'bytes','sha256'} and type(m['bytes']) is int and 0<m['bytes']<=128<<10
         and re.fullmatch('[0-9a-f]{64}',m['sha256']),'Explicit carrier manifest independently joined by collected reader')
    return private,out,identity,code_raw,bodies,att_raw,resource_raw

def unpack_math(raw, destination, clock):
    need(pin(raw)==MATH_ZIP,'Whole original R1 source ZIP before extraction')
    end=struct.unpack('<4s4H2LH',raw[-22:])
    need(end[0]==b'PK\x05\x06' and end[1:3]==(0,0) and end[3]==end[4]==37
         and end[7]==0 and end[5]+end[6]==len(raw)-22,'Whole R1 source ZIP EOF')
    files={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows=z.infolist();need(len(rows)==37 and sum(r.file_size for r in rows)<=2<<20,'All 37 bounded source members')
        for row in rows:
            clock.check();safe(row.filename)
            need(row.filename not in files and not row.is_dir() and stat.S_ISREG(row.external_attr>>16)
                 and row.compress_type==zipfile.ZIP_DEFLATED and not row.flag_bits&1
                 and row.file_size<=512<<10,'Safe complete original source member')
            body=z.read(row);need(len(body)==row.file_size,'Whole source CRC/EOF');files[row.filename]=body
    need(pin(files['SOURCE_MANIFEST.json'])==MATH_MF,'Original R1 mathematical manifest')
    mf=parse(files['SOURCE_MANIFEST.json'])
    need(set(files)==set(mf['files'])|{'SOURCE_MANIFEST.json'}
         and all(pin(files[n])==p for n,p in mf['files'].items()),'Every original source byte before publication')
    copy_files(files,destination,clock)
    for name in sorted(files):
        fd=os.open(destination/name,os.O_RDONLY|os.O_NOFOLLOW)
        try:os.fchmod(fd,0o400);os.fsync(fd)
        finally:os.close(fd)
    for p in sorted((p for p in destination.rglob('*') if p.is_dir()),key=lambda p:len(p.parts),reverse=True):sync(p)
    sync(destination)
    actual,state=inventory(destination,MATH_MF,clock)
    need(actual==files,'Complete original extraction readback')
    return files,state

def child_argv(role):
    need(role=='producer','Exactly one mathematical producer role in cloud')
    return [sys.executable,'-E','-s','-S','-B','-u',str(MATH/'allocation_run.py'),
            '--output',str(PRODUCER/'run/math_output')]

def export_all(work,out,clock):
    paths=list(work.rglob('*'));need(len(paths)<=160,'Bounded complete work namespace')
    members={};tokens={};total=0
    for path in sorted(paths):
        clock.check();st=os.lstat(path)
        if stat.S_ISDIR(st.st_mode):continue
        name=path.relative_to(work).as_posix();safe(name)
        body,t=read(path,4<<20,clock);total+=len(body)
        need(total<=40<<20 and len(members)<95,'All observed original bytes retained without trimming')
        members[name]=body;tokens[name]=t
    index={'schema':PROFILE+'.logical-index','files':{n:pin(b) for n,b in members.items()},'tokens':tokens}
    members['FILE_INDEX.json']=encode(index)
    need(len(members['FILE_INDEX.json'])<=128<<10,'Complete bounded original inventory')
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for name,body in sorted(members.items()):
            clock.check();info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
            info.external_attr=(stat.S_IFREG|0o400)<<16;z.writestr(info,body)
    raw=memory.getvalue();need(len(raw)<=48<<20,'Whole logical ZIP finite cap; never written as one cloud file')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(set(z.namelist())==set(members),'Complete logical archive namespace')
        for name,body in members.items():
            clock.check();need(z.read(name)==body,'Every logical archive member CRC/EOF')
    parts=[]
    for i in range(16):
        offset=min(i*(3<<20),len(raw));body=raw[i*(3<<20):(i+1)*(3<<20)]
        name='ORIGINALS_'+format(i,'02d')+'.part'
        p=put(out/name,body,clock,3<<20)
        parts.append({'name':name,'offset':offset,**p})
    joined=hashlib.sha256();size=0
    for part in parts:
        body=read(out/part['name'],3<<20,clock,{k:part[k] for k in ('bytes','sha256')})[0]
        need(part['offset']==size,'Consecutive original binary ranges including empty tail parts')
        joined.update(body);size+=len(body)
    need({'bytes':size,'sha256':joined.hexdigest()}==pin(raw),'Complete lossless full logical ZIP reconstruction')
    transport={'schema':PROFILE+'.transport','logical_archive':pin(raw),'parts':parts,'members':len(members),
               'member_pins':{n:pin(b) for n,b in members.items()},'source_math_manifest':MATH_MF,
               'original_math_IO_unchanged':True,'all_observed_bytes_retained':True,
               'physical_partition_only':True,'full_single_archive_written_on_cloud':False}
    tp=put(out/'TRANSPORT_INDEX.json',encode(transport),clock,128<<10)
    return transport,tp

def main():
    global MATH,PRODUCER
    os.umask(0o077);sys.dont_write_bytecode=True
    clock=Clock('producer');locations={};out=work=private=identity=code=before=None
    bodies={};error=None;errors=[];result=None;transport=None;transport_pin=None;attempts=0
    try:
        private,out,identity,code_raw,bodies,att_raw,res_raw=bootstrap(clock,locations)
        code=pin(code_raw);lowered=limits('producer')
        MATH=out/'original_math_source_v1';PRODUCER=out/'producer_once_v1'
        directory(PRODUCER,clock);work=PRODUCER/'run';directory(work,clock)
        directory(work/'private',clock);directory(work/'platform',clock)
        for name,body in bodies.items():put(work/'private'/name,body,clock,4<<20)
        put(work/'COLAB_ENTRY.original.py',code_raw,clock,128<<10)
        put(work/'platform/INPUT_BEFORE.original.json',att_raw,clock,128<<10)
        put(work/'platform/PROCESS_BEFORE.original.json',res_raw,clock,128<<10)
        math,mathstate=unpack_math(bodies['MATH_SOURCE_ORIGINALS.zip'],MATH,clock)
        copy_files(math,work/'math_source',clock)
        before={'schema':PROFILE+'.source-before','identity':identity,'entry':code,'artifact_root':str(out),
                'private_inputs':{n:pin(b) for n,b in bodies.items()},'mathematics':mathstate,'lowered_resources':lowered}
        put(work/'CARRIER_SOURCE_BEFORE.json',encode(before),clock,128<<10)
        attempts=1;result=execute_child('producer',clock,work)
        put(work/'CARRIER_RESULT.json',encode(result),clock,128<<10)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc)[:4096],'traceback':traceback.format_exc()[-16384:]}
    finally:
        kill_child();work_end=time.monotonic();clock.close();out=out or locations.get('out')
        if work is None and out is not None:
            try:
                PRODUCER=out/'producer_once_v1';directory(PRODUCER,clock)
                work=PRODUCER/'run';directory(work,clock)
                directory(work/'private',clock);directory(work/'platform',clock)
                for name,body in locations.get('observed',{}).items():put(work/name,body,clock,4<<20)
            except BaseException as exc:errors.append({'phase':'bootstrap-read-prefix','error':repr(exc)})
        if work is not None:
            if error is not None:
                try:put(work/'FAILED_PREFIX.json',encode({'error':error,'producer_attempts':attempts}),clock,128<<10)
                except BaseException as exc:errors.append({'phase':'failure-prefix','error':repr(exc)})
            try:
                need(before is not None,'Source before must exist for successful close')
                _,aftermath=inventory(MATH,MATH_MF,clock)
                after={'schema':PROFILE+'.source-after','identity':identity,'entry':pin(read(Path(__file__).absolute(),128<<10,clock,code)[0]),
                       'private_inputs':{n:pin(read(private/n,4<<20,clock,pin(b))[0]) for n,b in bodies.items()},'mathematics':aftermath}
                need(after['entry']==before['entry'] and after['private_inputs']==before['private_inputs']
                     and after['mathematics']==before['mathematics'],'All original source bytes and tokens unchanged')
                put(work/'CARRIER_SOURCE_AFTER.json',encode(after),clock,128<<10)
            except BaseException as exc:errors.append({'phase':'source-after','error':repr(exc)})
            try:
                use=resource.getrusage(resource.RUSAGE_SELF);child=resource.getrusage(resource.RUSAGE_CHILDREN)
                process={'schema':PROFILE+'.process','identity':identity,'math_manifest':MATH_MF,'producer_attempts':attempts,
                         'error':error,'preservation_errors':list(errors),'work_wall_seconds':work_end-START,
                         'close_deadline_from_start':clock.end-START,'work_close_absolute':[195,45,240],
                         'own_CPU':[use.ru_utime,use.ru_stime],'children_CPU':[child.ru_utime,child.ru_stime],
                         'saved_math_calls':0,'saved_math_pending':True,'automatic_retry':False}
                put(work/'CARRIER_PROCESS.json',encode(process),clock,128<<10)
            except BaseException as exc:errors.append({'phase':'process','error':repr(exc)})
            try:transport,transport_pin=export_all(work,out,clock)
            except BaseException as exc:errors.append({'phase':'complete-original-transport','error':repr(exc)})
        passed=error is None and not errors and result is not None and result['passed'] is True and transport is not None
        state={'schema':PROFILE+'.state','passed':passed,'identity':identity,'math_manifest':MATH_MF,'entry':code,
               'producer_attempts':attempts,'producer_result':result,'error':error,'preservation_errors':errors,
               'transport_index':transport_pin,'logical_archive':None if transport is None else transport['logical_archive'],
               'saved_math_calls':0,'saved_math_pending':True,'owned_release_root_admission':None,
               'wall_seconds':time.monotonic()-START,'automatic_retry':False,
               'hard_close_guarantees_only_already_durable_prefix':True}
        statepin=None
        if out is not None:
            try:statepin=put(out/'CARRIER_STATE.json',encode(state),clock,128<<10)
            except BaseException as exc:passed=False;errors.append({'phase':'state','error':repr(exc)})
        clock.check();print(json.dumps({'schema':PROFILE,'passed':passed,'state':statepin,'error':error,'preservation_errors':errors},sort_keys=True,separators=(',',':')),flush=True)
        clock.check();os._exit(0 if passed else 1)

if __name__=='__main__':main()
