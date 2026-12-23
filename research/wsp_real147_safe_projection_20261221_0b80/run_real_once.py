"""One actual development177 safe projection event; no production adoption."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time

ROOT = Path(__file__).resolve().parent


def checked_file(name, identity):
    path = ROOT/name
    if Path(name).name != name or path.is_symlink() or path.stat().st_size != identity['bytes']:
        raise ValueError('regular exact source/input file: '+name)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != identity['sha256']:
        raise ValueError('exact file SHA: '+name)
    return data


def main(expected):
    wall, out, program, source, arithmetic = time.monotonic(), None, None, None, None
    os.umask(0o077)
    sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU, (180, 181))
    resource.setrlimit(resource.RLIMIT_AS, (768*1024**2, 768*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        raise ValueError('nice15 required')
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
        if os.environ.get(key) != '1':
            raise ValueError('single-thread environment required before NumPy import')
    signal.alarm(220)

    def budget():
        if time.process_time() >= 170 or time.monotonic()-wall >= 205:
            raise ValueError('complete-event finalization reserve')

    code, ledger = 1, dict(stage='bootstrap')
    try:
        raw = (ROOT/'REAL_PROTOCOL_FROZEN.json').read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('frozen real protocol SHA')
        protocol = json.loads(raw)
        if protocol['status'] != 'FROZEN_REVIEWED_ONCE':
            raise ValueError('reviewed frozen protocol required')
        for name, identity in protocol['sources'].items():
            checked_file(name, identity)
        qualification_raw = checked_file('SYNTHETIC_RESULT.json', protocol['synthetic_result'])
        qualification = json.loads(qualification_raw)
        if not qualification['complete'] or qualification['actual_model_inputs_opened'] != 0:
            raise ValueError('completed isolated synthetic qualification')
        for name, identity in qualification['sources'].items():
            if name in protocol['sources'] and protocol['sources'][name] != identity:
                raise ValueError('source changed after synthetic qualification: '+name)
        with (ROOT/'REAL_ONCE.lock').open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        sys.path.insert(0, str(ROOT))
        import numpy as np
        import numpy.linalg
        from event_io import Writer, install_scope
        from export_inputs import ExportInputs, need, pin
        from numeric_profile import profile
        from cached_program import CachedProgram
        from dyadic_exact import Dyadic
        from real_pipeline import run
        out = Writer(ROOT/'real_once')
        out.json('START.json', dict(event=protocol['event'], protocol=pin(raw),
            sources=protocol['sources'], synthetic_result=protocol['synthetic_result'],
            pid=os.getpid(), affinity=sorted(os.sched_getaffinity(0)),
            RLIMIT_CPU=resource.getrlimit(resource.RLIMIT_CPU), RLIMIT_AS=resource.getrlimit(resource.RLIMIT_AS)))
        ledger['stage'] = 'numeric_profile'
        observed = profile(np)
        out.json('NUMERIC_PROFILE.json', observed)
        need(observed == json.loads(checked_file('ORIGINAL_NUMERIC_PROFILE.json',
             protocol['sources']['ORIGINAL_NUMERIC_PROFILE.json'])), 'original numeric producer profile exact match')
        ledger['stage'] = 'input_binding'
        source = ExportInputs(protocol['export_root'], protocol['export_manifest'], protocol['export_result'])
        allowed = [ROOT/name for name in protocol['sources']]+[ROOT/'REAL_PROTOCOL_FROZEN.json', ROOT/'SYNTHETIC_RESULT.json']
        allowed += [source.root/name for name in source.manifest]+[source.root/'OUTPUT_MANIFEST.json']
        pre_scope_reads = dict(reads=source.reads, bytes=source.bytes)
        open_counts, open_paths = install_scope(allowed, out.root)
        arithmetic = Dyadic(cpu_deadline=160, wall_deadline=wall+195)
        program = CachedProgram(checked_file('joint_deploy.original.py', protocol['sources']['joint_deploy.original.py']))
        result, code = run(source, program, protocol, out, budget, arithmetic, ledger)
        result.update(actual_head_calls_started=program.calls_started, actual_head_calls_completed=program.calls_completed,
                      input_reads=source.reads, input_bytes_read=source.bytes, pre_scope_input_reads=pre_scope_reads,
                      exact_arithmetic=arithmetic.summary(), CPU_before_result=time.process_time(),
                      wall_before_result=time.monotonic()-wall, max_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        out.json('RESULT.json', result, terminal=True)
        out.json('OPEN_ACCOUNTING.json', dict(counts=open_counts.copy(), paths=open_paths.copy()), terminal=True)
        out.json('OUTPUT_MANIFEST.json', out.records.copy(), terminal=True)
    except BaseException as error:
        frames, trace = [], error.__traceback__
        while trace is not None and len(frames) < 64:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename, line=trace.tb_lineno,
                               function=trace.tb_frame.f_code.co_name)); trace = trace.tb_next
        failure = dict(event='wsp0b80-real147-projection-once-v1', complete=False, stage=ledger['stage'],
            error_type=type(error).__name__, error=str(error)[:2000], frames=frames,
            CPU=time.process_time(), wall=time.monotonic()-wall,
            head_calls_started=0 if program is None else program.calls_started,
            head_calls_completed=0 if program is None else program.calls_completed,
            current_case=None if program is None else getattr(program, 'current_case', None),
            current_state=None if program is None else getattr(program, 'current_state', None))
        if out is not None:
            try:
                out.json('STOPPED.json', failure, terminal=True)
            except BaseException:
                pass
        print(json.dumps(failure, sort_keys=True), file=sys.stderr, flush=True)
        code = 1
    print(json.dumps(dict(event='wsp0b80-real147-projection-once-v1', exit_code_requested=code,
        CPU_after_fsync=time.process_time(), wall_after_fsync=time.monotonic()-wall,
        output_bytes=None if out is None else out.size)), flush=True)
    if time.process_time() >= 180 or time.monotonic()-wall >= 220:
        raise ValueError('full postflush event resource acceptance')
    signal.alarm(0)
    return code


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('one real frozen protocol SHA required')
    raise SystemExit(main(sys.argv[1]))
