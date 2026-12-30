"""Whole collected originals and one original independent R1 saved checker.
No producer import, solve, new point, square-root search, model or cloud call.
Root separately admits official plan/execute/collect/owned release.
"""
import time
STARTED=time.monotonic()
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
signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+150-time.monotonic()))
import argparse
import hashlib
import io
import json
from pathlib import Path
import resource
import stat
import sys
import struct
import subprocess
import traceback
import zipfile
DEADLINE=STARTED+105
CLOSING=False
READ_ORIGINALS={}
CAPTURE_ACTIVE=True
def alarm(*unused):
    global CLOSING,DEADLINE
    kill_child()
    if CLOSING:os._exit(124)
    CLOSING=True;DEADLINE=min(STARTED+150,time.monotonic()+45)
    signal.setitimer(signal.ITIMER_REAL,max(.001,DEADLINE-time.monotonic()))
    raise TimeoutError('Saved work deadline; close is absolute and owns child')
def check():
    if time.monotonic()>=DEADLINE:alarm()
signal.signal(signal.SIGALRM,alarm)
signal.signal(signal.SIGXCPU,alarm)
signal.setitimer(signal.ITIMER_REAL,max(.001,DEADLINE-time.monotonic()))
def encode(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()
TASK='ndu-four-modal-allocation-early-bounds-colab-29c21622-v1'
PROFILE='ndu.four-modal-allocation.early-bounds.private-colab.v1'
MATH_MF={'bytes': 6436, 'sha256': '03e8aea347a2ce85eaac45849180f48373c94fcf774e1eebb28165cf770b64fc'}
MATH_ZIP={'bytes': 108257, 'sha256': '9060f4d548d08d31e71d6e4bd237eacf783a84317d78385112b547e62d76b4a4'}
FLAGS=('mathematical_source_and_scope_reviewed', 'whole_carrier_and_failure_preservation_reviewed', 'official_private_CPU600_and_complete_parts_reviewed', 'independent_saved_math_and_lifecycle_boundary_reviewed')
PROCESS_PROFILE={'name': 'private-cpu-process-600-as16g-v1', 'wall_seconds': 600, 'cpu_soft_seconds': 550, 'cpu_hard_seconds': 560, 'address_space_bytes': 17179869184, 'file_bytes': 4194304, 'nofile': 64, 'core_bytes': 0, 'nice': 15, 'affinity_count': 1, 'scope': 'scientific-child-process', 'cgroup_enforced': False, 'aggregate_memory_or_CPU_quota_claimed': False}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'Unique saved JSON keys'); result[key] = value
        return result
    def bad(_):
        raise ValueError('Finite JSON metadata')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def read(path, cap):
    check(); path = Path(path)
    need(path.is_absolute() and '..' not in path.parts and all(
         stat.S_ISDIR(os.lstat(p).st_mode) for p in path.parents), 'Real input parents')
    before = os.lstat(path)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
         'Bounded complete saved regular file')
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    token = lambda s: tuple(getattr(s, k) for k in fields)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as f:
        need(token(os.fstat(f.fileno())) == token(before), 'Opened exact saved descriptor')
        raw = f.read(cap + 1)
        need(len(raw) == before.st_size and f.read(1) == b'' and
             token(os.fstat(f.fileno())) == token(before) == token(os.lstat(path)), 'Whole saved EOF/stability')
    check()
    if CAPTURE_ACTIVE:
        old = READ_ORIGINALS.get(str(path))
        need(old is None or old == raw, 'Every reread original unchanged')
        READ_ORIGINALS[str(path)] = raw
        need(len(READ_ORIGINALS) <= 288 and sum(len(x) for x in READ_ORIGINALS.values()) <= 64 << 20,
             'Full saved source and artifact byte cap')
    return raw


