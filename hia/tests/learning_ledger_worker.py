#!/usr/bin/env python3
"""Real retained Rust CLI answers versus two fixed HIA native byte codecs."""
import ctypes
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode=True
R=Path(__file__).resolve().parents[2]
CP=Path(__file__).resolve().parent/'fixtures/learning_ledger'
ORACLE=None
NATIVE=None
CASE_SOURCE=Path(__file__).resolve().parent/'learning_ledger_cases.py'
EXPECTED_NATIVE={}
INVALID=0xffffffff
CAPACITY=0xfffffffe
MAX_BUFFER=1024*1024
GUARD=32
GUARD_BYTE=0xd3
FILL=0xa7
REPORT={'schema':'codex.hia.learning-ledger.byte-worker.v1',
        'passed':False,'commands':[],'original_rust_responses_verified':0,
        'original_rust_request_records':0,'original_rust_count_complete':False,
        'native_call_attempts':0,'native_calls_completed':0,'native_count_complete':False,
        'native_only_control_cases':0,'semantic_case_count':0,'mismatches':[],
        'Cargo_commands':0,'Rust_compile_commands':0,'whole_crate_tests':0,
        'production_rust_candidate_caller_executed':False,'failure':None,'post_errors':[]}
OUT=None
JOURNAL=None
BODY=None
INPUT_BEFORE={}
SEEN_IDS=set()
KEEPALIVE=[]
SEQUENCE=0

def digest(b):return hashlib.sha256(b).hexdigest()
def record(p):
    p=Path(p);s=p.stat();raw=p.read_bytes();t=p.stat()
    if (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)!=(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns):
        raise ValueError('input changed while reading')
    return {'path':str(p),'bytes':len(raw),'sha256':digest(raw),'mode':s.st_mode&0o7777,
            'device':s.st_dev,'inode':s.st_ino,'nlink':s.st_nlink,
            'mtime_ns':s.st_mtime_ns,'ctime_ns':s.st_ctime_ns}
def bind(p,sha=None):
    now=record(p)
    if sha is not None and now['sha256']!=sha:raise ValueError('fixed input SHA '+str(p))
    old=INPUT_BEFORE.setdefault(str(p),now)
    if old!=now:raise ValueError('input changed since admission')
    return now
def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def write(path,raw):
    with Path(path).open('xb') as f:
        os.fchmod(f.fileno(),0o600);f.write(raw);f.flush();os.fsync(f.fileno())
    sync(Path(path).parent);return record(path)
def publish():
    raw=(json.dumps(REPORT,indent=2,sort_keys=True)+'\n').encode()
    p=OUT/'report.partial'
    with p.open('wb') as f:os.fchmod(f.fileno(),0o600);f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(p,OUT/'report.json');sync(OUT)
