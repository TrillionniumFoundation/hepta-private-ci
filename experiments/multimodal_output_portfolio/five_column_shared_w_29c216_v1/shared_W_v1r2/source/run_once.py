"""One root-authorized stage; no child stage dispatch or automatic adoption."""
from pathlib import Path
import argparse
import json
import os
import resource
import signal
import sys
import time
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sw_contract as R
import sw_sources as sources


def main():
    entry = time.monotonic()
    p = argparse.ArgumentParser()
    for name in ('root', 'source-sha', 'binding', 'binding-sha', 'output'):
        p.add_argument('--' + name, required=True)
    p.add_argument('--stage', choices=R.STAGES, required=True)
    args = p.parse_args(); limits = R.resources(args.stage)
    end = None; expired = False; clients = []
    def hard_exit(*unused):
        for c in clients:
            proc = getattr(c, 'process', None)
            if proc is not None and proc.poll() is None:
                try: os.kill(proc.pid, signal.SIGKILL)
                except OSError: pass
        os._exit(124)
    def close(at):
        nonlocal end
        if end is None: end = min(entry + limits['absolute_wall'], at + limits['closing_wall'])
        signal.signal(signal.SIGALRM, hard_exit); signal.signal(signal.SIGXCPU, hard_exit)
        remaining = end - time.monotonic()
        if remaining <= 0: hard_exit()
        signal.setitimer(signal.ITIMER_REAL, remaining)
        return end
    def timeout(*unused):
        nonlocal expired
        expired = True; close(time.monotonic())
        raise RuntimeError('Work deadline; uncatchable absolute closing timer already armed')
    signal.signal(signal.SIGALRM, timeout); signal.signal(signal.SIGXCPU, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, entry + limits['work_wall'] - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, tuple(limits['cpu_soft_hard']))
    resource.setrlimit(resource.RLIMIT_AS, (limits['address_space'], limits['address_space']))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[name] = '1'
    output = writer = store = io = result = before = binding = root = None
    primary = None; preservation = []; closed = archive = None
    try:
        root = Path(args.root).resolve(strict=True)
        if root / 'source/run_once.py' != Path(__file__).resolve():
            raise ValueError('The new immutable entry and package root')
        # Read only the small binding before loading admitted inherited modules.
        sys.path.insert(0, str(root / 'dependencies/same_point/source'))
        from eg_sources import read, parse
        raw = read(Path(args.binding), cap=R.META_CAP)
        if sources.pin(raw)['sha256'] != args.binding_sha: raise ValueError('Complete binding bytes')
        binding = parse(raw)
        before = sources.configure(root, args.source_sha, binding['provider_root'])
        import gh_io as io
        output = Path(args.output)
        if not output.is_absolute() or output.resolve() != output: raise ValueError('Canonical new output')
        io.directory(output, exclusive=True); run = io.directory(output / 'run')
        writer = io.Writer(run, file_cap=64 << 20, count_cap=128, total_cap=128 << 20)
        def emit(name, body):
            writer.raw(name, body)
            return {'path': str(run / name), **io.pin(body)}
        emit('BINDING.original.json', raw)
        writer.json('REQUEST.json', vars(args)); writer.json('SOURCE_BEFORE.json', before)
        fs = os.statvfs(output); free = fs.f_bavail * fs.f_frsize
        writer.json('DISK_BEFORE.json', {'free_bytes': free, 'required_bytes': R.FREE_DISK})
        if free < R.FREE_DISK: raise ValueError('Complete inherited evidence/archive disk budget')
        from gh_retention import Store
        from gh_capture import Capture
        from sw_admission import admit
        import sw_baseline
        store = Store(run / 'evidence', run_identity=sources.pin(raw)['sha256'],
                      absolute_math_deadline=entry + limits['work_wall'])
        capture = Capture(store)
        writer.json('ADMISSION.json', admit(binding, args.stage, args.source_sha,
                                          output, retain=capture.snapshot))
        baseline = sw_baseline.load(binding['baseline'], retain=capture.snapshot, check=capture.gate)
        if args.stage == 'project':
            from sw_project import run as calculate
            result = calculate(binding, baseline, source_sha=args.source_sha, capture=capture, emit=emit)
        else:
            from sw_load import run as calculate
            result = calculate(root, binding, baseline, source_sha=args.source_sha,
                               capture=capture, clients=clients)
        writer.json('RESULT.json', result)
    except BaseException as exc:
        primary = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        math_end = time.monotonic(); usage = resource.getrusage(resource.RUSAGE_SELF)
        deadline = close(math_end)
        def guard():
            if time.monotonic() >= deadline: hard_exit()
        if store is not None: store.deadline = deadline
        if writer is not None and primary is not None:
            guard()
            try: writer.json('FAILED_PREFIX.json', primary)
            except BaseException as exc: preservation.append({'phase': 'primary', 'error': repr(exc)})
        for c in clients:
            if not c.closed:
                guard()
                try: c.abort()
                except BaseException as exc: preservation.append({'phase': 'native_abort', 'error': repr(exc)})
        if store is not None:
            guard()
            try: closed = store.close(); guard(); writer.json('RETENTION_CLOSE.json', closed)
            except BaseException as exc:
                preservation.append({'phase': 'retention_close', 'error': repr(exc)}); guard()
                try: store.preserve_incomplete_index(exc)
                except BaseException as later: preservation.append({'phase': 'incomplete_index', 'error': repr(later)})
        if writer is not None:
            guard()
            try:
                after = sources.inventory(root, args.source_sha)
                from ep_bootstrap import source_after
                provider = source_after(Path(binding['provider_root']).resolve(), R.PROVIDER_SOURCE)
                writer.json('SOURCE_AFTER.json', {'own': after, 'provider': provider})
                if before['own'] != after: raise ValueError('New complete source changed')
            except BaseException as exc: preservation.append({'phase': 'source_after', 'error': repr(exc)})
        native_ok = (not clients if args.stage == 'project' else len(clients) == 1 and
            clients[0].closed and not clients[0].failed and clients[0].sequence == 10 and len(clients[0].contexts) == 8)
        passed = (primary is None and not expired and not preservation and result is not None
                  and result.get('passed') is True and closed is not None
                  and closed['full_readback']['passed'] is True and not store.failed and native_ok)
        if writer is not None:
            guard()
            writer.json('PROCESS.json', {'profile': R.PROFILE, 'stage': args.stage,
                'passed_before_archive': passed, 'error': primary, 'preservation_errors': preservation,
                'math_wall_seconds': math_end - entry, 'closing_deadline_offset': deadline - entry,
                'user_cpu_seconds': usage.ru_utime, 'system_cpu_seconds': usage.ru_stime,
                'max_rss_kib': usage.ru_maxrss, 'work_expired': expired, 'native_complete': native_ok,
                'new_foundation_calls': 0, 'external_model_adoption': False})
            guard()
            try:
                import gh_contract as inherited
                archive = io.make_archive(output / 'run', output / 'ORIGINALS.zip',
                    file_cap=inherited.FILE_CAP, count_cap=inherited.MAX_FILES + 768,
                    total_cap=inherited.EVIDENCE_CAP + inherited.RUN_META_CAP,
                    archive_cap=inherited.ARCHIVE_CAP)
                guard(); io.write_file(output / 'ARCHIVE_REPORT.json', io.json_bytes(archive), inherited.ARCHIVE_REPORT_CAP)
            except BaseException as exc:
                preservation.append({'phase': 'archive', 'error': repr(exc)}); passed = False
        guard()
        receipt = {'schema': 'ndu.shared-W.stage-receipt.v1', 'stage': args.stage,
            'passed': bool(passed and archive and not preservation), 'error': primary,
            'preservation_errors': preservation, 'archive': None if archive is None else
                {k: archive[k] for k in ('path', 'bytes', 'sha256', 'member_count', 'passed')},
            'elapsed_seconds': time.monotonic() - entry, 'automatic_retry': False,
            'deadline_failure_preserves_only_existing_durable_prefix': True,
            'old_profiles_modified': False, 'external_adoption': False}
        if writer is not None:
            io.write_file(output / 'RECEIPT.json', io.json_bytes(receipt), 2 << 20)
        guard(); print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
        guard(); os._exit(0 if receipt['passed'] else 1)


if __name__ == '__main__': main()