def original_sources(root, expected_sha):
    raw = read(root / 'SOURCE_MANIFEST.json', 128 << 10)
    need(pin(raw)['sha256'] == expected_sha, 'Root-pinned full reader/carrier source identity')
    manifest = parse(raw); wanted = manifest['files']; paths = list(root.rglob('*'))
    need(len(paths) <= 256 and all(stat.S_ISREG(os.lstat(p).st_mode) or
         stat.S_ISDIR(os.lstat(p).st_mode) for p in paths), 'Only bounded real source tree')
    need(set(str(p.relative_to(root)) for p in paths if p.is_file()) ==
         set(wanted) | {'SOURCE_MANIFEST.json'}, 'All source members, no hidden helper')
    for name, expected in sorted(wanted.items()):
        path = Path(name)
        need(not path.is_absolute() and '..' not in path.parts and str(path) == name,
             'Safe source member name')
        need(pin(read(root / name, 4 << 20)) == expected, 'Every source complete original byte')
    return manifest, pin(raw)


def saved_zip(raw, max_members, max_total, member_cap):
    need(len(raw) >= 22, 'Whole ZIP end record')
    end = struct.unpack('<4s4H2LH', raw[-22:])
    need(end[0] == b'PK\x05\x06' and end[1:3] == (0, 0) and end[3] == end[4]
         and end[7] == 0 and end[5] + end[6] == len(raw) - 22,
         'Single disk complete ZIP, no comment or trailing bytes')
    found, cursor = {}, 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows = z.infolist()
        need(len(rows) == end[4] <= max_members and sum(r.file_size for r in rows) <= max_total,
             'Finite complete ZIP member inventory')
        for row in rows:
            check(); p = Path(row.filename)
            need(not p.is_absolute() and '..' not in p.parts and str(p) == row.filename
                 and row.filename not in found and not row.is_dir()
                 and stat.S_ISREG(row.external_attr >> 16)
                 and row.compress_type == zipfile.ZIP_STORED and row.flag_bits == 0
                 and row.extra == row.comment == b'' and row.header_offset == cursor
                 and row.file_size == row.compress_size <= member_cap,
                 'Exact regular ZIP_STORED original, no gap or hidden entry')
            local = struct.unpack('<4s5H3L2H', raw[cursor:cursor + 30])
            need(local[0] == b'PK\x03\x04' and local[2] == local[3] == 0
                 and local[6] == row.CRC and local[7] == local[8] == row.file_size
                 and local[10] == 0, 'Local header matches complete central original')
            start = cursor + 30 + local[9]
            need(raw[cursor + 30:start] == row.filename.encode('ascii'), 'Exact local ZIP name')
            value = z.read(row)
            need(len(value) == row.file_size and raw[start:start + row.file_size] == value,
                 'Every member full CRC/EOF and physical original bytes')
            found[row.filename] = value; cursor = start + row.file_size
    need(cursor == end[6], 'All local bytes reach the exact central-directory boundary')
    return found


