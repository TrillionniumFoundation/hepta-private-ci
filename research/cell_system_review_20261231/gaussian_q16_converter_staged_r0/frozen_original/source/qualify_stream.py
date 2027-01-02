"""Bounded streaming native qualification. Authored; no execution on import."""
from __future__ import annotations
import argparse,collections,ctypes,hashlib,json,os,platform,resource,stat,struct,sys,time,traceback,zipfile
from pathlib import Path

MIB=1<<20
OUT=None
START=time.monotonic()
METHODS=collections.Counter()
METHOD_TRACE=[]
CALLS={'native_entered':0,'native_returned':0,'standard_saved':0,'special_saved':0}
RECORD=struct.Struct('<QIIQII80s128s64s96sQQ')
assert RECORD.size==416

def require(ok,message):
    if not ok:raise RuntimeError(message)

def sha(data):return hashlib.sha256(data).hexdigest()

def canonical(obj):return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def file_identity(path,cap):
    s=path.lstat();require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=cap,'bounded ordinary file')
    h=hashlib.sha256();size=0
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC),'rb') as stream:
        opened=os.fstat(stream.fileno())
        while chunk:=stream.read(MIB):h.update(chunk);size+=len(chunk)
        ended=os.fstat(stream.fileno())
    key=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    require(key(s)==key(opened)==key(ended)==key(path.lstat()) and size==s.st_size,'file changed during read')
    return {'bytes':size,'sha256':h.hexdigest()}

def small(path,cap=2*MIB):
    identity=file_identity(path,cap)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC),'rb') as stream:data=stream.read(cap+1)
    require(len(data)==identity['bytes'] and sha(data)==identity['sha256'],'complete bounded read')
    return data

def save(path,value):
    data=canonical(value);require(len(data)<=MIB,'single JSON bound')
    if OUT is not None and path.parent==OUT:
        side=sum(p.lstat().st_size for p in OUT.iterdir() if p.suffix in ('.json','.jsonl'))
        require(side+len(data)<=8*MIB,'JSON sidecar aggregate before publication')
    with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    require(small(path)==data,'JSON byte readback')

def syncdir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def guard(protocol):
    limits=protocol['planned_limits']
    require(time.monotonic()-START<limits['main_trigger_seconds'],'main wall trigger')
    if OUT is not None:
        disk=os.statvfs(OUT)
        require(disk.f_bavail*disk.f_frsize>=limits['free_workspace_reserve_bytes'],'free workspace reserve')
        total=side=files=0
        for p in OUT.iterdir():
            s=p.lstat();require(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'flat ordinary evidence')
            total+=s.st_size;files+=1
            if p.suffix in ('.json','.jsonl'):side+=s.st_size
        require(total<=limits['raw_evidence_bytes'] and side<=limits['JSON_sidecars_aggregate_bytes'] and files<=64,'aggregate evidence bound')

def source_guard(root,inventory):
    result={}
    for name,identity in inventory.items():
        relative=Path(name);require(not relative.is_absolute() and '..' not in relative.parts,'guarded relative source')
        result[name]=file_identity(root/relative,2*MIB)
        require(result[name]==identity,'source identity: '+name)
    return result

class Buffer:
    def __init__(self,payload):
        self.before=bytes([0xd3])*16+payload+bytes([0xd3])*16
        self.raw=ctypes.create_string_buffer(self.before,len(self.before))
        self.pointer=ctypes.c_void_p(ctypes.addressof(self.raw)+16)
        require(self.raw.raw==self.before,'initial allocation readback')
    def complete(self):return self.raw.raw
    def payload(self):return self.complete()[16:-16]
    def zones(self):
        b=self.complete();return b[:16]+b[-16:]
    def unchanged_zones(self):return self.zones()==bytes([0xd3])*32

def observe(functions):
    codes={fn.__code__:name for name,fn in functions.items()}
    def callback(frame,event,arg):
        if event in ('call','return') and frame.f_code in codes:
            name=codes[frame.f_code];METHODS[name+'_'+event]+=1
            require(len(METHOD_TRACE)<128,'compiler trace bound')
            METHOD_TRACE.append({'method':name,'event':event,'elapsed_seconds':time.monotonic()-START})
    return callback

