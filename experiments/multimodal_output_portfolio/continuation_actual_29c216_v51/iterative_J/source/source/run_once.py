"""One root-authorized bounded iterative normal, with no retries or adoption."""
from pathlib import Path
import argparse
import os
import resource
import sys
import time
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import iw_contract as R
from iw_budget import Budget, Storage


def main():
    budget = Budget(); storage = Storage()
    parser = argparse.ArgumentParser()
    for key in ('root', 'source-sha', 'binding', 'binding-sha', 'output'):
        parser.add_argument('--' + key, required=True)
    args = parser.parse_args()
    writer = output = io = binding = root = before = result = archive = None
    scopes = []; primary = None; preservation = []
    try:
        root = Path(args.root).resolve(strict=True)
        if (root / 'source/run_once.py' != Path(__file__).resolve()
                or root != Path(R.ROOT) / 'source_package'):
            raise ValueError('The complete immutable new source entry')
        sys.path.insert(0, str(root / 'dependencies/accepted_parent/dependencies/same_point/source'))
        from eg_sources import read, parse, pin
        raw = read(Path(args.binding), cap=R.META_CAP)
        if pin(raw)['sha256'] != args.binding_sha: raise ValueError('Full root binding original')
        binding = parse(raw)
        import iw_sources
        before = iw_sources.configure(root, args.source_sha, binding['provider_root'], binding['replay_provider_root'])
        import gh_io as io
        output = Path(args.output)
        if (not output.is_absolute() or output.resolve() != output
                or output != Path(R.ROOT) / 'first_iterative_v1'):
            raise ValueError('Canonical create-only output root')
        io.directory(output, exclusive=True); run = io.directory(output / 'run')
        writer = io.Writer(run, file_cap=64 << 20, count_cap=512, total_cap=R.RUN_METADATA)
        writer.raw('BINDING.original.json', raw)
        writer.json('REQUEST.json', vars(args)); writer.json('SOURCE_BEFORE.json', before)
        fs = os.statvfs(output); free = fs.f_bavail * fs.f_frsize
        writer.json('DISK_BEFORE.json', {'free_bytes': free, 'required_free_bytes': R.FREE_DISK})
        if free < R.FREE_DISK: raise ValueError('Complete aggregate evidence/archive disk reserve')
        from iw_experiment import run as experiment
        result = experiment(root, binding, args.source_sha, budget=budget, storage=storage, writer=writer, scopes=scopes)
    except BaseException as exc:
        primary = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        work_end = time.monotonic(); end = budget.closing()
        for scope in scopes: scope.deadline = end
        if writer is not None and primary is not None:
            budget.guard()
            try: writer.json('FAILED_PREFIX.json', primary)
            except BaseException as exc: preservation.append({'phase': 'primary', 'error': repr(exc)})
        for client in budget.clients:
            if not client.closed:
                budget.guard()
                try: client.abort()
                except BaseException as exc: preservation.append({'phase': 'native_abort', 'error': repr(exc)})
        for number, scope in enumerate(scopes):
            if scope.closed: continue
            budget.guard()
            try:
                closed = scope.close()
                if writer is not None: writer.json('closing/%02d.RETENTION_CLOSE.json' % number, closed)
            except BaseException as exc:
                preservation.append({'phase': 'scope_close', 'scope': number, 'error': repr(exc)})
                budget.guard()
                try: scope.preserve_incomplete_index(exc)
                except BaseException as later:
                    preservation.append({'phase': 'incomplete_index', 'scope': number, 'error': repr(later)})
        if writer is not None and before is not None:
            budget.guard()
            try:
                import iw_sources
                after = iw_sources.after(root, args.source_sha, binding)
                writer.json('SOURCE_AFTER.json', after)
                if (before['own'] != after['own']
                        or before['inherited']['replay_provider']['actual_inventory'] != after['replay']):
                    raise ValueError('Complete own and replay source identities unchanged')
            except BaseException as exc: preservation.append({'phase': 'source_after', 'error': repr(exc)})
        native_ok = all(c.closed and not c.failed for c in budget.clients)
        passed = (primary is None and not budget.expired and not preservation and result is not None
                  and result.get('passed') is True and bool(scopes)
                  and all(s.closed and not s.failed for s in scopes) and native_ok)
        if writer is not None:
            budget.guard()
            usage = resource.getrusage(resource.RUSAGE_SELF); child = resource.getrusage(resource.RUSAGE_CHILDREN)
            try:
                writer.json('PROCESS.json', {'profile': R.PROFILE, 'passed_before_archive': passed,
                    'error': primary, 'preservation_errors': preservation, 'work_expired': budget.expired,
                    'work_wall_seconds': work_end - budget.start, 'absolute_closing_offset': end - budget.start,
                    'user_cpu_seconds': usage.ru_utime, 'system_cpu_seconds': usage.ru_stime,
                    'children_user_cpu_seconds': child.ru_utime, 'children_system_cpu_seconds': child.ru_stime,
                    'max_rss_kib': usage.ru_maxrss, 'storage': storage.record(), 'native_complete': native_ok,
                    'native_sessions': tuple({'commands': c.sequence, 'contexts': len(c.contexts),
                        'closed': c.closed, 'failed': c.failed} for c in budget.clients),
                    'new_foundation_calls': 0, 'external_adoption': False})
                budget.guard()
                archive = io.make_archive(output / 'run', output / 'ORIGINALS.zip', file_cap=64 << 20,
                    count_cap=R.MAX_FILES + 512, total_cap=R.EVIDENCE + R.RUN_METADATA, archive_cap=R.ARCHIVE)
                budget.guard()
                io.write_file(output / 'ARCHIVE_REPORT.json', io.json_bytes(archive), 128 << 20)
            except BaseException as exc:
                preservation.append({'phase': 'process_or_archive', 'error': repr(exc)}); passed = False
        budget.guard()
        receipt = {'schema': 'ndu.iterative-shared-W.receipt.v1',
            'passed': bool(passed and archive and not preservation), 'error': primary,
            'preservation_errors': preservation, 'archive': None if archive is None else
                {k: archive[k] for k in ('path', 'bytes', 'sha256', 'member_count', 'passed')},
            'elapsed_seconds': time.monotonic() - budget.start,
            'deadline_preserves_only_existing_durable_prefix': True, 'automatic_retry': False,
            'old_profiles_modified': False, 'external_adoption': False}
        if writer is not None:
            io.write_file(output / 'RECEIPT.json', io.json_bytes(receipt), 2 << 20)
        budget.guard()
        print(__import__('json').dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
        budget.guard(); os._exit(0 if receipt['passed'] else 1)


if __name__ == '__main__': main()
