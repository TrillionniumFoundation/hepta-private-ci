"""One saved metadata join. No CSR, hidden states, worlds, model or solver."""
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time

ROOT = Path(__file__).resolve().parent
WALL0 = time.monotonic()
READ_CAP, WRITE_CAP = 256 << 10, 32 << 10
reads, outputs = [], []
written = 0

def need(ok, why):
    if not ok:
        raise ValueError(why)

def tick():
    need(time.process_time() <= 2 and time.monotonic()-WALL0 <= 5, 'TIME_LIMIT')

def alarm(sig, frame):
    raise TimeoutError('WALL_ALARM')

def read(path, size, sha):
    need(type(size) is int and 0 <= size and sum(x['bytes'] for x in reads)+size <= READ_CAP,
         'INPUT_PRECHARGE')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_size == size, 'INPUT_EXTENT')
        raw = bytearray()
        while len(raw) < size:
            b = os.read(fd, min(65536, size-len(raw)))
            need(bool(b), 'INPUT_SHORT'); raw.extend(b)
        need(not os.read(fd, 1), 'INPUT_GREW')
        b = os.fstat(fd)
        key = lambda s: (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(key(a) == key(b), 'INPUT_CHANGED')
    finally:
        os.close(fd)
    raw = bytes(raw)
    need(hashlib.sha256(raw).hexdigest() == sha, 'INPUT_SHA')
    reads.append(dict(path=str(path),bytes=size,sha256=sha)); tick()
    return raw

def encode(x):
    return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def charge(raw):
    global written
    need(written+len(raw) <= WRITE_CAP, 'OUTPUT_PRECHARGE')
    written += len(raw)

def sync(path):
    fd = os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
    try: os.fsync(fd)
    finally: os.close(fd)

def save(out,name,value):
    need('/' not in name and name.endswith('.json'), 'OUTPUT_NAME')
    raw = encode(value); charge(raw)
    with (out/name).open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    ref = dict(name=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    outputs.append(ref)
    return ref

def emit(value):
    raw=encode(value); charge(raw)
    sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()

def main():
    need(len(sys.argv)==3,'PROTOCOL_SIZE_SHA')
    resource.setrlimit(resource.RLIMIT_CPU,(2,2))
    resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32<<10,32<<10))
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    resource.setrlimit(resource.RLIMIT_NPROC,(0,0))
    cpus=os.sched_getaffinity(0); need(bool(cpus),'AFFINITY')
    os.sched_setaffinity(0,{min(cpus)})
    signal.signal(signal.SIGALRM,alarm); signal.setitimer(signal.ITIMER_REAL,4.8)
    p=json.loads(read(ROOT/'PROTOCOL_FROZEN.json',int(sys.argv[1]),sys.argv[2]))
    need(p['schema']=='hepta.q147.saved-farkas-axis-join.v1' and
         p['status']=='FROZEN_FOR_ONE_SAVED_METADATA_JOIN' and p['execution_authorized'] is True and
         p['event_key']=='wsp0b80-q147-farkas-support-join-once-v1','FROZEN_AUTHORITY')
    need(p['limits']==dict(cpu_seconds=2,wall_seconds=5,alarm_seconds=4.8,
         memory_as_bytes=128<<20,input_bytes=READ_CAP,output_bytes=WRITE_CAP,threads=1),'LITERAL_LIMITS')
    read(ROOT/'run_once.py',p['source']['bytes'],p['source']['sha256'])
    names=('row_axis','lambda','matrix_seal','actual_result','prepare_matrix_source','teacher_geometry_source')
    need(tuple(p['input_order'])==names and set(p['inputs'])==set(names),'FIXED_INPUT_SET')
    out=Path(p['output_root'])
    need(out==Path('/dev/shm/wsp0b80-recoverable-cache-v1/q147_farkas_support_join_v1/actual_once'),
         'FIXED_OUTPUT_ROOT')
    out.mkdir(mode=0o700); sync(out.parent)
    save(out,'CLAIM.json',dict(event_key=p['event_key'],protocol_sha256=sys.argv[2],pid=os.getpid(),replay=False))
    result=dict(schema=p['schema'],complete=False,status='FAILED',protocol_sha256=sys.argv[2],
                new_LP=0,new_model=0,new_DP=0,CSR_hidden_world_reads=0)
    try:
        blobs={name:read(Path(p['inputs'][name]['path']),p['inputs'][name]['bytes'],
                         p['inputs'][name]['sha256']) for name in names}
        seal=json.loads(blobs['matrix_seal']); old=json.loads(blobs['actual_result'])
        need(seal['complete'] is True and seal['rows']==4569 and seal['variables']==147 and
             seal['worlds']==177 and seal['full_states']==76984,'SEALED_MATRIX_AXES')
        ref=seal['rows_artifacts']['ROW_AXIS.u32le']
        need(ref['bytes']==len(blobs['row_axis']) and ref['sha256']==p['inputs']['row_axis']['sha256'],
             'ROW_AXIS_SEAL_BINDING')
        need(old['complete'] is True and old['verified'] is True and old['witness']['verified'] is True and
             old['witness']['rows']==4569 and old['witness']['columns']==147 and
             old['witness']['lambda_positive_count']==23,'ORIGINAL_VERIFIED_WITNESS')
        need(old['multiplier']['sha256']==p['inputs']['lambda']['sha256'] and
             old['multiplier']['bytes']==len(blobs['lambda']),'MULTIPLIER_BINDING')
        for name in ('prepare_matrix_source','teacher_geometry_source','matrix_seal'):
            ref=p['inputs'][name]
            need(any(x['bytes']==ref['bytes'] and x['sha256']==ref['sha256'] for x in old['input_reads']),
                 'ORIGINAL_PRODUCER_BINDING')
        need(len(blobs['row_axis'])==4569*16 and len(blobs['lambda'])==4569*8,'FULL_EXTENTS')
        joined=[]; pairs=collections.Counter(); teachers=collections.Counter()
        competitors=collections.Counter(); heads=collections.Counter(); worlds=set(); states=set()
        for i,(axis,(value,)) in enumerate(zip(struct.iter_unpack('<4I',blobs['row_axis']),
                                              struct.iter_unpack('<d',blobs['lambda']))):
            tick(); world,state,teacher,other=axis
            need(world<177 and state<76984 and teacher<6 and other<6 and teacher!=other,'AXIS_DOMAIN')
            need(math.isfinite(value) and value>=0,'FINITE_NONNEGATIVE_MULTIPLIER')
            if value==0: continue
            need(len(joined)<23,'POSITIVE_COUNT_CAP')
            h=sorted({a for a in (teacher,other) if 1<=a<=3})
            joined.append(dict(row=i,world_ordinal=world,state_index=state,teacher_action=teacher,
                competitor_action=other,earlier_competitor_margin_row=other<teacher,
                mutable_head_slots_by_action=h,lambda_original_f64le_hex=blobs['lambda'][8*i:8*i+8].hex(),
                lambda_exact_hex_float=value.hex()))
            pairs[teacher,other]+=1; teachers[teacher]+=1; competitors[other]+=1; heads.update(h)
            worlds.add(world); states.add((world,state))
        need(len(joined)==23,'EXACT_POSITIVE_COUNT')
        result.update(complete=True,status='COMPLETED',rows_checked=4569,positive_rows=23,zero_rows=4546,
            joined_rows=joined,unique_world_ordinals=sorted(worlds),unique_world_count=len(worlds),
            unique_world_state_count=len(states),original_verified_witness=True,
            teacher_competitor_counts=[dict(teacher=a,competitor=b,count=n) for (a,b),n in sorted(pairs.items())],
            teacher_action_counts=dict(sorted(teachers.items())),competitor_action_counts=dict(sorted(competitors.items())),
            mutable_head_slot_row_counts=dict(sorted(heads.items())),
            earlier_margin_rows=sum(x['earlier_competitor_margin_row'] for x in joined),
            original_world_axis_index=seal['original_source_index'],
            scope='Support of one saved dual witness, not a minimum conflict set',
            head_scope='Action slots by source structure; no coefficient/hidden inspection',
            world_scope='Original development177 ordinal, not an invented public world identifier')
    except Exception as e:
        result.update(error_type=type(e).__name__,error=str(e)[:160])
    result['input_reads']=list(reads)
    rr=save(out,'RESULT.json',result)
    save(out,'OUTPUT_MANIFEST.json',dict(schema='hepta.saved-axis-join-output.v1',artifacts=list(outputs)))
    sync(out)
    terminal=dict(status=result['status'],complete=result['complete'],result=rr,
        cpu_after_result_fsync=time.process_time(),wall_after_result_fsync=time.monotonic()-WALL0,
        input_bytes=sum(x['bytes'] for x in reads),input_read_count=len(reads),
        output_bytes_before_terminal=written,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        terminal_and_stdout_precharged=True)
    terminal['resource_pass']=(terminal['cpu_after_result_fsync']<=2 and terminal['wall_after_result_fsync']<=5)
    save(out,'TERMINAL.json',terminal); sync(out)
    emit(dict(event_key=p['event_key'],status=result['status'],result_sha256=rr['sha256']))
    tick()
    emit(dict(post_fsync_previous_stdout_flush_cpu=time.process_time(),
              post_fsync_previous_stdout_flush_wall=time.monotonic()-WALL0,
              output_bytes_before_this_line=written,resource_pass=True))
    tick(); signal.setitimer(signal.ITIMER_REAL,0)
    return 0 if result['complete'] and terminal['resource_pass'] else 1

if __name__=='__main__':
    raise SystemExit(main())
