"""One bounded, read-only snapshot of the observed Pocket4 paper execution journal.

All output is placed in a new research directory. No runtime-state, orders,
credentials, service state, configuration, or broker connection is modified.
"""
import collections
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

SOURCE = '/home/alex/.local/state/heptatrader/execution/oms-journal.jsonl'
SOURCE_SIZE = 53092563
SOURCE_SHA = '1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80'
CHECKPOINT = '/home/alex/.local/state/heptatrader/execution/ib-fx-cash-restart-attestation'
CHECKPOINT_SIZE = 192
CHECKPOINT_SHA = 'd8cd76d6474bd318bbc30b7be80399fbb017f58cd8ec755bb9f942b17e57b447'
CUTOFF = 1793743883318
OUT = Path('/home/alex/wsp601614-pocket4-cash-journal-readonly-20261220-v1')
resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, 256*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (16*1024**2, 16*1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
os.nice(15)
signal.alarm(40)
t0, c0 = time.monotonic(), time.process_time()
OUT.mkdir(mode=0o700, exist_ok=False)
os.umask(0o077)

def digest(b): return hashlib.sha256(b).hexdigest()
def signature(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
def opened(path, expected_size):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    s = os.fstat(fd)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size != expected_size:
        os.close(fd)
        raise ValueError('SOURCE_METADATA_MISMATCH')
    return os.fdopen(fd, 'rb'), signature(s)
def write_json(name, body):
    with (OUT/name).open('x', encoding='utf-8') as f:
        json.dump(body,f,sort_keys=True,ensure_ascii=False,indent=2)
        f.write('\n'); f.flush(); os.fsync(f.fileno())
def file_pin(path):
    h=hashlib.sha256(); n=0
    with path.open('rb') as f:
        while True:
            b=f.read(1048576)
            if not b: break
            h.update(b); n+=len(b)
    return {'bytes':n,'sha256':h.hexdigest()}

try:
    f, before = opened(CHECKPOINT, CHECKPOINT_SIZE)
    with f:
        checkpoint = f.read(CHECKPOINT_SIZE+1)
        if signature(os.fstat(f.fileno())) != before: raise ValueError('CHECKPOINT_CHANGED_DURING_READ')
    if len(checkpoint)!=CHECKPOINT_SIZE or digest(checkpoint)!=CHECKPOINT_SHA:
        raise ValueError('CHECKPOINT_BYTES_MISMATCH')
    # The cutoff is bound to the original source data; this is not a new baseline.
    if str(CUTOFF).encode() not in checkpoint: raise ValueError('CUTOFF_NOT_IN_PINNED_CHECKPOINT')
    with (OUT/'checkpoint.original').open('xb') as f:
        f.write(checkpoint); f.flush(); os.fsync(f.fileno())
    events, after_events = collections.Counter(), collections.Counter()
    rows=after_rows=total=selected_bytes=0
    times=[]
    raw_hash=hashlib.sha256(); selected_hash=hashlib.sha256()
    f, before=opened(SOURCE,SOURCE_SIZE)
    with f, (OUT/'journal.full.original.jsonl.gz').open('xb') as compressed, (OUT/'journal.after_checkpoint.original.jsonl.gz').open('xb') as selected:
        with gzip.GzipFile(filename='',fileobj=compressed,mode='wb',compresslevel=1,mtime=0) as gz, gzip.GzipFile(filename='',fileobj=selected,mode='wb',compresslevel=1,mtime=0) as sz:
            while True:
                b=f.readline(2*1024**2+1)
                if not b: break
                if len(b)>2*1024**2 or not b.endswith(b'\n'): raise ValueError('JOURNAL_LINE_LIMIT_OR_INCOMPLETE')
                total+=len(b)
                if total>SOURCE_SIZE: raise ValueError('JOURNAL_GREW')
                raw_hash.update(b); gz.write(b)
                row=json.loads(b)
                if not isinstance(row,dict): raise ValueError('NONOBJECT_JOURNAL_ROW')
                ts=row.get('ts_ms')
                if not isinstance(ts,int) or isinstance(ts,bool): raise ValueError('NONINTEGER_TIMESTAMP')
                event=row.get('event')
                if not isinstance(event,str): raise ValueError('NONSTRING_EVENT')
                rows+=1; events[event]+=1
                if ts>CUTOFF:
                    after_rows+=1; after_events[event]+=1
                    selected_bytes+=len(b); selected_hash.update(b); sz.write(b)
                    if not times: times=[ts,ts]
                    else: times=[min(times[0],ts),max(times[1],ts)]
            if signature(os.fstat(f.fileno())) != before: raise ValueError('JOURNAL_CHANGED_DURING_READ')
        compressed.flush(); os.fsync(compressed.fileno())
        selected.flush(); os.fsync(selected.fileno())
    if total != SOURCE_SIZE or raw_hash.hexdigest() != SOURCE_SHA:
        raise ValueError('JOURNAL_FULL_BYTES_MISMATCH')
    out={
        'schema':'hepta.pocket4.cash-journal-readonly.v1', 'status':'COMPLETE_PINNED_READONLY_SNAPSHOT',
        'source_bytes':total, 'source_sha256':raw_hash.hexdigest(), 'source_rows':rows,
        'checkpoint_bytes':len(checkpoint), 'checkpoint_sha256':digest(checkpoint),
        'cutoff_ms':CUTOFF, 'after_checkpoint_rows':after_rows,
        'after_checkpoint_raw_bytes':selected_bytes, 'after_checkpoint_sha256':selected_hash.hexdigest(),
        'after_checkpoint_time_range_ms':times, 'all_event_counts':dict(events),
        'after_checkpoint_event_counts':dict(after_events),
        'compressed_files':{p.name:file_pin(p) for p in sorted(OUT.glob('*.gz'))},
        'source_open_flags':'O_RDONLY|O_NOFOLLOW|O_CLOEXEC', 'source_fstat_unchanged':True,
        'runtime_state_writes':0, 'service_control_calls':0, 'broker_calls':0,
        'wall_seconds':time.monotonic()-t0,'cpu_seconds':time.process_time()-c0,
        'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'output_directory':str(OUT)
    }
    write_json('RESULT.json',out)
    print(json.dumps(out,sort_keys=True,ensure_ascii=False),flush=True)
except BaseException as exc:
    failed={'schema':'hepta.pocket4.cash-journal-readonly.v1','status':'FAILED',
            'error_type':type(exc).__name__,'error':str(exc),
            'wall_seconds':time.monotonic()-t0,'cpu_seconds':time.process_time()-c0,
            'runtime_state_writes':0,'service_control_calls':0,'broker_calls':0}
    write_json('FAILED.json',failed)
    print(json.dumps(failed,sort_keys=True),flush=True)
    raise
