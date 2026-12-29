#!/usr/bin/env python3
"""Root-owned once-only pure qualification; no author execution."""
import time
ENTRY_NS=time.monotonic_ns()
import argparse,hashlib,json,os,re,resource,signal,stat,sys,traceback,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
WORK_SECONDS,CLOSE_SECONDS,TOTAL_SECONDS=120,30,150
CPU_SOFT,CPU_HARD,AS_BYTES,FILE_BYTES=100,120,256*1024**2,32*1024**2

class WorkExpired(RuntimeError):pass

class Budget:
    def __init__(self):
        self.entry=ENTRY_NS/1_000_000_000;self.deadline=None
        signal.signal(signal.SIGALRM,self.alarm)
        signal.setitimer(signal.ITIMER_REAL,max(.000001,self.entry+WORK_SECONDS-time.monotonic()))
    def alarm(self,*_):
        if self.deadline is not None:os._exit(124)
        self.close()
        raise WorkExpired('Work deadline; hard closing timer already armed')
    def close(self):
        if self.deadline is None:self.deadline=min(self.entry+TOTAL_SECONDS,time.monotonic()+CLOSE_SECONDS)
        self.any()
        signal.signal(signal.SIGALRM,lambda *_:os._exit(124))
        signal.setitimer(signal.ITIMER_REAL,max(.000001,self.deadline-time.monotonic()))
    def any(self):
        limit=self.entry+WORK_SECONDS if self.deadline is None else self.deadline
        if time.monotonic()>=limit:
            if self.deadline is not None:os._exit(124)
            self.alarm()
    def work(self):
        if self.deadline is not None:raise WorkExpired('Work permanently closed')
        self.any()

def directory_sync(path):
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
    try:os.fsync(fd)
    finally:os.close(fd)

def write(path,data,budget):
    budget.any()
    if type(data) is not bytes or len(data)>FILE_BYTES:raise ValueError('Bounded complete file')
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    directory_sync(path.parent)
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

