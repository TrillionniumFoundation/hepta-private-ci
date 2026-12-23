"""One reviewed Belief49 projection event, retaining all failures and fallback."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time

ROOT = Path(__file__).resolve().parent
EVENT = 'wsp0b80-belief49-projection-once-v1'


def checked(name, identity):
    path = ROOT/name
    if Path(name).name != name or path.is_symlink() or path.stat().st_size != identity['bytes']:
        raise ValueError('regular exact root source/input '+name)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != identity['sha256']:
        raise ValueError('source/input SHA '+name)
    return raw


def main(expected):
    wall, out, program, source, arithmetic = time.monotonic(), None, None, None, None
    os.umask(0o077); sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU, (180, 181))
    resource.setrlimit(resource.RLIMIT_AS, (768*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        raise ValueError('nice15 required')
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
        if os.environ.get(key) != '1':
            raise ValueError('one-thread environment required before NumPy')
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
        if protocol['status'] != 'FROZEN_REVIEWED_ONCE' or protocol['event'] != EVENT or protocol['root'] != str(ROOT):
            raise ValueError('frozen exact event/root')
        for name, identity in protocol['sources'].items():
            checked(name, identity)
        qualification = json.loads(checked('SYNTHETIC_RESULT.json', protocol['synthetic_result']))
        if not qualification['complete'] or qualification['actual_model_inputs_opened'] != 0 or \
           qualification['sources'] != protocol['sources']:
            raise ValueError('completed isolated qualification and exact source axis')
        with (ROOT/'REAL_ONCE.lock').open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        sys.path.insert(0, str(ROOT))
        import numpy as np
        import numpy.linalg
        if sys.version_info[:2] == (3, 14):
            import _ast_unparse
        from event_io import Writer, install_scope
        from export_inputs import need, pin
        from belief_inputs import BeliefInputs
        from numeric_profile import profile
        from cached_program import CachedProgram
        from dyadic_exact import Dyadic
        from belief_pipeline import run
        out = Writer(ROOT/'real_once')
        out.json('START.json', dict(event=EVENT, protocol=pin(raw), sources=protocol['sources'],
            synthetic_result=protocol['synthetic_result'], qualified_baseline=protocol['qualified_baseline'],
            pid=os.getpid(), affinity=sorted(os.sched_getaffinity(0)),
            RLIMIT_CPU=resource.getrlimit(resource.RLIMIT_CPU), RLIMIT_AS=resource.getrlimit(resource.RLIMIT_AS)))
        ledger['stage'] = 'numeric_profile'
        observed = profile(np)
        out.json('NUMERIC_PROFILE.json', observed)
        need(observed == json.loads(checked('ORIGINAL_NUMERIC_PROFILE.json',
             protocol['sources']['ORIGINAL_NUMERIC_PROFILE.json'])), 'original numerical producer profile')
        ledger['stage'] = 'input_binding'
        checked('REFERENCE_BELIEF_BODY196.f64le', protocol['belief_reference_body'])
        baseline = protocol['qualified_baseline']
        source = BeliefInputs(protocol['export_root'], protocol['export_manifest'], protocol['export_result'],
            baseline['root'], baseline, ROOT/'REFERENCE_BELIEF_BODY196.f64le', protocol['belief_reference_body'], out)
        need(source.baseline.profile == observed, 'same numerical profile as completed original baseline')
        allowed = [ROOT/name for name in protocol['sources']]+[ROOT/'REAL_PROTOCOL_FROZEN.json',
            ROOT/'SYNTHETIC_RESULT.json', ROOT/'REFERENCE_BELIEF_BODY196.f64le']
        allowed += [source.own.root/name for name in source.own.manifest]+[source.own.root/'OUTPUT_MANIFEST.json']
        allowed += [source.baseline.root/name for name in baseline['required_files']]
        allowed += [source.baseline.root/'OUTPUT_MANIFEST.json']
        allowed += [source.baseline.root/f'baseline/development_{i:03d}/OUT4.f64le.gz' for i in range(177)]
        allowed += [out.root/f'intervals/development_{i:03d}.json.gz' for i in range(177)]
        pre_scope = dict(own_reads=source.own.reads, own_bytes=source.own.bytes,
                        baseline_reads=source.baseline.reads, baseline_bytes=source.baseline.bytes)
        open_counts, open_paths = install_scope(allowed, out.root)
        arithmetic = Dyadic(cpu_deadline=160, wall_deadline=wall+195)
        program = CachedProgram(checked('joint_deploy.original.py', protocol['sources']['joint_deploy.original.py']))
        result, code = run(source, program, protocol, out, budget, arithmetic, ledger)
        need(program.calls_started == program.calls_completed <= 230952, 'at most three complete actual candidate axes')
        result.update(actual_head_calls_started=program.calls_started, actual_head_calls_completed=program.calls_completed,
            own_input_reads=source.own.reads, own_input_bytes=source.own.bytes,
            baseline_input_reads=source.baseline.reads, baseline_input_bytes=source.baseline.bytes,
            pre_scope_reads=pre_scope, exact_arithmetic=arithmetic.summary(),
            CPU_before_result=time.process_time(), wall_before_result=time.monotonic()-wall,
            max_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        out.json('RESULT.json', result, terminal=True)
        out.json('OPEN_ACCOUNTING.json', dict(counts=open_counts.copy(), paths=open_paths.copy()), terminal=True)
        out.json('OUTPUT_MANIFEST.json', out.records.copy(), terminal=True)
    except BaseException as error:
        frames, trace = [], error.__traceback__
        while trace is not None and len(frames) < 64:
            frames.append(dict(file=trace.tb_frame.f_code.co_filename, line=trace.tb_lineno,
                function=trace.tb_frame.f_code.co_name)); trace = trace.tb_next
        failure = dict(event=EVENT, complete=False, stage=ledger['stage'], error_type=type(error).__name__,
            error=str(error)[:2000], frames=frames, CPU=time.process_time(), wall=time.monotonic()-wall,
            head_calls_started=0 if program is None else program.calls_started,
            head_calls_completed=0 if program is None else program.calls_completed,
            current_case=None if program is None else getattr(program, 'current_case', None),
            current_state=None if program is None else getattr(program, 'current_state', None),
            derivation_counts=None if source is None else source.derivation_counts)
        if out is not None:
            try:
                out.json('STOPPED.json', failure, terminal=True)
            except BaseException:
                pass
        print(json.dumps(failure, sort_keys=True), file=sys.stderr, flush=True)
        code = 1
    print(json.dumps(dict(event=EVENT, exit_code_requested=code, CPU_after_fsync=time.process_time(),
        wall_after_fsync=time.monotonic()-wall, output_bytes=None if out is None else out.size)), flush=True)
    if time.process_time() >= 180 or time.monotonic()-wall >= 220:
        raise ValueError('full postflush resource acceptance')
    signal.alarm(0)
    return code


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('one frozen protocol SHA required')
    raise SystemExit(main(sys.argv[1]))