def inspect_originals(directory,source,source_sha,state_sha,progress):
    manifest,mf=original_sources(source,source_sha)
    names=[f'ORIGINALS_{i:02d}.part' for i in range(16)]+['TRANSPORT_INDEX.json','CARRIER_STATE.json','hepta-input-attestation.json','hepta-process-resources.json']
    originals={n:read(directory/n,3<<20 if n.endswith('.part') else 128<<10) for n in names}
    progress['artifact_pins']={n:pin(b) for n,b in originals.items()}
    state=parse(originals['CARRIER_STATE.json']);transport=parse(originals['TRANSPORT_INDEX.json'])
    att=parse(originals['hepta-input-attestation.json']);process=parse(originals['hepta-process-resources.json'])
    need(pin(originals['CARRIER_STATE.json'])['sha256']==state_sha,'Exact root-pinned complete terminal state')
    need(state['schema']==PROFILE+'.state' and state['passed'] is True and state['error'] is None
         and state['preservation_errors']==[] and state['producer_attempts']==1
         and state['saved_math_calls']==0 and state['saved_math_pending'] is True,
         'Exactly one successful producer, independent saved math still pending')
    identity={k:att[k] for k in ('job_id','payload_sha256','endpoint','kernel_id','session_id')}
    need(identity==state['identity']==process['identity'] and att['schema']=='hepta-colab-private-input-attestation-cpu600-v1'
         and att['all_file_bytes_verified_before_child'] is True and att['all_file_bytes_unchanged_after_child'] is True
         and att['router_binding']['task_id']==TASK,'One original before/after private identity')
    need(process['schema']=='hepta-colab-private-process-resource-cpu600-v1'
         and process['profile']==PROCESS_PROFILE and process['cgroup_enforced'] is False
         and process['source_imports_before_limits'] is False
         and process['actual_rlimits']=={'CPU':[550,560],'AS':[16<<30,16<<30],'FSIZE':[4<<20,4<<20],'NOFILE':[64,64],'CORE':[0,0]}
         and len(process['affinity'])==1 and process['nice']>=15,'Exact official CPU600 parent')
    need(transport['schema']==PROFILE+'.transport' and transport['all_observed_bytes_retained'] is True
         and transport['physical_partition_only'] is True and transport['full_single_archive_written_on_cloud'] is False
         and transport['original_math_IO_unchanged'] is True and transport['source_math_manifest']==MATH_MF
         and pin(originals['TRANSPORT_INDEX.json'])==state['transport_index'],'Exact complete source/transport link')
    need(len(transport['parts'])==16,'All sixteen predetermined binary parts')
    chunks=[];offset=0
    for i,row in enumerate(transport['parts']):
        name=f'ORIGINALS_{i:02d}.part';body=originals[name]
        need(row=={'name':name,'offset':offset,**pin(body)} and len(body)<=3<<20,'Consecutive complete original byte ranges')
        if i<15 and len(body)<3<<20:
            need(all(originals[f'ORIGINALS_{j:02d}.part']==b'' for j in range(i+1,16)),'Only an empty final tail')
        chunks.append(body);offset+=len(body)
    logical=b''.join(chunks)
    need(pin(logical)==transport['logical_archive']==state['logical_archive'] and len(logical)<=48<<20,'Whole reconstructed original ZIP length/SHA')
    files=saved_zip(logical,96,41<<20,4<<20)
    need(len(files)==transport['members'] and {n:pin(b) for n,b in files.items()}==transport['member_pins'],'Every whole original archive member')
    index=parse(files['FILE_INDEX.json'])
    need(index['schema']==PROFILE+'.logical-index' and set(files)==set(index['files'])|{'FILE_INDEX.json'}
         and all(pin(files[n])==p for n,p in index['files'].items()),'Every original indexed byte, not an abbreviated summary')
    private={n[8:]:b for n,b in files.items() if n.startswith('private/')}
    need(set(private)=={'MATH_SOURCE_ORIGINALS.zip','ROOT_REVIEW.json'}
         and {n:pin(b) for n,b in private.items()}=={r['name']:{k:r[k] for k in ('bytes','sha256')} for r in att['files']}
         and len(att['files'])==2 and sum(len(b) for b in private.values())==att['total_bytes']<=8<<20,'Every attested private original')
    need(pin(private['MATH_SOURCE_ORIGINALS.zip'])==MATH_ZIP
         and private['MATH_SOURCE_ORIGINALS.zip']==read(source/'provenance/r1/MATH_SOURCE_ORIGINALS.zip',4<<20),
         'Whole unchanged original R1 mathematical source archive')
    with zipfile.ZipFile(io.BytesIO(private['MATH_SOURCE_ORIGINALS.zip'])) as z:
        need(len(z.infolist())==37 and len(set(z.namelist()))==37,'All original source members')
        math={n:z.read(n) for n in z.namelist()}
    need(pin(math['SOURCE_MANIFEST.json'])==MATH_MF,'Exact original math manifest')
    mm=parse(math['SOURCE_MANIFEST.json'])
    need(set(math)==set(mm['files'])|{'SOURCE_MANIFEST.json'} and all(pin(math[n])==p for n,p in mm['files'].items()),'Complete original source closure')
    actual_math={n[12:]:b for n,b in files.items() if n.startswith('math_source/')}
    need(actual_math==math,'Every executed mathematical source body equals the frozen input')
    entry=read(source/'COLAB_ENTRY.py',128<<10)
    need(files['COLAB_ENTRY.original.py']==entry and pin(entry)==state['entry']
         and process['code_sha256']==pin(entry)['sha256'],'Whole original execution source and platform code binding')
    review=parse(private['ROOT_REVIEW.json'])
    need(review=={'schema':PROFILE+'.root-review','passed':True,'flags':{k:True for k in FLAGS},
         'carrier_entry':pin(entry),'private_sources':{'MATH_SOURCE_ORIGINALS.zip':MATH_ZIP},
         'math_manifest':MATH_MF,'carrier_source_manifest':mf,'actual_execution':None},'Root approved exact source, not a fabricated actual')
    oldatt=parse(files['platform/INPUT_BEFORE.original.json']);need(oldatt['all_file_bytes_unchanged_after_child'] is None,'Actual before-child original')
    oldatt['all_file_bytes_unchanged_after_child']=True
    need(oldatt==att and parse(files['platform/PROCESS_BEFORE.original.json'])==process,'Platform complete before/after relation')
    before=parse(files['CARRIER_SOURCE_BEFORE.json']);after=parse(files['CARRIER_SOURCE_AFTER.json'])
    need(before['schema']==PROFILE+'.source-before' and after['schema']==PROFILE+'.source-after'
         and before['identity']==after['identity']==identity and before['entry']==after['entry']==pin(entry)
         and before['private_inputs']==after['private_inputs']=={n:pin(b) for n,b in private.items()}
         and before['mathematics']==after['mathematics'],'Full source close, including stable source tokens')
    source_state=before['mathematics'];mathroot=source_state['root']
    need(source_state['manifest']==MATH_MF and set(source_state['files'])==set(math)
         and all(source_state['files'][n]['pin']==pin(b) for n,b in math.items())
         and Path(before['artifact_root']).is_absolute()
         and Path(before['artifact_root']).parent==Path(att['input_root']).parent
         and mathroot==str(Path(before['artifact_root'])/'original_math_source_v1'),
         'Complete source namespace and actual private work path')
    low=before['lowered_resources']
    need(low['actual_rlimits']=={'CPU':[180,210],'AS':[256<<20,256<<20],'FSIZE':[4<<20,4<<20],'NOFILE':[64,64],'CORE':[0,0]}
         and low['affinity']==process['affinity'] and low['nice']==process['nice'],'Original R1 carrier CPU/AS, official 4MiB file cap')
    cp=parse(files['CHILD_PROCESS.json']);rq=parse(files['CHILD_REQUEST.json'])
    producer_output=str(Path(mathroot).parent/'producer_once_v1/run/math_output')
    need(rq=={'argv':[process['python_executable'],'-E','-s','-S','-B','-u',mathroot+'/allocation_run.py','--output',producer_output],
         'cwd':mathroot,'stdin':'DEVNULL','wall_timeout_seconds':180,'environment':{'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8'},
         'source_manifest':MATH_MF,'new_child_session':True,'automatic_retry':False},'Exact original child command, environment and budget')
    need(cp['started'] is True and cp['return_code']==0 and cp['timed_out'] is False and cp['error'] is None
         and cp['launch_attempts']==1 and cp['argv']==rq['argv'] and cp['role']=='producer'
         and cp['stdout']==pin(files['child.stdout']) and cp['stderr']==pin(files['child.stderr'])
         and files['child.stderr']==b'','Actual child exit and complete logs')
    outputs={n[12:]:b for n,b in files.items() if n.startswith('math_output/')}
    wanted={'STATE.json','RESULT.json','SOURCE_BEFORE.json','SOURCE_AFTER.json'}|{f'TRACE_{i:02d}.jsonl' for i in range(8)}
    need(set(outputs)==wanted,'All twelve untouched mathematical outputs')
    st=parse(outputs['STATE.json']);result=parse(outputs['RESULT.json'])
    need(len(files['child.stdout'].splitlines())==1 and parse(files['child.stdout'])==st
         and st['schema']=='four_modal_allocation.early_bounds.execution.v1' and st['passed'] is True
         and st['error'] is None and 'preservation_error' not in st and st['completed_cases']==8
         and set(st['outputs'])==wanted-{'STATE.json'} and all(pin(outputs[n])==p for n,p in st['outputs'].items()),
         'Complete original mathematical success and every output pin')
    need(outputs['SOURCE_BEFORE.json']==outputs['SOURCE_AFTER.json']
         and parse(outputs['SOURCE_BEFORE.json'])=={n:pin(b) for n,b in math.items()},'Original math source close')
    need(result['passed'] is True and result['source_manifest']==MATH_MF and result['case_count']==len(result['cases'])==8
         and result['records']==sum(c['records'] for c in result['cases'])<=969
         and result['updates']==sum(c['updates'] for c in result['cases'])<=960
         and all(c['status'] in ('CONDITIONAL_GAP_CERTIFIED','BUDGET_HOLD') for c in result['cases']),
         'Eight original cases and every original HOLD before saved mathematics')
    carrier_result=parse(files['CARRIER_RESULT.json'])
    need(carrier_result==state['producer_result'] and carrier_result['result']==pin(outputs['RESULT.json'])
         and carrier_result['records']==result['records'] and carrier_result['updates']==result['updates']
         and carrier_result['case_statuses']==[{k:c[k] for k in ('case','status','global_conditional_gap_upper','target_gap')} for c in result['cases']],
         'Actual original result and host projection retain identical cases')
    runtime=parse(files['CARRIER_PROCESS.json'])
    need(runtime['schema']==PROFILE+'.process' and runtime['identity']==identity and runtime['error'] is None
         and runtime['preservation_errors']==[] and runtime['producer_attempts']==1
         and runtime['saved_math_calls']==0 and runtime['work_close_absolute']==[195,45,240]
         and runtime['automatic_retry'] is False,'Original bounded outer completed exactly once')
    required={'FILE_INDEX.json','COLAB_ENTRY.original.py','platform/INPUT_BEFORE.original.json','platform/PROCESS_BEFORE.original.json',
         'CARRIER_SOURCE_BEFORE.json','CARRIER_SOURCE_AFTER.json','CARRIER_RESULT.json','CARRIER_PROCESS.json',
         'CHILD_REQUEST.json','CHILD_PROCESS.json','child.stdout','child.stderr'}
    required|={'private/'+n for n in private}|{'math_source/'+n for n in math}|{'math_output/'+n for n in outputs}
    need(set(files)==required,'All and only complete successful original evidence')
    progress.update({'logical_archive':pin(logical),'members':len(files),'identity':identity,'original_case_statuses':carrier_result['case_statuses']})
    return math,outputs,result,mf