def plain(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')

def source_read(path,cap,budget):
    budget.any();fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        first=os.fstat(fd)
        if not stat.S_ISREG(first.st_mode) or first.st_nlink!=1 or first.st_size>cap:
            raise ValueError('Regular single-link bounded source')
        pieces=[];total=0
        while True:
            budget.any();part=os.read(fd,min(65536,cap+1-total))
            if not part:break
            pieces.append(part);total+=len(part)
            if total>cap:raise ValueError('Complete source byte bound')
        last=os.fstat(fd)
    finally:os.close(fd)
    identity=lambda x:(x.st_dev,x.st_ino,x.st_mode,x.st_nlink,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    if identity(first)!=identity(last) or total!=first.st_size:raise ValueError('Stable complete source through EOF')
    return b''.join(pieces)

def inventory(expected_sha,budget):
    raw=source_read(ROOT/'SOURCE_MANIFEST.json',1024**2,budget)
    if hashlib.sha256(raw).hexdigest()!=expected_sha:raise ValueError('Exact frozen source manifest')
    files=json.loads(raw)['files']
    if type(files) is not dict or len(files)>64:raise ValueError('Fixed source map')
    actual=[]
    for p in ROOT.rglob('*'):
        budget.any();st=p.lstat()
        if stat.S_ISLNK(st.st_mode):raise ValueError('No source symlinks')
        if stat.S_ISREG(st.st_mode):actual.append(p.relative_to(ROOT).as_posix())
        elif not stat.S_ISDIR(st.st_mode):raise ValueError('Regular sources and directories')
    if sorted(actual)!=sorted([*files,'SOURCE_MANIFEST.json']):raise ValueError('All and only frozen source files')
    out=[];total=0
    for rel,want in files.items():
        if (not isinstance(rel,str) or Path(rel).is_absolute() or '..' in Path(rel).parts
                or Path(rel).as_posix()!=rel):raise ValueError('Canonical relative source path')
        raw=source_read(ROOT/rel,1024**2,budget);total+=len(raw)
        got={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
        if got!=want or total>4*1024**2:raise ValueError('Exact original source bytes')
        out.append({'path':rel,**got})
    return out

class Journal:
    def __init__(self,out,budget,contract):
        self.root=out/'records';self.root.mkdir(mode=0o700);directory_sync(out)
        self.budget,self.C,self.rows,self.total=budget,contract,[],0
    def keep(self,label,value):
        self.budget.any()
        if re.fullmatch('[A-Za-z0-9_.-]{1,96}',label) is None:raise ValueError('Bounded record label')
        raw=self.C.encoded(value)
        if (len(raw)>self.C.MAX_RECORD_BYTES or len(self.rows)>=self.C.MAX_RECORDS
                or self.total+len(raw)>self.C.MAX_TOTAL_BYTES):
            raise ValueError('Fixed record budget; previous durable prefix remains')
        n=len(self.rows)+1;name=format(n,'06d')+'.'+label+'.json'
        pin=write(self.root/name,raw,self.budget)
        self.rows.append({'sequence':n,'label':label,'name':name,**pin});self.total+=len(raw)
        return {'durable':True,'sequence':n,'value_sha256':pin['sha256'],'value_bytes':pin['bytes'],'file':name}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--manifest-sha',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(CPU_SOFT,CPU_HARD))
    resource.setrlimit(resource.RLIMIT_AS,(AS_BYTES,AS_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))
    budget=Budget();out=Path(args.output)
    if not out.is_absolute() or out==ROOT or ROOT in out.parents:raise ValueError('Independent absolute output directory')
    space=os.statvfs(out.parent)
    if space.f_bavail*space.f_frsize<128*1024**2:raise ValueError('128MiB free work reserve')
    out.mkdir(mode=0o700,parents=False,exist_ok=False);directory_sync(out.parent)
    before=None;journal=None;result=None;primary=None;errors=[];passed=False
    try:
        before=inventory(args.manifest_sha,budget)
        source_bytes=plain(before)
        if len(source_bytes)>256*1024:raise ValueError('Complete source inventory <=256KiB')
        write(out/'SOURCE_BEFORE.json',source_bytes,budget)
        sys.path.insert(0,str(ROOT))
        from sampler import contract as C
        from sampler.qualification import run
        journal=Journal(out,budget,C);result=run(journal.keep,budget.work)
        passed=result['passed'] is True
        if len(journal.rows)!=448:raise ValueError('Fixed eight-case 448 complete journal records')
        raw_result=C.encoded(result)
        if len(raw_result)>3*1024**2:raise ValueError('Complete aggregate RESULT <=3MiB')
        write(out/'RESULT.json',raw_result,budget)
    except BaseException as exc:
        primary={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()};passed=False
    finally:
        math_end=time.monotonic_ns();budget.close()
    def metadata(path,value):
        raw=plain(value)
        if len(raw)>256*1024:raise ValueError('Complete metadata <=256KiB')
        return write(path,raw,budget)
    def preserve(label,fn):
        nonlocal passed
        budget.any()
        try:return fn()
        except BaseException as exc:
            passed=False;errors.append({'stage':label,'type':type(exc).__name__,'message':str(exc)});return None
    if primary is not None:preserve('primary',lambda:metadata(out/'ERROR.json',primary))
    if journal is not None:
        preserve('index',lambda:metadata(out/'INDEX.json',{'rows':journal.rows,'complete_record_bytes':journal.total}))
    after=preserve('source_after',lambda:inventory(args.manifest_sha,budget))
    if after is not None:
        preserve('source_after_return',lambda:metadata(out/'SOURCE_AFTER.json',after))
        if before!=after:passed=False;errors.append({'stage':'source_relation','message':'Exact source changed'})
    process={'math_elapsed_ns':math_end-ENTRY_NS,'closing_absolute_offset_ns':int((budget.deadline-budget.entry)*1_000_000_000),
        'limits':{'work_seconds':120,'closing_seconds':30,'total_seconds':150,'cpu_soft':100,'cpu_hard':120,'AS_bytes':AS_BYTES},
        'maxrss_native_units':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'SIGXCPU_default_termination_only_guarantees_durable_prefix':True,
        'primary':primary,'preservation_errors':errors,'passed':passed}
    preserve('process',lambda:metadata(out/'PROCESS.json',process))
    def archive():
        budget.any();target=out/'ORIGINALS.zip'
        with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_STORED) as z:
            for p in sorted(out.rglob('*')):
                budget.any()
                if p.is_file() and p!=target:z.write(p,p.relative_to(out).as_posix())
        with target.open('rb') as stream:os.fsync(stream.fileno())
        directory_sync(out);size=target.stat().st_size
        if size>32*1024**2:raise ValueError('Uncompressed artifact byte cap')
        h=hashlib.sha256()
        with target.open('rb') as stream:
            while True:
                budget.any();chunk=stream.read(65536)
                if not chunk:break
                h.update(chunk)
        return {'bytes':size,'sha256':h.hexdigest()}
    archive_pin=preserve('archive',archive);budget.any()
    receipt={'schema':'ndu.input-only.categorical-u128.q192.v1.receipt',
        'passed':passed and primary is None and not errors and archive_pin is not None,
        'source_manifest_sha256':args.manifest_sha,'archive':archive_pin,'elapsed_ns':time.monotonic_ns()-ENTRY_NS,
        'primary':primary,'preservation_errors':errors,'records':0 if journal is None else len(journal.rows),
        'no_models_targets_codecs_native_or_system_rng':True}
    pin=metadata(out/'RECEIPT.json',receipt);budget.any()
    print(json.dumps({'passed':receipt['passed'],'receipt':pin,'archive':archive_pin},separators=(',',':')),flush=True)
    budget.any();os._exit(0 if receipt['passed'] else 1)

if __name__=='__main__':main()
