"""One reviewed synthetic qualification, full candidate seal, then fixed own evaluation."""
from pathlib import Path
import hashlib,json,os,resource,signal,stat,sys,time

ROOT=Path(__file__).resolve().parent
EVENT='wsp0b80-old196-joint-gate-filter-development177-once-v1'
CAP=64<<20
RESERVE=2<<20


def read_source(path,cap,expected=None):
    if not path.is_absolute() or '..' in path.parts or any(p.is_symlink() for p in (path,*path.parents)):
        raise ValueError('exact nonsymlink source path')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=cap:
            raise ValueError('regular bounded source extent')
        if expected is not None and before.st_size!=expected['bytes']:
            raise ValueError('exact source extent')
        chunks=[];left=before.st_size
        while left:
            chunk=os.read(fd,min(left,65536))
            if not chunk:raise ValueError('complete source descriptor read')
            chunks.append(chunk);left-=len(chunk)
        after=os.fstat(fd);keys=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
        if tuple(getattr(before,k) for k in keys)!=tuple(getattr(after,k) for k in keys):
            raise ValueError('source descriptor changed during read')
    finally:os.close(fd)
    raw=b''.join(chunks)
    if expected is not None and hashlib.sha256(raw).hexdigest()!=expected['sha256']:
        raise ValueError('complete source byte hash')
    return raw


def main(expected):
    wall=time.monotonic();os.umask(0o077);sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:raise ValueError('nice15 required')
    signal.alarm(60)
    raw=read_source(ROOT/'PROTOCOL_FROZEN.json',128<<10)
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('exact frozen protocol SHA')
    protocol=json.loads(raw)
    if protocol['status']!='FROZEN_REVIEWED_ONCE' or protocol['event']!=EVENT or protocol['remote_root']!=str(ROOT):
        raise ValueError('exact reviewed event and root')
    for name,ref in protocol['sources'].items():
        read_source(ROOT/name,4<<20,ref)
    sys.path.insert(0,str(ROOT))
    # Every dependency loads while the actual-input read whitelist is still empty.
    from filter_rule import need
    from saved_io import pin
    from qualification import run as qualify
    from filter_pipeline import run
    with (ROOT/'ONCE.lock').open('xb') as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    output=ROOT/'filter_once';output.mkdir(mode=0o700,exist_ok=False)
    allowed=set();opened={};terminal_directory_sync=False

    def budget(terminal=False):
        need(time.process_time()<(45 if terminal else 42) and
             time.monotonic()-wall<(60 if terminal else 53),'fixed complete process acceptance limits')

    def hook(event,args):
        if event=='open':
            name,mode,flags=args
            need(isinstance(name,(str,bytes,os.PathLike)),'no arbitrary descriptor open')
            name=os.path.abspath(os.fsdecode(name))
            writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            directory_sync=terminal_directory_sync and name in (str(output),str(ROOT)) and \
                bool(flags&os.O_DIRECTORY) and not writing
            need(name.startswith(str(output)+os.sep) if writing else name in allowed or directory_sync,
                 'phase-specific closed input/output boundary: '+name)
            need(name in opened or len(opened)<8192,'bounded open accounting')
            row=opened.setdefault(name,dict(reads=0,writes=0));row['writes' if writing else 'reads']+=1
        elif event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.posix_spawn','os.exec'):
            raise ValueError('no external child or network')

    class Writer:
        def __init__(self):
            self.output=output;self.total=len(raw);self.rows=[];self.sealed=frozenset()
        def seal_candidates(self,names):
            need(not self.sealed and len(names)==1240 and names<={r['name'] for r in self.rows},
                 'all original fixed candidates and global seal written')
            self.sealed=frozenset(names)
        def bytes(self,name,data,terminal=False):
            budget(terminal)
            need(type(data) is bytes and '/' not in name and name not in ('','.','..') and
                 name not in self.sealed and len(data)<=4<<20 and len(self.rows)<1460 and
                 self.total+len(data)<=CAP-(0 if terminal else RESERVE),'precharged output cap and immutable seal')
            self.total+=len(data)
            with (output/name).open('xb') as handle:
                handle.write(data);handle.flush();os.fsync(handle.fileno())
            row=dict(name=name,**pin(data));self.rows.append(row);return row
        def json(self,name,value,terminal=False):
            data=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
            return self.bytes(name,data,terminal)
        def final_extent(self):
            rows=list(output.iterdir())
            need(len(rows)==len(self.rows) and {p.name for p in rows}=={r['name'] for r in self.rows} and
                 all(p.is_file() and not p.is_symlink() for p in rows),'complete output file axis')
            need(sum(p.stat().st_size for p in rows)+(ROOT/'ONCE.lock').stat().st_size==self.total<=CAP,
                 'actual final output bytes include original lock')

    writer=Writer();sys.addaudithook(hook)
    writer.json('START.json',dict(event=EVENT,protocol_sha256=expected,sources=protocol['sources'],
        metadata_inputs=protocol['metadata_inputs'],Python=sys.version,OS=list(os.uname()),
        actual_input_whitelist_initially_empty=True))
    try:
        qualification=qualify()
        need(qualification['complete'] is True and qualification['actual_inputs_read']==0,
             'synthetic qualification before any actual metadata or payload')
        writer.json('SYNTHETIC_QUALIFICATION.json',qualification)
        budget();allowed.update(ref['path'] for ref in protocol['metadata_inputs'].values())
        result=run(protocol,allowed,writer,budget)
        result.update(event=EVENT,synthetic_qualification=qualification,
            CPU_before_result=time.process_time(),wall_before_result=time.monotonic()-wall,
            max_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            open_accounting_scope='snapshot before final metadata writes and two terminal directory fsync opens')
        writer.json('RESULT.json',result,terminal=True)
        writer.json('OPEN_ACCOUNTING.json',opened.copy(),terminal=True)
        writer.json('OUTPUT_MANIFEST.json',writer.rows.copy(),terminal=True)
        writer.final_extent()
        terminal_directory_sync=True
        for directory in (output,ROOT):
            budget(terminal=True)
            fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                need(stat.S_ISDIR(os.fstat(fd).st_mode),'exact terminal directory descriptor')
                os.fsync(fd)
            finally:os.close(fd)
        terminal_directory_sync=False
    except BaseException as error:
        frames=[];trace=error.__traceback__
        while trace is not None and len(frames)<64:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename,function=trace.tb_frame.f_code.co_name,
                               line=trace.tb_lineno));trace=trace.tb_next
        writer.json('STOPPED.json',dict(complete=False,type=type(error).__name__,error=str(error)[:2000],
            frames=frames,CPU=time.process_time(),wall=time.monotonic()-wall),terminal=True)
        print(json.dumps(dict(event=EVENT,complete=False,error_type=type(error).__name__)),file=sys.stderr,flush=True)
        return 1
    print(json.dumps(dict(event=EVENT,CPU_after_fsync=time.process_time(),wall_after_fsync=time.monotonic()-wall,
                         output_bytes_including_lock=writer.total,
                         output_and_ROOT_directory_fsync_completed=True)),flush=True)
    budget(terminal=True);signal.alarm(0);return 0


if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('exact frozen protocol SHA required')
    raise SystemExit(main(sys.argv[1]))