def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def put(path,raw,cap=4<<20,mode=0o400):
    check();need(len(raw)<=cap,'Complete bounded create-only saved file')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        os.fchmod(fd,mode);v=memoryview(raw)
        while v:
            check();n=os.write(fd,v);need(n>0,'Complete write progress');v=v[n:]
        os.fsync(fd)
    finally:os.close(fd)
    sync(path.parent)
    with path.open('rb') as f:need(f.read(cap+1)==raw and f.read(1)==b'','Exact complete saved write readback')
    return pin(raw)

def restore(files,root):
    root.mkdir(mode=0o700);sync(root.parent)
    made={root}
    for name,raw in sorted(files.items()):
        check();p=Path(name);need(not p.is_absolute() and '..' not in p.parts,'Safe original restore name')
        target=root/p
        for parent in reversed(target.parents):
            if root in parent.parents and parent not in made:
                parent.mkdir(mode=0o700);made.add(parent);sync(parent.parent)
        put(target,raw)
    for p in sorted(made,key=lambda p:len(p.parts),reverse=True):sync(p)

def saved_math(math,outputs,expected,out):
    global CHILD
    source=out/'original_math_source';originals=out/'producer_originals';resultdir=out/'independent_math'
    restore(math,source);restore(outputs,originals)
    argv=['/usr/bin/python3','-E','-s','-S','-B','-u',str(source/'check_saved.py'),
          '--originals',str(originals),'--output',str(resultdir)]
    request={'argv':argv,'cwd':str(source),'stdin':'DEVNULL','environment':{'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8'},
             'child_hard_wall_seconds':90,'math_manifest':MATH_MF,'automatic_retry':False}
    put(out/'SAVED_REQUEST.json',encode(request),128<<10)
    of=os.open(out/'saved.stdout',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    ef=os.open(out/'saved.stderr',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);sync(out)
    began=time.monotonic();error=None;rc=None
    try:
        check();need(CHILD is None,'Exactly one original saved-only child')
        CHILD=subprocess.Popen(argv,cwd=source,stdin=subprocess.DEVNULL,stdout=of,stderr=ef,env=request['environment'],close_fds=True,start_new_session=True)
        try:rc=CHILD.wait(timeout=max(.001,min(90,DEADLINE-time.monotonic())))
        except subprocess.TimeoutExpired:
            kill_child();rc=CHILD.wait(timeout=5);raise TimeoutError('Fixed original saved child hard deadline')
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc)};kill_child()
        if CHILD is not None and rc is None:
            try:rc=CHILD.wait(timeout=5)
            except BaseException:pass
    finally:
        os.fsync(of);os.fsync(ef);os.close(of);os.close(ef);sync(out)
    stdout=read(out/'saved.stdout',4<<20);stderr=read(out/'saved.stderr',4<<20)
    record={'argv':argv,'return_code':rc,'error':error,'launch_attempts':1,'stdout':pin(stdout),'stderr':pin(stderr),'elapsed_seconds':time.monotonic()-began}
    put(out/'SAVED_PROCESS.json',encode(record),128<<10)
    need(error is None and rc==0 and stderr==b'' and len(stdout.splitlines())==1,'Actual original independent checker successful complete exit')
    raw=read(resultdir/'RESULT.json',128<<10);value=parse(raw);said=parse(stdout)
    need(said=={'passed':True,'RESULT':pin(raw),'error':None,'preservation_error':None}
         and value['schema']=='four_modal_allocation.early_bounds.saved_reader.v1'
         and value['passed'] is True and value['error'] is None
         and value['producer_imports']==value['new_solver_points']==value['new_sqrt_searches']==0
         and value['physical_model_kernel_codec_calls']==0,'Complete original saved mathematics and zero new search')
    need(value['cases']==[{'case':c['case'],'status':c['status'],'gap_upper':c['global_conditional_gap_upper'],
         'records':c['records'],'updates':c['updates']} for c in expected['cases']], 'Saved cases joined to every original result row')
    for name,body in math.items():need(read(source/name,512<<10)==body,'Restored mathematical source remains exact')
    for name,body in outputs.items():need(read(originals/name,4<<20)==body,'All original mathematical outputs remain exact')
    return {'report':pin(raw),'checks':value['checks'],'cases':value['cases'],'actual_saved_math_calls':1,
            'new_producer_calls':0,'new_points':0,'new_root_searches':0}