def log(row):
    raw=(json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode()
    JOURNAL.write(raw)
def summary_case(case):
    row={k:(v.hex() if isinstance(v,bytes) else v) for k,v in case.items() if k!='source'}
    row.update(source_bytes=len(case['source']),source_sha256=digest(case['source']))
    return row
def admit_case(case):
    if case['id'] in SEEN_IDS:raise ValueError('duplicate case identity '+case['id'])
    SEEN_IDS.add(case['id'])
    if case['family'] not in (0,1) or not isinstance(case['source'],bytes):raise ValueError('case shape')

def original_batch(label,cases):
    global SEQUENCE
    SEQUENCE+=1
    label=f'{SEQUENCE:04d}-{label}'
    input_path=OUT/(label+'.stdin')
    output_path=OUT/(label+'.stdout')
    error_path=OUT/(label+'.stderr')
    offsets=[]
    with input_path.open('xb') as inp:
        os.fchmod(inp.fileno(),0o600)
        for case in cases:
            source=case['source'];cap=case['capacity']
            if len(source)>MAX_BUFFER or not 0<=cap<=MAX_BUFFER:raise ValueError('original CLI profile')
            request=struct.pack('<QQQ',case['family'],case['op'],cap)+source
            start=inp.tell();inp.write(struct.pack('<Q',len(request)));inp.write(request)
            offsets.append({'request_offset':start,'request_bytes':len(request)+8})
        inp.flush();os.fsync(inp.fileno())
    command={'label':label,'argv':[str(ORACLE),'--batch'],'timeout_seconds':120,
             'requested_case_count':len(cases),'attempted':True,'pid':None,'returncode':None,
             'response_count':0,'response_count_complete':False,'input':record(input_path)}
    REPORT['commands'].append(command)
    REPORT['original_rust_request_records']+=len(cases)
    for case,offset in zip(cases,offsets,strict=True):
        log({'event':'original-request','batch':label,'case':summary_case(case),**offset})
    publish();started=time.monotonic();p=None;failure=None
    try:
        with input_path.open('rb') as inp,output_path.open('xb') as out,error_path.open('xb') as err:
            os.fchmod(out.fileno(),0o600);os.fchmod(err.fileno(),0o600)
            p=subprocess.Popen(command['argv'],stdin=inp,stdout=out,stderr=err,cwd=OUT)
            command['pid']=p.pid;publish()
            try:command['returncode']=p.wait(timeout=120)
            except subprocess.TimeoutExpired:
                command['timed_out']=True;p.kill();command['returncode']=p.wait();raise
            finally:out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
    except BaseException as e:failure=e
    finally:
        command['elapsed_seconds']=time.monotonic()-started
        if output_path.exists():command['stdout']=record(output_path)
        if error_path.exists():command['stderr']=record(error_path)
    answers=[]
    try:
        if output_path.exists():
            if output_path.stat().st_size>16*MAX_BUFFER:raise ValueError('bounded original batch output')
            raw=output_path.read_bytes();offset=0
            for case in cases:
                start=offset
                if len(raw)-offset<8:raise ValueError('incomplete original response length')
                n=struct.unpack_from('<Q',raw,offset)[0];offset+=8
                if n<8 or n>MAX_BUFFER+8 or n>len(raw)-offset:raise ValueError('incomplete original response body')
                frame=raw[offset:offset+n];offset+=n
                code=struct.unpack_from('<Q',frame)[0];body=frame[8:]
                if code in (INVALID,CAPACITY):
                    if body:raise ValueError('original error emitted bytes')
                elif code!=len(body) or code>case['capacity']:raise ValueError('original response shape')
                answer={'code':code,'body':body,'batch':label,'response_offset':start,'response_bytes':n+8}
                answers.append(answer);REPORT['original_rust_responses_verified']+=1
                command['response_count']+=1
                log({'event':'original-response','case_id':case['id'],'batch':label,
                     'code':code,'body_bytes':len(body),'body_sha256':digest(body),
                     'response_offset':start,'response_bytes':n+8})
            if offset!=len(raw):raise ValueError('original trailing output')
            command['response_count_complete']=True
        if command['returncode']!=0 or command.get('stderr',{}).get('bytes')!=0 or failure is not None:
            raise RuntimeError('actual original CLI failed: '+label) from failure
        if len(answers)!=len(cases):raise ValueError('original answer count')
    finally:publish()
    return answers

def sealed_library(path,symbol):
    row=bind(path,EXPECTED_NATIVE[Path(path).name]);raw=Path(path).read_bytes()
    if digest(raw)!=row['sha256']:raise ValueError('native bytes changed before sealing')
    fd=os.memfd_create('ledger-fixed-native',os.MFD_ALLOW_SEALING)
    try:
        offset=0
        while offset<len(raw):offset+=os.write(fd,raw[offset:])
        seals=0x0f
        fcntl.fcntl(fd,getattr(fcntl,'F_ADD_SEALS',1033),seals)
        if fcntl.fcntl(fd,getattr(fcntl,'F_GET_SEALS',1034))&seals!=seals:raise ValueError('native exact bytes not sealed')
        lib=ctypes.CDLL('/proc/self/fd/'+str(fd),mode=os.RTLD_LOCAL|os.RTLD_NOW)
        fn=getattr(lib,symbol);fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;fn.restype=ctypes.c_uint64
        # Retain each distinct fd until the whole comparison ends. Reusing a
        # /proc/self/fd pathname can cause dlopen to return an earlier handle.
        KEEPALIVE.append((fd,lib,fn))
        return {'path':str(path),'symbol':symbol,'file':row,'entry':fn,'memfd':fd,'seals':seals}
    except BaseException:
        os.close(fd);raise

def native_call(kernel,case,answer,native_only=False):
    source=case['source'];capacity=case['capacity'];family=case['family']
    workspace_length=case.get('workspace_length',32 if family==0 else 69632)
    control=struct.pack('<QQQQ',*case.get('control',(1,case['op'],0,0)))
    sb=bytearray([GUARD_BYTE])*GUARD+bytearray(source)+bytearray([GUARD_BYTE])*GUARD
    ob=bytearray([GUARD_BYTE])*GUARD+bytearray([FILL])*capacity+bytearray([GUARD_BYTE])*GUARD
    wb=bytearray([GUARD_BYTE])*GUARD+bytearray([FILL])*workspace_length+bytearray([GUARD_BYTE])*GUARD
    wb[GUARD:GUARD+min(32,workspace_length)]=control[:min(32,workspace_length)]
    sbefore=bytes(sb);obefore=bytes(ob);wbefore=bytes(wb)
    sa=(ctypes.c_ubyte*len(sb)).from_buffer(sb)
    oa=(ctypes.c_ubyte*len(ob)).from_buffer(ob)
    wa=(ctypes.c_ubyte*len(wb)).from_buffer(wb)
    addresses=[ctypes.addressof(a)+GUARD for a in (sa,oa,wa)]
    regions=[(addresses[0],len(source)),(addresses[1],capacity),(addresses[2],workspace_length)]
    for i,(a,n) in enumerate(regions):
        for b,m in regions[i+1:]:
            if n and m and max(a,b)<min(a+n,b+m):raise ValueError('qualification buffers alias')
    REPORT['native_call_attempts']+=1
    number=REPORT['native_call_attempts']
    attempt={'event':'native-call-attempt','number':number,'case':summary_case(case),
             'symbol':kernel['symbol'],'library_sha256':kernel['file']['sha256'],
             'pid':os.getpid(),'original_batch':answer.get('batch'),
             'original_response_offset':answer.get('response_offset'),
             'expected_code':answer['code'],'expected_body_sha256':digest(answer['body']),
             'native_only_abi_control':native_only}
    log(attempt)
    started=time.monotonic_ns()
    value=int(kernel['entry'](addresses[0],len(source),addresses[1],capacity,addresses[2],workspace_length))
    elapsed=time.monotonic_ns()-started
    REPORT['native_calls_completed']+=1
    code=value&0xffffffff;abi_status=value>>32
    errors=[]
    source_unchanged=bytes(sb)==sbefore
    output_guards=bytes(ob[:GUARD])==obefore[:GUARD] and bytes(ob[-GUARD:])==obefore[-GUARD:]
    workspace_guards=bytes(wb[:GUARD])==wbefore[:GUARD] and bytes(wb[-GUARD:])==wbefore[-GUARD:]
    control_unchanged=bytes(wb[GUARD:GUARD+min(32,workspace_length)])==wbefore[GUARD:GUARD+min(32,workspace_length)]
    if not source_unchanged:errors.append('source changed')
    if not output_guards:errors.append('output guard changed')
    if not workspace_guards:errors.append('workspace guard changed')
    if not control_unchanged:errors.append('control header changed')
    if abi_status!=0:errors.append('nonzero native ABI status')
    if code!=answer['code']:errors.append('return code differs from real original Rust' if not native_only else 'ABI refusal code differs')
    body=b''
    if code in (INVALID,CAPACITY):
        output_unchanged=bytes(ob)==obefore;workspace_unchanged=bytes(wb)==wbefore
        if not output_unchanged:errors.append('ABI failure wrote output')
        if not workspace_unchanged:errors.append('ABI failure wrote workspace')
        tail_unchanged=output_unchanged
    elif code<=capacity:
        body=bytes(ob[GUARD:GUARD+code])
        tail_unchanged=bytes(ob[GUARD+code:])==obefore[GUARD+code:]
        output_unchanged=bytes(ob)==obefore;workspace_unchanged=bytes(wb)==wbefore
        if body!=answer['body']:errors.append('complete output differs from real original Rust')
        if not tail_unchanged:errors.append('output suffix changed')
        if family==0 and not workspace_unchanged:errors.append('event control workspace changed')
    else:
        errors.append('native return exceeds output capacity');tail_unchanged=False
        output_unchanged=bytes(ob)==obefore;workspace_unchanged=bytes(wb)==wbefore
    body_offset=BODY.tell();BODY.write(struct.pack('<Q',len(body)));BODY.write(body)
    row={'event':'native-call-result','number':number,'case_id':case['id'],
         'symbol':kernel['symbol'],'pid':os.getpid(),'elapsed_ns':elapsed,
         'result_u64':value,'abi_status':abi_status,'code':code,'body_offset':body_offset,
         'body_frame_bytes':len(body)+8,'body_sha256':digest(body),
         'source_unchanged':source_unchanged,'output_guards_unchanged':output_guards,
         'workspace_guards_unchanged':workspace_guards,'control_unchanged':control_unchanged,
         'output_suffix_unchanged':tail_unchanged,'output_unchanged':output_unchanged,
         'workspace_unchanged':workspace_unchanged,
         'output_before_sha256':digest(obefore),'output_after_sha256':digest(ob),
         'workspace_before_sha256':digest(wbefore),'workspace_after_sha256':digest(wb),
         'errors':errors,'passed':not errors}
    log(row)
    if errors:
        REPORT['mismatches'].append({'number':number,'case_id':case['id'],'symbol':kernel['symbol'],'errors':errors})
        if len(REPORT['mismatches'])<=16:
            write(OUT/f'failure-{number:06d}.source',source)
            write(OUT/f'failure-{number:06d}.output',bytes(ob))
            write(OUT/f'failure-{number:06d}.workspace',bytes(wb))
        publish()
    if not source_unchanged or not output_guards or not workspace_guards:
        raise RuntimeError('native memory guard failure; retained original bytes')
    if REPORT['native_calls_completed']%128==0:
        JOURNAL.flush();BODY.flush();os.fsync(JOURNAL.fileno());os.fsync(BODY.fileno());publish()

def run_cases(label,iterator,kernels,retain=False):
    batch=[];size=0;kept_cases=[];kept_answers=[]
    def flush():
        nonlocal batch,size
        if not batch:return
        answers=original_batch(label,batch)
        for case,answer in zip(batch,answers,strict=True):
            REPORT['semantic_case_count']+=1
            for kernel in kernels[case['family']]:native_call(kernel,case,answer)
            if retain:
                kept_cases.append(case);kept_answers.append(answer)
        batch=[];size=0
    for case in iterator:
        admit_case(case)
        n=len(case['source'])+32
        if batch and (len(batch)>=64 or size+n>8*MAX_BUFFER):flush()
        batch.append(case);size+=n
    flush()
    return kept_cases,kept_answers

def main():
    global OUT,JOURNAL,BODY,ORACLE,NATIVE,EXPECTED_NATIVE
    if len(sys.argv)!=2:raise ValueError('one fixed execution configuration')
    configuration_path=Path(sys.argv[1]).resolve(strict=True)
    configuration=json.loads(configuration_path.read_bytes())
    if configuration['schema']!='codex.hia.learning-ledger.byte-worker-input.v1':
        raise ValueError('worker configuration schema')
    OUT=Path(configuration['output']).absolute()
    if OUT.resolve()!=OUT or OUT.is_relative_to(R) or R.is_relative_to(OUT):
        raise ValueError('private worker output must be outside source')
    ORACLE=Path(configuration['oracle']['path']).resolve(strict=True)
    NATIVE=Path(configuration['native_directory']).resolve(strict=True)
    EXPECTED_NATIVE=configuration['native_libraries']
    names={'learning_ledger_event.so','libcodex_hia_learning_ledger_event.so',
           'learning_ledger_envelope.so','libcodex_hia_learning_ledger_envelope.so'}
    if set(EXPECTED_NATIVE)!=names:raise ValueError('exact four library identities')
    OUT.mkdir()
    try:
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        libc=ctypes.CDLL(None,use_errno=True)
        libc.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong]
        libc.prctl.restype=ctypes.c_int
        if libc.prctl(4,0,0,0,0)!=0 or libc.prctl(3,0,0,0,0)!=0:raise OSError(ctypes.get_errno(),'disable child crash dumps')
        bind(configuration_path)
        bind(ORACLE,configuration['oracle']['sha256'])
        bind(CASE_SOURCE,'d27e207a0c45f1802ac0d31ff0275316ca0e0da878d81b194e8c90a9a7d0c5d8')
        bind(CP/'event-schema.json','12d73fe6ac395f65b13dfd4ce84c2f564d076908ed857f606dc12daf5d83cf7e')
        bind(Path(__file__).resolve())
        spec=importlib.util.spec_from_file_location('ledger_deterministic_inputs',CASE_SOURCE)
        cases=importlib.util.module_from_spec(spec);spec.loader.exec_module(cases)
        schema=json.loads((CP/'event-schema.json').read_bytes())
        if schema['source_revision']!='63a335b4773019e3f5c6ab191503427ed6dcc0d1' or [r[0] for r in schema['variants']]!=list(range(10)):
            raise ValueError('all original ten event tags')
        kernels={}
        for family,name in [(0,'learning_ledger_event'),(1,'learning_ledger_envelope')]:
            symbol='codex_hia_'+name
            kernels[family]=[sealed_library(NATIVE/(name+'.so'),'f0'),sealed_library(NATIVE/('lib'+symbol+'.so'),symbol)]
        REPORT['native_libraries']=[{k:v for k,v in row.items() if k!='entry'} for rows in kernels.values() for row in rows]
        JOURNAL=(OUT/'execution.jsonl').open('xb',buffering=0)
        BODY=(OUT/'native-outputs.bin').open('xb',buffering=0)
        for f in (JOURNAL,BODY):os.fchmod(f.fileno(),0o600)
        seeds,seed_answers=run_cases('typed-ten-tag-seeds',cases.seeds(schema),kernels,retain=True)
        if len(seeds)!=30 or {r['tag'] for r in seeds}!=set(range(10)):
            raise ValueError('real original seed coverage')
        event_cases,event_answers=run_cases('from-original-event-answers',
            cases.from_original_events(seeds,seed_answers),kernels,retain=True)
        envelope_cases,envelope_answers=run_cases('envelope-original-inputs',cases.envelope_inputs(),kernels,retain=True)
        run_cases('original-event-malformed',cases.event_transport_negatives(schema),kernels)
        frame_pairs=[(case,answer) for case,answer in zip(event_cases,event_answers,strict=True)
                     if case['family']==1 and case.get('derive')=='frame']
        parents=[x[0] for x in frame_pairs]+envelope_cases
        answers=[x[1] for x in frame_pairs]+envelope_answers
        run_cases('from-original-envelope-answers',cases.from_original_envelopes(parents,answers),kernels)
        for case in cases.native_only_controls(seeds[0]['source']):
            admit_case(case);REPORT['native_only_control_cases']+=1
            log({'event':'native-only-input','case':summary_case(case)})
            write(OUT/f'abi-source-{REPORT["native_only_control_cases"]:03d}.bin',case['source'])
            for kernel in kernels[case['family']]:
                native_call(kernel,case,{'code':INVALID,'body':b''},native_only=True)
        expected=2*(REPORT['semantic_case_count']+REPORT['native_only_control_cases'])
        if (REPORT['original_rust_request_records']!=REPORT['original_rust_responses_verified']
                or REPORT['semantic_case_count']!=REPORT['original_rust_responses_verified']
                or REPORT['native_call_attempts']!=expected or REPORT['native_calls_completed']!=expected):
            raise ValueError('complete actual original/native accounting')
        REPORT.update(original_rust_count_complete=True,native_count_complete=True,
            original_cases_executed=REPORT['original_rust_responses_verified'],
            candidate_native_calls=REPORT['native_calls_completed'],
            coverage={'event_tags':list(range(10)),'seed_count':30,
                      'V1_header':True,'V2_header_and_seal':True,'original_SHA2_answers':True,
                      'truncation_invalid_UTF8_noncanonical_length_trailing_data':True,
                      'ABI_capacity_failure_no_output_or_workspace_write':True,
                      'source_and_guard_bytes_checked_every_call':True,
                      'expected_semantic_bytes_source':'actual retained original Rust CLI stdout'},
            passed=not REPORT['mismatches'])
    except BaseException as e:
        REPORT['failure']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    finally:
        if not REPORT['original_rust_count_complete']:REPORT['original_cases_executed']=None
        if not REPORT['native_count_complete']:REPORT['candidate_native_calls']=None
        for f in (JOURNAL,BODY):
            if f is not None:
                try:f.flush();os.fsync(f.fileno());f.close()
                except BaseException as e:REPORT['post_errors'].append({'output_flush':repr(e)});REPORT['passed']=False
        for fd,lib,fn in KEEPALIVE:
            try:os.close(fd)
            except BaseException as e:REPORT['post_errors'].append({'memfd_close':repr(e)});REPORT['passed']=False
        REPORT['inputs_before']=list(INPUT_BEFORE.values());REPORT['inputs_after']=[]
        for p,old in INPUT_BEFORE.items():
            try:
                now=record(p);REPORT['inputs_after'].append(now)
                if now!=old:raise ValueError('input final identity differs')
            except BaseException as e:REPORT['post_errors'].append({'path':p,'error':repr(e)});REPORT['passed']=False
        REPORT['output_records']=[record(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.name not in ('report.json','report.partial')]
        publish();sync(OUT)
    print(json.dumps({k:REPORT[k] for k in ('passed','semantic_case_count','original_cases_executed','candidate_native_calls','native_only_control_cases')}))
    raise SystemExit(0 if REPORT['passed'] else 1)

if __name__=='__main__':main()
