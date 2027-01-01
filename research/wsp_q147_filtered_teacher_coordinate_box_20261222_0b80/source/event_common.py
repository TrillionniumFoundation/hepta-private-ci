"""Bounded startup/terminal helpers; no research input is read at import time."""
from pathlib import Path
import hashlib
import importlib
import os
import resource
import signal
import stat
import sys
import time
from bounded_io import need, pin, unique, json_bytes

THREADS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
    'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')


def raw_file(path, *, cap, expected=None):
    path=Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'absolute startup path')
    for parent in (path,*path.parents):
        need(not parent.is_symlink(), 'no startup path symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=cap,
            'bounded regular startup file')
        pieces=[];left=before.st_size
        while left:
            chunk=os.read(fd,min(left,65536));need(bool(chunk),'complete startup extent')
            pieces.append(chunk);left-=len(chunk)
        after=os.fstat(fd)
        need(all(getattr(before,k)==getattr(after,k) for k in
            ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable startup descriptor')
    finally:os.close(fd)
    raw=b''.join(pieces)
    if expected is not None:need(pin(raw)==expected,'complete startup byte pin')
    return raw


def load_contract(root, filename, digest, expected_status):
    need(len(digest)==64 and all(c in '0123456789abcdef' for c in digest),'protocol SHA argument')
    raw=raw_file(root/filename,cap=2<<20)
    need(hashlib.sha256(raw).hexdigest()==digest,'frozen protocol before any target import')
    protocol=unique(raw)
    need(protocol['status']==expected_status and protocol['remote_root']==str(root),
        'explicitly frozen event and exact execution root')
    rows=[]
    for name,identity in protocol['source_files'].items():
        need(Path(name).name==name and len(name)<=128,'fixed source basename')
        data=raw_file(root/name,cap=1<<20,expected=identity)
        rows.append(dict(path=str(root/name),**pin(data)))
    need(len(rows)<=40,'bounded source closure')
    return protocol,rows


def numerical_environment():
    need(all(os.environ.get(k)=='1' for k in THREADS),'six numerical thread variables already fixed')
    need(sys.flags.isolated and sys.flags.dont_write_bytecode,'isolated interpreter with no bytecode writes')
    need(sys.byteorder=='little','fixed little-endian raw word contract')
    sys.set_int_max_str_digits(6000)
    need(sys.get_int_max_str_digits()==6000,'bounded rational decimal serialization contract')
    allowed=os.sched_getaffinity(0)
    need(bool(allowed),'one available execution CPU')
    os.sched_setaffinity(0,{min(allowed)})
    need(os.getpriority(os.PRIO_PROCESS,0)>=15,'inherited nice priority at least15')


def preload_standard():
    # These are observed lazy dependencies of the fixed original AST/JSON path.
    for name in ('ast','encodings.cp437','decimal','fractions','gzip','zlib','traceback'):
        importlib.import_module(name)
    if sys.version_info>=(3,14):importlib.import_module('_ast_unparse')


def loaded_python_paths():
    result=set()
    for module in list(sys.modules.values()):
        for key in ('__file__','__cached__'):
            value=getattr(module,key,None)
            if type(value) is str and os.path.isabs(value) and Path(value).is_file():
                result.add(str(Path(value).resolve()))
    need(len(result)<=4096,'bounded preloaded dependency paths')
    return result


def elapsed_budget(cpu0,wall0,cpu,wall):
    def check():
        need(time.process_time()-cpu0<=cpu and time.monotonic()-wall0<=wall,
            'whole active phase elapsed budget')
    return check


def set_child_wait_limits(soft_cpu,hard_cpu):
    resource.setrlimit(resource.RLIMIT_CPU,(soft_cpu,hard_cpu))
    # At most one child is activated; all waiting children remain at64MiB.
    resource.setrlimit(resource.RLIMIT_AS,(64<<20,832<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(128<<20,128<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def activate_child():
    resource.setrlimit(resource.RLIMIT_AS,(832<<20,832<<20))


def alarm_after(seconds):
    def stop(_signum,_frame):raise TimeoutError('fixed active wall alarm')
    signal.signal(signal.SIGALRM,stop);signal.alarm(seconds)


def receive_gate(phase,digest):
    chunks=[];used=0
    while True:
        raw=os.read(0,min(4096,32769-used))
        if not raw:break
        used+=len(raw);need(used<=32768,'bounded parent release message');chunks.append(raw)
    if not used:return None
    gate=unique(b''.join(chunks),32768)
    need(gate['phase']==phase and gate['protocol_sha256']==digest and gate['release'] is True,
        'one explicit phase release from fixed parent')
    return gate


def finalize(writer,scope,ledger,result, *, event,phase,protocol_sha256,cpu0,wall0,source_reads):
    writer.json('OPEN_AUDIT.json',scope.opens,terminal=True)
    writer.json('SOURCE_READS.json',source_reads,terminal=True)
    result_ref=writer.json('RESULT.json',result,terminal=True)
    manifest_ref=writer.json('OUTPUT_MANIFEST.json',writer.files.copy(),terminal=True)
    end=dict(schema='hepta.q147-teacher-box-child-end.v1',event=event,phase=phase,
        protocol_sha256=protocol_sha256,complete=result.get('complete') is True,
        result=result_ref,manifest=manifest_ref,ledger=ledger,
        CPU_before_END=time.process_time()-cpu0,wall_before_END=time.monotonic()-wall0,
        bytes_before_END=writer.used,
        counts_are_snapshots_before_END_serialization=True)
    writer.json('END.json',end,terminal=True);writer.sync_directory()
    print(json_bytes(dict(event=event,phase=phase,complete=end['complete'],result=result_ref,
        CPU_after_fsync=time.process_time()-cpu0,wall_after_fsync=time.monotonic()-wall0,
        phase_output_bytes=writer.used)).decode(),end='',flush=True)
    # The alarm remains active through explicit stdout flush and process shutdown.
    return end