def main():
    global DEADLINE,CLOSING,CAPTURE_ACTIVE
    parser=argparse.ArgumentParser();parser.add_argument('--source',required=True);parser.add_argument('--source-manifest-sha256',required=True)
    parser.add_argument('--artifacts',required=True);parser.add_argument('--state-sha256',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();os.umask(0o077);sys.dont_write_bytecode=True
    for n,v in {'CPU':(120,150),'AS':(512<<20,512<<20),'FSIZE':(64<<20,64<<20),'NOFILE':(64,64),'CORE':(0,0)}.items():
        resource.setrlimit(getattr(resource,'RLIMIT_'+n),v)
    allowed=sorted(os.sched_getaffinity(0));need(bool(allowed),'Saved reader actual CPU');os.sched_setaffinity(0,{allowed[0]})
    if os.nice(0)<15:os.nice(15-os.nice(0))
    out=Path(args.output).absolute();need(out.parent.resolve(strict=True)==out.parent and not out.exists(),'Fresh saved output')
    space=os.statvfs(out.parent);need(space.f_bavail*space.f_frsize>=512<<20,'Complete input/restoration disk budget')
    out.mkdir(mode=0o700);sync(out.parent);error=None;errors=[];progress={};result=None;archive=None
    try:
        math,outputs,original,mf=inspect_originals(Path(args.artifacts).absolute(),Path(args.source).absolute(),args.source_manifest_sha256,args.state_sha256,progress)
        # The retained input archive already contains these complete bytes. Do
        # not duplicate restored copies in the outer readset capture.
        CAPTURE_ACTIVE=False
        detail=saved_math(math,outputs,original,out)
        _,after=original_sources(Path(args.source).absolute(),args.source_manifest_sha256)
        need(after==mf,'Whole carrier/reader source close')
        result={'schema':PROFILE+'.saved-result','passed':True,'source_manifest':mf,'originals':progress,'saved_math':detail,
                'actual_cloud_normal_and_owned_release_root_admission':None,'new_scientific_producer_calls':0}
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()[-16384:]}
    finally:
        kill_child()
        if not CLOSING:
            CLOSING=True;DEADLINE=min(STARTED+150,time.monotonic()+45)
        signal.setitimer(signal.ITIMER_REAL,max(.001,DEADLINE-time.monotonic()));CAPTURE_ACTIVE=False
        try:
            index={};memory=io.BytesIO()
            with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
                for i,(path,body) in enumerate(sorted(READ_ORIGINALS.items())):
                    check();name=f'originals/{i:04d}.bin';index[name]={'path':path,**pin(body)}
                    info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100400<<16;z.writestr(info,body)
                info=zipfile.ZipInfo('INDEX.json',(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100400<<16;z.writestr(info,encode(index))
            raw=memory.getvalue();need(len(raw)<=64<<20,'Complete original read-prefix archive, no trimming')
            members=saved_zip(raw,289,63<<20,4<<20)
            need(set(members)==set(index)|{'INDEX.json'} and all(pin(members[n])=={k:v[k] for k in ('bytes','sha256')} for n,v in index.items()),'Whole read-prefix CRC/EOF')
            archive=put(out/'READ_ORIGINALS.zip',raw,64<<20)
        except BaseException as exc:errors.append({'phase':'complete-input-prefix','error':repr(exc)})
        body=encode({'passed':error is None and not errors and result is not None,'error':error,'result':result,
                     'preservation_errors':errors,'read_originals':archive,'work_close_absolute':[105,45,150],
                     'wall_seconds':time.monotonic()-STARTED,'root_lifecycle_admission':None})
        check();p=put(out/'RESULT.json',body,128<<10);passed=parse(body)['passed']
        print(json.dumps({'passed':passed,'result':p,'read_originals':archive},sort_keys=True),flush=True)
        check();os._exit(0 if passed else 1)

if __name__=='__main__':main()
