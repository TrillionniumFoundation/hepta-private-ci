"""One bounded source-pinned synthetic qualification; no real export is opened."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time

ROOT = Path(__file__).resolve().parent


def main(expected):
    wall = time.monotonic()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    resource.setrlimit(resource.RLIMIT_AS, (512*1024**2, 512*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
        if os.environ.get(key) != '1':
            raise ValueError('single-thread environment required before NumPy import')
    signal.alarm(20)
    protocol_raw = (ROOT/'SYNTHETIC_PROTOCOL_FROZEN.json').read_bytes()
    if hashlib.sha256(protocol_raw).hexdigest() != expected:
        raise ValueError('frozen synthetic protocol SHA')
    protocol = json.loads(protocol_raw)
    for name, identity in protocol['sources'].items():
        data = (ROOT/name).read_bytes()
        if len(data) != identity['bytes'] or hashlib.sha256(data).hexdigest() != identity['sha256']:
            raise ValueError('synthetic source identity: '+name)
    with (ROOT/'SYNTHETIC_ONCE.lock').open('xb') as stream:
        stream.write(protocol_raw); stream.flush(); os.fsync(stream.fileno())
    sys.path.insert(0, str(ROOT))
    from event_io import Writer, install_scope
    import numpy as np
    import numpy.linalg
    from synthetic_checks import run
    out = Writer(ROOT/'synthetic_once', total=4*1024**2, reserve=65536)
    open_counts, opens = install_scope([ROOT/name for name in protocol['sources']], out.root)
    out.json('START.json', dict(event=protocol['event'], protocol_sha256=expected,
                               sources=protocol['sources'], python=sys.version, numpy=np.__version__))
    code = 1
    try:
        result = run((ROOT/'joint_deploy.original.py').read_bytes())
        result.update(event=protocol['event'], protocol_sha256=expected,
                      sources=protocol['sources'], python=sys.version, numpy=np.__version__,
                      CPU_before_result=time.process_time(), wall_before_result=time.monotonic()-wall)
        out.json('RESULT.json', result)
        out.json('OPEN_ACCOUNTING.json', dict(counts=open_counts.copy(), paths=opens.copy()))
        out.json('OUTPUT_MANIFEST.json', out.records.copy(), terminal=True)
        code = 0
    except BaseException as error:
        frames, trace = [], error.__traceback__
        while trace is not None and len(frames) < 32:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename, line=trace.tb_lineno,
                               function=trace.tb_frame.f_code.co_name)); trace = trace.tb_next
        out.json('STOPPED.json', dict(event=protocol['event'], complete=False,
                  error_type=type(error).__name__, error=str(error)[:2000], frames=frames,
                  CPU=time.process_time(), wall=time.monotonic()-wall), terminal=True)
    print(json.dumps(dict(event=protocol['event'], exit_code_requested=code,
                          CPU_after_fsync=time.process_time(), wall_after_fsync=time.monotonic()-wall,
                          output_bytes=out.size)), flush=True)
    if time.process_time() >= 15 or time.monotonic()-wall >= 20:
        raise ValueError('synthetic full postflush event budget')
    signal.alarm(0)
    return code


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('one frozen synthetic protocol SHA required')
    raise SystemExit(main(sys.argv[1]))
