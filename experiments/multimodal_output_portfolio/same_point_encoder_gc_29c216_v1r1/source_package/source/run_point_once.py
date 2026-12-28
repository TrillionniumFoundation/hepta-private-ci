"""Root-only one fresh-F N2 point, unchanged original math, absolute close-first deadline."""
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
import eg_contract as R
import eg_sources as sources


def main():
    entry = time.monotonic(); deadline = None; expired = False; clients = []
    def hard_exit(*unused):
        for client in clients:
            p = getattr(client, 'process', None)
            if p is not None and p.poll() is None:
                try: os.kill(p.pid, signal.SIGKILL)
                except OSError: pass
        os._exit(124)
    def close(at):
        nonlocal deadline
        if deadline is None: deadline = min(entry + R.TOTAL_WALL, at + R.CLOSE_WALL)
        signal.signal(signal.SIGALRM, hard_exit); signal.signal(signal.SIGXCPU, hard_exit)
        remaining = deadline - time.monotonic()
        if remaining <= 0: hard_exit()
        signal.setitimer(signal.ITIMER_REAL, remaining)
        return deadline
    def timeout(*unused):
        nonlocal expired
        expired = True; close(time.monotonic())
        raise RuntimeError('New point work expired; immutable absolute closing timer already armed')
    signal.signal(signal.SIGALRM, timeout); signal.signal(signal.SIGXCPU, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, entry + R.MATH_WALL - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0)); resource.setrlimit(resource.RLIMIT_CPU, R.CPU)
    resource.setrlimit(resource.RLIMIT_AS, (R.ADDRESS_SPACE, R.ADDRESS_SPACE))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for n in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[n] = '1'
    output = writer = store = io = result = before = args = binding = None
    error = None; secondary = []; closed = archive = None
    try:
        p = argparse.ArgumentParser()
        for n in ('root', 'source-sha', 'binding', 'binding-sha', 'output'): p.add_argument('--' + n, required=True)
        args = p.parse_args(); root = Path(args.root).resolve(strict=True)
        if root / 'source/run_point_once.py' != Path(__file__).resolve():
            raise ValueError('This exact independently frozen caller entry')
        raw = sources.read(Path(args.binding), cap=R.META_CAP)
        if sources.pin(raw)['sha256'] != args.binding_sha: raise ValueError('Whole actual input binding')
        binding = sources.parse(raw)
        before = sources.configure(root, args.source_sha, binding['projection_root'],
                                   binding['projection_source_manifest_sha256'])
        import gh_io as io
        output = Path(args.output)
        if not output.is_absolute() or output.resolve() != output: raise ValueError('Canonical unique output')
        io.directory(output, exclusive=True); run = io.directory(output / 'run')
        writer = io.Writer(run, file_cap=64 << 20, count_cap=128, total_cap=128 << 20)
        def emit(name, body):
            writer.raw(name, body)
            return {'path': str(run / name), **io.pin(body)}
        emit('BINDING.original.json', raw); writer.json('REQUEST.json', vars(args)); writer.json('SOURCE_BEFORE.json', before)
        fs = os.statvfs(output); free = fs.f_bavail * fs.f_frsize
        writer.json('DISK_BEFORE.json', {'free_bytes': free, 'required_bytes': R.FREE_DISK})
        if free < R.FREE_DISK: raise ValueError('Full fixed original evidence/archive disk gate')
        from eg_admission import admit
        writer.json('ADMISSION.json', admit(binding, args.source_sha, output, emit))
        from gh_retention import Store
        from eg_load import run as execute
        store = Store(run / 'evidence', run_identity=sources.pin(raw)['sha256'],
                      absolute_math_deadline=entry + R.MATH_WALL)
        result = execute(root, args.source_sha, binding, store, clients, emit)
        writer.json('RESULT.json', result)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        math_end = time.monotonic(); math_usage = resource.getrusage(resource.RUSAGE_SELF)
        end = close(math_end)
        def guard():
            if time.monotonic() >= end: hard_exit()
        if store is not None: store.deadline = end
        if writer is not None and error is not None:
            guard()
            try: writer.json('FAILED_PREFIX.json', error)
            except BaseException as exc: secondary.append({'phase': 'failure', 'error': repr(exc)})
        for client in clients:
            if not client.closed:
                guard()
                try: client.abort()
                except BaseException as exc: secondary.append({'phase': 'native_abort', 'error': repr(exc)})
        if store is not None:
            guard()
            try: closed = store.close(); guard(); writer.json('RETENTION_CLOSE.json', closed)
            except BaseException as exc:
                secondary.append({'phase': 'close', 'error': repr(exc)}); guard()
                try: store.preserve_incomplete_index(exc)
                except BaseException as later: secondary.append({'phase': 'incomplete_index', 'error': repr(later)})
        if writer is not None:
            guard()
            try:
                after = sources.inventory(root, args.source_sha)
                from ep_bootstrap import source_after
                projection_after = source_after(Path(binding['projection_root']).resolve(),
                                                binding['projection_source_manifest_sha256'])
                writer.json('SOURCE_AFTER.json', {'own': after, 'projection': projection_after})
                if before['own'] != after: raise ValueError('Own complete source changed')
            except BaseException as exc: secondary.append({'phase': 'source_after', 'error': repr(exc)})
        native_ok = (len(clients) == 1 and clients[0].closed and not clients[0].failed
                     and clients[0].sequence == 18 and len(clients[0].contexts) == 8)
        passed = (error is None and not expired and not secondary and result is not None
                  and result.get('passed') is True and closed is not None
                  and closed['full_readback']['passed'] is True and not store.failed and native_ok)
        if writer is not None:
            guard()
            writer.json('PROCESS.json', {'profile': R.PROFILE, 'passed_before_archive': passed,
                'error': error, 'preservation_errors': secondary, 'work_expired': expired,
                'math_wall_seconds': math_end - entry, 'closing_deadline_offset': end - entry,
                'math_user_cpu_seconds': math_usage.ru_utime, 'math_system_cpu_seconds': math_usage.ru_stime,
                'max_rss_kib': math_usage.ru_maxrss, 'native_complete': native_ok,
                'scope': R.SEMANTICS, 'outer_F_and_R_computation_not_performed_here': True})
            guard()
            try:
                import gh_contract as old
                archive = io.make_archive(output / 'run', output / 'ORIGINALS.zip',
                    file_cap=old.FILE_CAP, count_cap=old.MAX_FILES + 768,
                    total_cap=old.EVIDENCE_CAP + old.RUN_META_CAP, archive_cap=old.ARCHIVE_CAP)
                guard(); io.write_file(output / 'ARCHIVE_REPORT.json', io.json_bytes(archive), old.ARCHIVE_REPORT_CAP)
            except BaseException as exc:
                secondary.append({'phase': 'archive', 'error': repr(exc)}); passed = False
        guard()
        receipt = {'schema': 'ndu.encoder-GC.receipt.v1', 'passed': bool(passed and archive and not secondary),
            'error': error, 'preservation_errors': secondary, 'archive': None if archive is None else
                {k: archive[k] for k in ('path', 'bytes', 'sha256', 'member_count', 'passed')},
            'wall_seconds': time.monotonic() - entry, 'closing_seconds': time.monotonic() - math_end,
            'deadline_retains_only_prior_durable_prefix': True, 'automatic_retry': False,
            'model_updates': 0, 'new_holdout_or_full_hard_generator_gradient_claim': False}
        if writer is not None:
            io.write_file(output / 'RECEIPT.json', io.json_bytes(receipt), 2 << 20)
        guard(); print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
        guard(); os._exit(0 if receipt['passed'] else 1)


if __name__ == '__main__': main()
