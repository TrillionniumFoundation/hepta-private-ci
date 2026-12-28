"""Root-only full saved reader; no producer, codec, CE, native or VJP call."""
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
import ascii94_contract as R
import ascii94_sources as sources


def main():
    entry = time.monotonic(); deadline = None; expired = False
    writer = checks = io = out = result = args = before = rbind = None
    error = None; secondary = []; archive = None
    def stop(*unused): os._exit(124)
    def close(at):
        nonlocal deadline
        if deadline is None: deadline = min(entry + R.READER_TOTAL, at + R.READER_CLOSE)
        signal.signal(signal.SIGALRM, stop); signal.signal(signal.SIGXCPU, stop)
        remaining = deadline - time.monotonic()
        if remaining <= 0: stop()
        signal.setitimer(signal.ITIMER_REAL, remaining)
    def timeout(*unused):
        nonlocal expired
        expired = True; close(time.monotonic())
        raise RuntimeError('Saved reader work expired; fixed absolute closing deadline armed')
    def work_guard():
        if time.monotonic() >= entry + R.READER_WORK: timeout()
    signal.signal(signal.SIGALRM, timeout); signal.signal(signal.SIGXCPU, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, entry + R.READER_WORK - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0)); resource.setrlimit(resource.RLIMIT_CPU, (7200, 7800))
    resource.setrlimit(resource.RLIMIT_AS, (R.ADDRESS_SPACE, R.ADDRESS_SPACE))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for n in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[n] = '1'
    try:
        p = argparse.ArgumentParser()
        for k in ('root', 'source-sha', 'binding', 'binding-sha', 'output'): p.add_argument('--' + k, required=True)
        args = p.parse_args(); root = Path(args.root).resolve(strict=True)
        if root / 'source/verify_ascii94_saved.py' != Path(__file__).resolve():
            raise ValueError('Exact new saved-reader entry')
        raw = sources.read(Path(args.binding))
        if sources.pin(raw)['sha256'] != args.binding_sha: raise ValueError('Whole reader binding SHA')
        binding = sources.parse(raw); rbind = sources.parse(sources.descriptor(binding['run_binding']))
        before = sources.configure(root, args.source_sha, rbind['parent_root'], rbind['projection_root'],
                                   rbind['projection_source_manifest_sha256'])
        import gh_io as io
        out = Path(args.output)
        if not out.is_absolute() or out.resolve() != out: raise ValueError('Canonical create-only reader output')
        io.directory(out, exclusive=True)
        writer = io.Writer(out, file_cap=128 << 20, count_cap=48, total_cap=256 << 20)
        writer.raw('READER_BINDING.original.json', raw); writer.json('REQUEST.json', vars(args))
        fs = os.statvfs(out); free = fs.f_bavail * fs.f_frsize
        writer.json('DISK_BEFORE.json', {'free_bytes': free, 'required_bytes': 1 << 30})
        if free < 1 << 30: raise ValueError('Full reader checks/metadata/archive reserve')
        from tl_saved_io import Checks
        from ascii94_saved_readback import readback
        checks = Checks(out / 'CHECKS.original.jsonl', work_guard)
        result = readback(root, args.source_sha, binding, writer, checks, before)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        work_end = time.monotonic(); usage = resource.getrusage(resource.RUSAGE_SELF); close(work_end)
        def guard():
            if time.monotonic() >= deadline: stop()
        if checks is not None: checks.guard = guard
        if writer is not None:
            if error is not None:
                guard()
                try: writer.json('FAILED_PREFIX.json', error)
                except BaseException as exc: secondary.append({'phase': 'failure', 'error': repr(exc)})
            if checks is not None:
                guard()
                try: checks.close(); writer.adopt('CHECKS.original.jsonl')
                except BaseException as exc: secondary.append({'phase': 'checks_close', 'error': repr(exc)})
            guard()
            try:
                after = sources.configure(root, args.source_sha, rbind['parent_root'], rbind['projection_root'],
                                          rbind['projection_source_manifest_sha256'])
                writer.json('SOURCE_AFTER.json', after)
                if after != before: raise ValueError('Full own/provider source changed during saved readback')
            except BaseException as exc: secondary.append({'phase': 'source_after', 'error': repr(exc)})
        passed = error is None and not expired and not secondary and result is not None
        summary = {'schema': 'ndu.ascii94.saved-reader-completion.v1', 'passed': passed,
            'source_manifest_sha256': None if args is None else args.source_sha,
            'error': error, 'preservation_errors': secondary, 'work_expired': expired,
            'checks': 0 if checks is None else checks.count,
            'work_wall_seconds': work_end - entry, 'closing_deadline_offset': deadline - entry,
            'user_cpu_seconds': usage.ru_utime, 'system_cpu_seconds': usage.ru_stime,
            'max_rss_kib': usage.ru_maxrss, 'scientific_reexecution': 0,
            'automatic_retry': False, 'on_hard_failure_only_prior_durable_prefix_guaranteed': True}
        if writer is not None:
            guard(); writer.json('RESULT.json', summary)
            guard()
            try:
                archive = io.make_archive(out, out.parent / (out.name + '.original.zip'),
                    file_cap=128 << 20, count_cap=48, total_cap=256 << 20, archive_cap=272 << 20)
            except BaseException as exc:
                secondary.append({'phase': 'archive', 'error': repr(exc)}); passed = False
        guard()
        receipt = dict(summary, passed=bool(passed and archive and not secondary),
                       archive=archive, wall_seconds=time.monotonic() - entry,
                       closing_seconds=time.monotonic() - work_end)
        if writer is not None:
            io.write_file(out.parent / (out.name + '.RECEIPT.json'), io.json_bytes(receipt), 64 << 20)
        guard(); print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
        guard(); os._exit(0 if receipt['passed'] else 1)


if __name__ == '__main__': main()