def compile_candidate(hepta,source_root,protocol):
    source_guard(hepta/'hepta',protocol['official_interface_inputs'])
    sys.path.insert(0,str(hepta))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import VerifiedProgram,verify_program
    from hepta.hia_program_native import HIAProgramMachine,emit_program_machine,compile_program_machine
    require(sys.getprofile() is None and sys.gettrace() is None,'prior tracing state')
    functions={f.__name__:f for f in (assemble_program,verify_program,emit_program_machine,compile_program_machine)}
    commands=[]
    sys.setprofile(observe(functions))
    try:
        program=assemble_program(small(source_root/'gaussian_probability_q16.hepta'))
        require(type(program) is VerifiedProgram,'original VerifiedProgram')
        doc=program.as_dict()
        require(doc['schema']=='hepta.hia.program.v9' and doc['module']=='gaussian_probability_q16_r0','Core identity')
        require([f['name'] for f in doc['functions']]==['f0','q16_validate'],'function inventory')
        require(sum(len(f['blocks']) for f in doc['functions'])==11 and
          sum(len(b['ops'])+1 for f in doc['functions'] for b in f['blocks'])==204,'canonical graph inventory')
        with (OUT/'CANONICAL_CORE.json').open('xb') as f:f.write(program.canonical_bytes);f.flush();os.fsync(f.fileno())
        save(OUT/'CORE_RECEIPT.json',program.report())
        image=emit_program_machine(program,foreign_buffer_exports=(('f0',128),))
        require(type(image) is HIAProgramMachine and image.exports==('f0',) and
          image.profile=='hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1' and
          image.foreign_buffer_exports==(('f0',128),),'original exact borrowed ABI')
        require(len(image.object_bytes)<=MIB,'small emitted object')
        with (OUT/'MACHINE_OBJECT.o').open('xb') as f:f.write(image.object_bytes);f.flush();os.fsync(f.fileno())
        build=compile_program_machine(image,program=program,output=OUT/'converter.so',kind='shared',
          linker='/usr/bin/ld',command_log=commands,parent_death_guard=True,timeout_seconds=60)
        save(OUT/'BUILD_RECEIPT.private.json',build)
        require(build['ok'] is True and build['status']=='native_emitted_not_executed' and
          build['claims']['native_execution_qualified'] is False,'original compile-only receipt')
    finally:
        sys.setprofile(None)
        save(OUT/'COMPILER_METHOD_TRACE.json',METHOD_TRACE)
        save(OUT/'LINK_COMMANDS.private.json',commands)
    for name,count in (('assemble_program',1),('emit_program_machine',2),('compile_program_machine',1)):
        require(METHODS[name+'_call']==METHODS[name+'_return']==count,'official compiler call count')
    require(METHODS['verify_program_call']==METHODS['verify_program_return'] and METHODS['verify_program_call']>0,'balanced original verification calls')
    require(len(commands)==2 and commands[0]['argv'][1:]==['--version'] and
      all(c['status']=='completed' and c['returncode']==0 and c.get('process_guard',{}).get('profile')=='linux-pdeathsig-sigkill-exec-v1' for c in commands),'original bounded linker processes')
    identity=file_identity(OUT/'converter.so',16*MIB)
    require(identity=={'bytes':build['artifact_bytes'],'sha256':build['artifact_sha256']},'actual linked image')
    source_guard(hepta/'hepta',protocol['official_interface_inputs']);guard(protocol)
    library=ctypes.CDLL(str((OUT/'converter.so').resolve()),mode=os.RTLD_LOCAL|os.RTLD_NOW)
    fn=library.f0;fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;fn.restype=ctypes.c_uint64
    return library,fn,identity

