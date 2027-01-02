"""Execute only the eleven previously unentered cases with the original image.
No compiler, emitter, linker, VM or standard-panel execution occurs in this stage.
"""
from __future__ import annotations
import argparse,collections,ctypes,hashlib,json,os,platform,resource,stat,struct,sys,time,traceback,zipfile
from pathlib import Path
MIB=1<<20
OUT=None
START=time.monotonic()
ARTIFACT_SHA='e3ca20e368edc0d7e17f01b52cd3e4f8b0d478ab6c2c2a90c7c9274037f433b6'
CALLS={'native_entered':0,'native_returned':0,'standard_saved':0,'special_saved':0}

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


def special_native(fn,C,Q,protocol,native_start):
    rows=[]
    with (OUT/'SPECIAL_PREFIX.jsonl').open('xb') as prefix, (OUT/'SPECIAL_INTENTS.jsonl').open('xb') as intents:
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
            intent={'index':case['index'],'sequence':395573+case['index'],
              'lengths':lengths,'allocation_indices':owners,'loan_offsets':[16,16,16],
              'before_complete_sha256':[sha(data) for data in before],
              'artifact_sha256':ARTIFACT_SHA,'native_entered_before':CALLS['native_entered'],
              'native_returned_before':CALLS['native_returned'],'previous_special_saved':CALLS['special_saved'],
              'observed_before_call_ns':time.monotonic_ns()}
            intents.write((json.dumps(intent,sort_keys=True)+'\n').encode());intents.flush();os.fsync(intents.fileno())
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


def reuse_original_artifact(inputs, stage):
    """Materialize the exact original output; never emit, link or edit machine code."""
    import base64
    encoded = small(inputs / 'ORIGINAL_CONVERTER_BASE64.txt', MIB)
    artifact = base64.b64decode(encoded, validate=True)
    require({'bytes':len(artifact),'sha256':sha(artifact)} == stage['original_artifact'],
            'exact original native artifact')
    build_raw = small(inputs / 'ORIGINAL_BUILD_RECEIPT.private.json', MIB)
    require({'bytes':len(build_raw),'sha256':sha(build_raw)} == stage['original_build_receipt'],
            'exact original build receipt, not a new build')
    build = json.loads(build_raw)
    require(build['ok'] is True and build['status'] == 'native_emitted_not_executed'
            and build['profile'] == 'hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1'
            and build['exports'] == ['f0'] and build['foreign_buffer_exports'] == [['f0',128]]
            and build['artifact_bytes'] == len(artifact) and build['artifact_sha256'] == sha(artifact)
            and build['core_sha256'] == stage['original_core_sha256'], 'original ABI/source receipt')
    review_raw = small(inputs / 'ORIGINAL_STANDARD_SAVED_REVIEW.json', MIB)
    require({'bytes':len(review_raw),'sha256':sha(review_raw)} == stage['original_standard_review'],
            'completed original standard review pin')
    review = json.loads(review_raw)
    require(review['status'] == 'standard_saved_records_verified_original_whole_gate_failed'
            and review['original_whole_gate'] == {'child_exit':1,'operator_exit':1,'outer_exit':1,
                                                 'qualified_as_whole_gate':False}
            and review['standard']['records'] == 395573
            and review['standard']['all_source_output_work_redzone_bytes_exact'] is True
            and review['standard']['all_statuses_independently_recomputed'] is True
            and review['specials_executed_in_original'] == 0
            and review['specials_remaining'] == 11
            and review['compiler_and_frontier']['artifact'] == stage['original_artifact'],
            'standard reuse precondition does not rewrite original failed gate')
    for name, data in (('converter.so',artifact),('BUILD_RECEIPT.private.json',build_raw),
                       ('ORIGINAL_STANDARD_REVIEW.json',review_raw)):
        with (OUT / name).open('xb') as stream:
            stream.write(data);stream.flush();os.fsync(stream.fileno())
        require(small(OUT/name,MIB) == data, 'reused original bytes read back')
    save(OUT/'REUSED_BUILD_ORIGIN.json', {
        'schema':'probability-q16.exact-artifact-reuse.r0',
        'original_archive':stage['original_archive'],
        'original_standard_review':stage['original_standard_review'],
        'original_build_receipt':stage['original_build_receipt'],
        'artifact':stage['original_artifact'],'core_sha256':stage['original_core_sha256'],
        'original_compiler_calls_not_recounted':True,'new_compile_emit_link_calls':0,
        'original_whole_gate_remains_failed':True,
        'scope':'Only the eleven previously unentered length/alias cases; no standard cases replayed.'})
    require(not any(name=='hepta' or name.startswith('hepta.') for name in sys.modules),
            'no compiler/runtime package imported in reuse phase')
    library = ctypes.CDLL(str((OUT/'converter.so').resolve()),mode=os.RTLD_LOCAL|os.RTLD_NOW)
    fn=library.f0;fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;fn.restype=ctypes.c_uint64
    return library,fn,file_identity(OUT/'converter.so',MIB)


