"""Create-only bounded parent I/O and explicitly owned arithmetic subprocesses."""
import argparse,hashlib,json,os,resource,signal,stat,sys,time,traceback
from pathlib import Path
import at_contract as C
from wa_io import need,fields,pin,parse,raw_json,read,descriptor,name,digest,sync,input_close,Store as OriginalStore
ACTIVE = None

def kill_owned():
    if ACTIVE is not None and ACTIVE.poll() is None:
        try: os.killpg(ACTIVE.pid,signal.SIGKILL)
        except ProcessLookupError: pass

class Store(OriginalStore):
    def directory(self,rel):
        name(rel);p=self.root/rel;chain=[]
        while p!=self.root:chain.append(p);p=p.parent
        for p in reversed(chain):
            if not p.exists():p.mkdir(mode=0o700);sync(p.parent)
            need(p.resolve(strict=True)==p and p.is_dir(),'Exact owned output directory')
        return self.root/rel
    def reserve_external(self,files,cap):
        need(type(files) is int and type(cap) is int and files>0 and cap>0,'Finite foreign-writer reservation')
        need(self.attempts+files<=self.limits['files'] and self.reserved+cap<=self.limits['output_bytes'],
             'Nonrefundable child output reservation before launch')
        self.attempts+=files;self.reserved+=cap
    def collect_external(self,rel,cap):
        name(rel);need(rel not in self.files,'New child artifact')
        p=self.root/rel;raw=read(p,cap,self.check)
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
        sync(p.parent);self.files[rel]=pin(raw);return raw

def source(expected,check):
    raw=read(C.ROOT/'SOURCE_MANIFEST.json',2<<20,check)
    need(pin(raw)['sha256']==digest(expected),'Exact new complete training source')
    mf=parse(raw);need(type(mf['files']) is dict and 1<=len(mf['files'])<=256,'Finite source map')
    total=len(raw)
    for rel,d in mf['files'].items():
        name(rel);total+=len(read(C.ROOT/rel,32<<20,check,d));need(total<=32<<20,'Whole source bound')
    actual={p.relative_to(C.ROOT).as_posix() for p in C.ROOT.rglob('*.py') if '_delivery' not in p.relative_to(C.ROOT).parts}
    need(actual=={n for n in mf['files'] if n.endswith('.py')},'All executable source identity')
    need(pin(read(C.PARENT/'SOURCE_MANIFEST.json',2<<20,check))['sha256']==C.WITNESS_MF,
         'Only the original 7787 source, never an edited actor/gate parent')
    return {'manifest':pin(raw),'files':len(mf['files']),'bytes':total}

def normal(contract,args,kind):
    fields(contract,('host','executable','cwd','env','idempotency_key','timeout_seconds',
                     'memory_max_bytes','cpu_quota_percent','nice'),'Reviewed formal normal without args')
    l=C.LIMITS[kind]
    need(str(C.ROOT)==C.TASK_SOURCE and args.output==C.OUTPUTS[kind]
         and contract['host']=='desktop' and contract['executable']==sys.executable
         and contract['cwd']==str(Path(args.output).parent) and os.getcwd()==contract['cwd']
         and contract['env']=={'PYTHONHASHSEED':'0'}
         and contract['idempotency_key']==C.KEY+('-first' if kind=='train' else '-saved-first')
         and contract['timeout_seconds']==l['work']+l['close']+30
         and contract['memory_max_bytes']==1536<<20 and contract['cpu_quota_percent']==100
         and contract['nice']==15,'Exact new host/profile/CPU/memory/time/key contract')
    entry='RUN_TRAIN.py' if kind=='train' else 'READ_TRAIN_SAVED.py'
    return dict(contract,args=['-I','-B','-u',str(C.ROOT/'source'/entry),'--input',args.input,
        '--input-sha',args.input_sha,'--source-sha',args.source_sha,'--output',args.output])