def standard_native(fn,C,Q,protocol):
    counts=collections.Counter();families=collections.Counter();native_start=time.monotonic()
    record_path=OUT/'STANDARD_RECORDS.bin'
    with record_path.open('xb',buffering=MIB) as records,(OUT/'BATCH_INTENTS.jsonl').open('xb') as intents:
        for index,(family,local,src,out,work) in enumerate(Q.standard_cases()):
            require(index<Q.STANDARD_COUNT,'too many standard cases')
            if index%1024==0:
                intents.write((json.dumps({'first':index,'maximum_last':min(index+1023,Q.STANDARD_COUNT-1),
                  'previous_saved':CALLS['standard_saved'],'native_entered':CALLS['native_entered']},sort_keys=True)+'\n').encode())
                intents.flush();os.fsync(intents.fileno());guard(protocol)
            require(time.monotonic()-native_start<protocol['planned_limits']['native_phase_trigger_seconds'],'native phase trigger')
            expected,expected_src,expected_out,expected_work=C.expected(src,out,work)
            require(expected in (128,0xffffffff,0xfffffffe),'independent status domain')
            a,b,c=Buffer(src),Buffer(out),Buffer(work)
            CALLS['native_entered']+=1;before=time.monotonic_ns()
            returned=fn(a.pointer,len(src),b.pointer,len(out),c.pointer,len(work))
            elapsed=time.monotonic_ns()-before;CALLS['native_returned']+=1;raw=int(returned)
            actual_src,actual_out,actual_work=a.payload(),b.payload(),c.payload()
            record=RECORD.pack(index,family,local,struct.unpack_from('<Q',src,56)[0],0,expected,
              actual_src,actual_out,actual_work,a.zones()+b.zones()+c.zones(),raw,elapsed)
            records.write(record);CALLS['standard_saved']+=1
            if CALLS['standard_saved']%1024==0:records.flush()
            require(raw==expected,'standard actual packed status')
            require(actual_src==expected_src and actual_out==expected_out and actual_work==expected_work,'all complete standard buffers')
            require(all(x.unchanged_zones() for x in (a,b,c)),'standard redzones')
            counts[str(expected)]+=1;families[str(family)]+=1
        records.flush();os.fsync(records.fileno());intents.flush();os.fsync(intents.fileno())
    require(CALLS['standard_saved']==Q.STANDARD_COUNT,'complete standard case set')
    require(dict(families)=={str(k):n for k,_,n in Q.FAMILIES},'complete frozen families')
    require(dict(counts)=={'128':393529,'4294967294':2018,'4294967295':26},'standard success/refusal totals')
    require(record_path.stat().st_size==395573*416,'fixed record byte count')
    return dict(counts),dict(families),native_start

def special_native(fn,C,Q,protocol,native_start):
    rows=[]
    with (OUT/'SPECIAL_PREFIX.jsonl').open('xb') as prefix:
        for case in Q.special_cases():
            require(len(rows)<11,'too many special cases');guard(protocol)
            require(time.monotonic()-native_start<protocol['planned_limits']['native_phase_trigger_seconds'],'native phase trigger')
            payloads=[case['source'],case['output'],case['work']];lengths=case['lengths']
            buffers=[Buffer(x) for x in payloads];owners=[0,1,2]
            if 'alias_pair' in case:
                left,right=case['alias_pair'];size=max(lengths[left],lengths[right])
                shared=Buffer(payloads[left]+bytes(size-len(payloads[left])))
                buffers[left]=buffers[right]=shared;owners[right]=left
            before=[b.complete() for b in buffers]
            CALLS['native_entered']+=1;start=time.monotonic_ns()
            raw=int(fn(buffers[0].pointer,lengths[0],buffers[1].pointer,lengths[1],buffers[2].pointer,lengths[2]))
            elapsed=time.monotonic_ns()-start;CALLS['native_returned']+=1
            after=[b.complete() for b in buffers]
            row={'index':case['index'],'sequence':395573+case['index'],'lengths':lengths,'allocation_indices':owners,
              'loan_offsets':[16,16,16],'before_complete_hex':[x.hex() for x in before],
              'after_complete_hex':[x.hex() for x in after],'before_loan_hex':[before[i][16:16+lengths[i]].hex() for i in range(3)],
              'after_loan_hex':[after[i][16:16+lengths[i]].hex() for i in range(3)],
              'raw_return':raw,'expected_abi':case['expected_abi'],'expected_core':case['expected_core'],'elapsed_ns':elapsed}
            prefix.write((json.dumps(row,sort_keys=True)+'\n').encode());prefix.flush();os.fsync(prefix.fileno())
            rows.append(row);CALLS['special_saved']+=1
            require(raw==((case['expected_abi']<<32)|case['expected_core']),'original special ABI status')
            require(after==before and all(b.unchanged_zones() for b in buffers),'complete special refusal backing')
            if not case['expected_abi']:
                expected=C.expected(*payloads);require(expected==(0xffffffff,*payloads),'independent Core length refusal')
    require(len(rows)==11 and len(canonical(rows))<=protocol['planned_limits']['special_record_bytes'],'complete bounded special set')
    save(OUT/'SPECIAL_RECORDS.json',rows)
    require(time.monotonic()-native_start<protocol['planned_limits']['native_phase_trigger_seconds'],'complete native phase bound')
    return {'total':11,'ABI_refusals':6,'Core_length_refusals':5}

