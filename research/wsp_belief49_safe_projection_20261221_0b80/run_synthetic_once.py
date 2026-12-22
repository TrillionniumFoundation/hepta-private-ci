"""One isolated synthetic qualification; actual private model inputs are absent."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time

ROOT = Path(__file__).resolve().parent
EVENT = 'wsp0b80-belief49-synthetic-once-v1'


def main(expected):
    wall = time.monotonic()
    os.umask(0o077); sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (512*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        raise ValueError('nice15 required')
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
        if os.environ.get(key) != '1':
            raise ValueError('one-thread environment required before NumPy')
    signal.alarm(15)
    raw = (ROOT/'SYNTHETIC_PROTOCOL_FROZEN.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('frozen qualification SHA')
    protocol = json.loads(raw)
    if protocol['status'] != 'FROZEN_REVIEWED_ONCE' or protocol['event'] != EVENT:
        raise ValueError('reviewed synthetic event')
    for name, identity in protocol['sources'].items():
        path = ROOT/name
        if Path(name).name != name or path.is_symlink() or path.stat().st_size != identity['bytes']:
            raise ValueError('regular exact source '+name)
        if hashlib.sha256(path.read_bytes()).hexdigest() != identity['sha256']:
            raise ValueError('source SHA '+name)
    with (ROOT/'SYNTHETIC_ONCE.lock').open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    sys.path.insert(0, str(ROOT))
    import numpy as np
    import numpy.linalg
    from event_io import Writer, install_scope
    from synthetic_checks import run
    out = Writer(ROOT/'synthetic_once', total=4*1024**2, reserve=512*1024)
    out.json('START.json', dict(event=EVENT, protocol_sha256=expected, sources=protocol['sources'],
        actual_private_model_inputs_declared=0, pid=os.getpid(), affinity=sorted(os.sched_getaffinity(0))))
    allowed = [ROOT/name for name in protocol['sources']]+[ROOT/'SYNTHETIC_PROTOCOL_FROZEN.json']
    counts, paths = install_scope(allowed, out.root)
    try:
        result = run()
        result.update(event=EVENT, sources=protocol['sources'], Python=sys.version, NumPy=np.__version__,
            CPU_before_result=time.process_time(), wall_before_result=time.monotonic()-wall,
            max_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        out.json('RESULT.json', result, terminal=True)
        out.json('OPEN_ACCOUNTING.json', dict(counts=counts.copy(), paths=paths.copy()), terminal=True)
        out.json('OUTPUT_MANIFEST.json', out.records.copy(), terminal=True)
    except BaseException as error:
        frames, trace = [], error.__traceback__
        while trace is not None and len(frames) < 64:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename, line=trace.tb_lineno,
                function=trace.tb_frame.f_code.co_name)); trace = trace.tb_next
        out.json('STOPPED.json', dict(complete=False, error_type=type(error).__name__,
            error=str(error)[:2000], frames=frames, CPU=time.process_time(), wall=time.monotonic()-wall), terminal=True)
        raise
    print(json.dumps(dict(event=EVENT, CPU_after_fsync=time.process_time(),
        wall_after_fsync=time.monotonic()-wall, output_bytes=out.size)), flush=True)
    if time.process_time() >= 8 or time.monotonic()-wall >= 15:
        raise ValueError('full postflush qualification resource acceptance')
    signal.alarm(0)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('one frozen qualification SHA required')
    main(sys.argv[1])