def cli(kind,work):
    l=C.LIMITS[kind];start=time.monotonic();closing=False;end=start+l['work'];hard=end+l['close']
    def alarm(_s,_f):
        if closing or time.monotonic()>=hard:kill_owned();os._exit(124)
        raise TimeoutError('Finite new training/saved work deadline')
    def check():
        if time.monotonic()>=(hard if closing else end):alarm(None,None)
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm)
    signal.setitimer(signal.ITIMER_REAL,l['work'])
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(l['cpu_soft'],l['cpu_hard']))
    resource.setrlimit(resource.RLIMIT_AS,(l['address_space'],l['address_space']))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    ap=argparse.ArgumentParser()
    for k in ('input','input-sha','source-sha','output'):ap.add_argument('--'+k,required=True)
    args=ap.parse_args();store=before=result=None;error=None;errors=[]
    try:
        before=source(args.source_sha,check);out=Path(args.output)
        need(out.is_absolute() and not out.is_relative_to(C.ROOT) and not C.ROOT.is_relative_to(out),
             'Independent new output outside frozen source')
        store=Store(out,l,check);fs=os.statvfs(out)
        store.obj('DISK_BEFORE.json',{'available':fs.f_bavail*fs.f_frsize,'required':l['free']})
        need(fs.f_bavail*fs.f_frsize>=l['free'],'New whole future-output reserve, not an old DS gate')
        raw=read(args.input,4<<20,check);need(pin(raw)['sha256']==digest(args.input_sha),'Whole new input')
        data=parse(raw,allow_float=True);store.write('INPUT.original.json',raw);store.obj('REQUEST.json',vars(args))
        store.obj('NORMAL_EXPECTED.json',normal(data['normal_contract'],args,kind))
        result=work(data,store,check,args);store.obj('RESULT.json',result)
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        closing=True;signal.setitimer(signal.ITIMER_REAL,max(.001,hard-time.monotonic()));kill_owned()
        if ACTIVE is not None:
            try:ACTIVE.wait(timeout=min(3,max(.001,hard-time.monotonic())))
            except BaseException as exc:errors.append({'phase':'owned_child_close','error':repr(exc)})
        if store is not None:
            if error:
                try:store.obj('FAILED_PREFIX.json',error)
                except BaseException as exc:errors.append({'phase':'prefix','error':repr(exc)})
            try:
                after=source(args.source_sha,check);need(before==after,'Whole new source before/after')
                store.obj('SOURCE_BEFORE.json',before);store.obj('SOURCE_AFTER.json',after);input_close(check)
            except BaseException as exc:errors.append({'phase':'source_input_close','error':repr(exc)})
            try:
                store.obj('PROCESS.json',{'schema':C.PROFILE+'.process','kind':kind,'passed':error is None and not errors,
                    'error':error,'preservation_errors':errors,'resources':l,'elapsed_seconds':time.monotonic()-start,
                    'owned_child_alive':ACTIVE is not None and ACTIVE.poll() is None,
                    'new_DS_model_native_codec_calls':0,'automatic_retry':False})
                store.obj('OUTPUT_MANIFEST.json',{'files':dict(store.files),'reserved_bytes':store.reserved,
                    'reserved_file_attempts':store.attempts,'reservation_refunds':0})
            except BaseException as exc:errors.append({'phase':'process_manifest','error':repr(exc)})
            receipt={'schema':C.PROFILE+'.receipt','kind':kind,'passed':error is None and not errors and result is not None,
                     'error':error,'preservation_errors':errors,'result':store.files.get('RESULT.json'),
                     'output_manifest':store.files.get('OUTPUT_MANIFEST.json'),'source_manifest_sha256':args.source_sha,
                     'new_DS_model_native_codec_calls':0,'automatic_retry':False,'durable_prefix_only_on_failure':True}
            try:store.obj('RECEIPT.json',receipt)
            except BaseException as exc:receipt['passed']=False;errors.append({'phase':'receipt','error':repr(exc)})
        else:receipt={'schema':C.PROFILE+'.receipt','passed':False,'error':error,'preservation_errors':errors}
        check();sys.stdout.buffer.write(raw_json(receipt));sys.stdout.buffer.flush();check();os._exit(0 if receipt['passed'] else 1)