def archive_originals(protocol):
    guard(protocol);limit=protocol['planned_limits']['file_size_bytes']
    rows=[]
    for p in sorted(OUT.iterdir()):
        with p.open('rb') as f:os.fsync(f.fileno())
        rows.append({'path':p.name,**file_identity(p,limit)})
    save(OUT/'CLOSED_MEMBER_INDEX.json',{'schema':'hepta.probability-q16.closed-members.r0','files':rows})
    expected={r['path']:r for r in rows}
    expected['CLOSED_MEMBER_INDEX.json']={'path':'CLOSED_MEMBER_INDEX.json',**file_identity(OUT/'CLOSED_MEMBER_INDEX.json',MIB)}
    dst=OUT.parent/'CLOSED_RAW.zip'
    with dst.open('xb') as raw:
        with zipfile.ZipFile(raw,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name in sorted(expected):
                guard(protocol);z.write(OUT/name,name)
                require(raw.tell()<=protocol['planned_limits']['closed_ZIP_bytes'],'compressed evidence bound')
        raw.flush();os.fsync(raw.fileno())
    require(dst.stat().st_size<=protocol['planned_limits']['closed_ZIP_bytes'],'final compressed evidence bound')
    with zipfile.ZipFile(dst) as z:
        require(sorted(z.namelist())==sorted(expected) and len(z.namelist())==len(expected),'exact closed member set')
        for name,row in expected.items():
            h=hashlib.sha256();size=0
            with z.open(name) as stream:
                while data:=stream.read(MIB):h.update(data);size+=len(data);guard(protocol)
            require(size==row['bytes'] and h.hexdigest()==row['sha256'],'whole member SHA and ZIP CRC')
    syncdir(OUT);syncdir(OUT.parent);guard(protocol)
    return {**file_identity(dst,protocol['planned_limits']['closed_ZIP_bytes']),'members':len(expected)}

def main():
    global OUT
    parser=argparse.ArgumentParser()
    parser.add_argument('--protocol',required=True);parser.add_argument('--hepta-root',required=True)
    parser.add_argument('--output-parent',required=True);args=parser.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'use -I -S -B')
    protocol_raw=small(Path(args.protocol));p=json.loads(protocol_raw)
    require(sha(protocol_raw)==os.environ.get('HEPTA_CONVERTER_PROTOCOL_SHA256'),'outer-bound exact protocol')
    require(p['schema']=='hepta.gaussian-probability-q16.execution.r0','execution protocol required, not the source-only plan')
    limits=p['planned_limits']
    require(resource.getrlimit(resource.RLIMIT_CPU)==(500,510) and
      resource.getrlimit(resource.RLIMIT_AS)==(1<<30,1<<30) and
      resource.getrlimit(resource.RLIMIT_FSIZE)==(176*MIB,176*MIB) and
      resource.getrlimit(resource.RLIMIT_CORE)==(0,0),'exact disposable-child limits')
    require(platform.system()=='Linux' and platform.machine().lower() in ('x86_64','amd64') and
      sys.byteorder=='little' and ctypes.sizeof(ctypes.c_void_p)==ctypes.sizeof(ctypes.c_long)==8,'Linux x86-64 LP64')
    source=Path(__file__).resolve().parent;hepta=Path(args.hepta_root).resolve()
    before=source_guard(source,p['inputs']);source_guard(hepta/'hepta',p['official_interface_inputs'])
    parent=Path(args.output_parent).resolve();require(parent.is_dir(),'original outer owned parent')
    OUT=parent/'evidence';OUT.mkdir(mode=0o700,exist_ok=False)
    save(OUT/'ATTEMPT.json',{'protocol_sha256':sha(protocol_raw),'automatic_retry':False,
      'random_samples':0,'fit_calls':0,'business_adoptions':0,'official_VM':0})
    with (OUT/'EXECUTION_PROTOCOL.json').open('xb') as f:
        f.write(protocol_raw);f.flush();os.fsync(f.fileno())
    save(OUT/'SOURCE_INPUTS.json',{'files':[{'path':name,**identity,
      'content':small(source/name).decode('utf-8')} for name,identity in p['inputs'].items()]})
    guard(p)
    sys.path.insert(0,str(source))
    import reference as C
    import qualification_cases as Q
    require(all(Path(x.__file__).resolve().parent==source for x in (C,Q)),'frozen reference module location')
    require((Q.STANDARD_COUNT,Q.SPECIAL_COUNT,Q.TOTAL_ABI_CALLS)==(395573,11,395584),'fixed complete panel')
    library,fn,artifact=compile_candidate(hepta,source,p)
    normal,families,start=standard_native(fn,C,Q,p)
    special=special_native(fn,C,Q,p,start)
    native_phase_elapsed=time.monotonic()-start
    require(CALLS=={'native_entered':395584,'native_returned':395584,'standard_saved':395573,'special_saved':11},'whole native count closure')
    require(file_identity(OUT/'converter.so',16*MIB)==artifact,'executed artifact unchanged')
    after=source_guard(source,p['inputs']);require(before==after,'all source bytes unchanged')
    source_guard(hepta/'hepta',p['official_interface_inputs'])
    save(OUT/'RESULT.json',{'schema':'hepta.gaussian-probability-q16.result.r0','status':'passed_pending_outer',
      'calls':CALLS,'standard_counts':normal,'family_counts':families,'special_counts':special,
      'artifact':artifact,'compiler_method_counts':dict(METHODS),'inputs_before':before,'inputs_after':after,
      'standard_records':file_identity(OUT/'STANDARD_RECORDS.bin',176*MIB),
      'native_phase_elapsed_through_records_seconds':native_phase_elapsed,
      'elapsed_before_result_seconds':time.monotonic()-START,
      'scope':'exact numeric conversion and original buffers only; no model-origin, owner adoption or net-gain qualification'})
    guard(p);closed=archive_originals(p);guard(p)
    terminal={'status':'passed_pending_outer','archive':closed,'calls':CALLS,
      'elapsed_through_archive_seconds':time.monotonic()-START}
    save(parent/'TERMINAL.json',terminal);syncdir(parent);guard(p)
    print(json.dumps(terminal,sort_keys=True),flush=True)

if __name__=='__main__':
    try:main()
    except BaseException as exc:
        sys.setprofile(None)
        if OUT is not None:
            try:
                save(OUT/'FAILURE.json',{'error':repr(exc),'traceback':traceback.format_exc(),
                  'calls':CALLS,'compiler_method_counts':dict(METHODS),'pending_native_frontier_not_retried':True})
                for p in OUT.iterdir():
                    if p.is_file():
                        with p.open('rb') as f:os.fsync(f.fileno())
                syncdir(OUT)
            except BaseException:pass
        raise