def main():
    global OUT
    parser=argparse.ArgumentParser()
    parser.add_argument('--protocol',required=True)
    parser.add_argument('--hepta-root',required=True)
    parser.add_argument('--output-parent',required=True)
    args=parser.parse_args()
    protocol_path=Path(args.protocol).resolve();inputs=protocol_path.parent
    protocol_raw=small(protocol_path);p=json.loads(protocol_raw)
    require(sha(protocol_raw)==os.environ.get('HEPTA_CONVERTER_PROTOCOL_SHA256')==
            '7f76f31821d20e7b5f1e55d08843ba9f228bb9c1f15d8773976042dac79dcb87',
            'original scientific protocol unchanged')
    require(p['schema']=='hepta.gaussian-probability-q16.execution.r0','original source protocol')
    stage_raw=small(inputs/'SPECIALS_STAGE_PROTOCOL_R0.private.json');stage=json.loads(stage_raw)
    require(stage['schema']=='hepta.probability-q16.specials-only-stage.r0'
            and stage['new_native_calls']==11 and stage['new_standard_calls']==0
            and stage['new_compile_emit_link_VM_calls']==0,'explicit independent eleven-case stage')
    require(resource.getrlimit(resource.RLIMIT_CPU)==(500,510)
            and resource.getrlimit(resource.RLIMIT_AS)==(1<<30,1<<30)
            and resource.getrlimit(resource.RLIMIT_FSIZE)==(176*MIB,176*MIB)
            and resource.getrlimit(resource.RLIMIT_CORE)==(0,0),'same disposable-child resource bounds')
    require(platform.system()=='Linux' and platform.machine().lower() in ('x86_64','amd64')
            and sys.byteorder=='little'
            and ctypes.sizeof(ctypes.c_void_p)==ctypes.sizeof(ctypes.c_long)==8,'same Linux x86-64 LP64 ABI')
    source=Path(__file__).resolve().parent;hepta=Path(args.hepta_root).resolve()
    before=source_guard(source,stage['source_inputs'])
    require(all(before[name]==expected for name,expected in p['inputs'].items()),
            'all eleven original scientific source bytes retained')
    source_guard(hepta/'hepta',p['official_interface_inputs'])
    parent=Path(args.output_parent).resolve();require(parent.is_dir(),'original outer-owned parent')
    OUT=parent/'evidence';OUT.mkdir(mode=0o700,exist_ok=False)
    save(OUT/'ATTEMPT.json',{
        'schema':'probability-q16.specials-stage-attempt.r0',
        'original_protocol_sha256':sha(protocol_raw),'stage_protocol_sha256':sha(stage_raw),
        'new_native_calls_maximum':11,'new_standard_calls':0,
        'first_original_sequence':395573,'last_original_sequence':395583,
        'new_compile_emit_link_VM_calls':0,'automatic_retry':False,
        'random_samples':0,'fit_calls':0,'business_adoptions':0,
        'original_whole_gate_remains_failed':True})
    for name,data in (('EXECUTION_PROTOCOL.json',protocol_raw),('STAGE_PROTOCOL.private.json',stage_raw)):
        with (OUT/name).open('xb') as stream:
            stream.write(data);stream.flush();os.fsync(stream.fileno())
    save(OUT/'SOURCE_INPUTS.json',{'files':[
        {'path':name,**expected,'content':small(source/name).decode('utf-8')}
        for name,expected in stage['source_inputs'].items()]})
    guard(p)
    sys.path.insert(0,str(source))
    import reference as C
    import qualification_cases as Q
    require(all(Path(module.__file__).resolve().parent==source for module in (C,Q)),
            'exact unchanged source/reference modules')
    require((Q.STANDARD_COUNT,Q.SPECIAL_COUNT,Q.TOTAL_ABI_CALLS)==(395573,11,395584),
            'unchanged original panel definition')
    require(CALLS=={'native_entered':0,'native_returned':0,'standard_saved':0,'special_saved':0},
            'no native or standard calls before this stage')
    library,fn,artifact=reuse_original_artifact(inputs,stage)
    guard(p);native_start=time.monotonic()
    special=special_native(fn,C,Q,p,native_start)
    phase=time.monotonic()-native_start
    require(CALLS=={'native_entered':11,'native_returned':11,'standard_saved':0,'special_saved':11},
            'only eleven original special ABI invocations')
    require(file_identity(OUT/'converter.so',MIB)==artifact==stage['original_artifact'],
            'original reused image unchanged after all eleven calls')
    after=source_guard(source,stage['source_inputs']);require(after==before,'all stage sources unchanged')
    source_guard(hepta/'hepta',p['official_interface_inputs'])
    require(not any(name=='hepta' or name.startswith('hepta.') for name in sys.modules),
            'no compiler/runtime package imported after native calls')
    save(OUT/'RESULT.json',{
        'schema':'hepta.probability-q16.specials-stage-result.r0','status':'passed_pending_outer',
        'calls':CALLS,'special_counts':special,'artifact':artifact,
        'original_standard_review':stage['original_standard_review'],
        'original_archive':stage['original_archive'],'original_whole_gate_remains_failed':True,
        'inputs_before':before,'inputs_after':after,
        'new_compile_emit_link_VM_calls':0,'new_standard_calls':0,
        'native_phase_elapsed_through_records_seconds':phase,
        'elapsed_before_result_seconds':time.monotonic()-START,
        'scope':'Only original special indices 0..10. Combined coverage requires separate saved reviews; no owner/adoption qualification.'})
    guard(p);closed=archive_originals(p);guard(p)
    terminal={'status':'passed_pending_outer','archive':closed,'calls':CALLS,
              'original_whole_gate_remains_failed':True,'elapsed_through_archive_seconds':time.monotonic()-START}
    save(parent/'TERMINAL.json',terminal);syncdir(parent);guard(p)
    print(json.dumps(terminal,sort_keys=True),flush=True)


if __name__=='__main__':
    try:main()
    except BaseException as exc:
        if OUT is not None:
            try:
                save(OUT/'FAILURE.json',{'error':repr(exc),'traceback':traceback.format_exc(),
                    'calls':CALLS,'new_compile_emit_link_VM_calls':0,
                    'pending_native_frontier_not_retried':True,'original_whole_gate_remains_failed':True})
                for path in OUT.iterdir():
                    if path.is_file():
                        with path.open('rb') as stream:os.fsync(stream.fileno())
                syncdir(OUT)
            except BaseException:pass
        raise
