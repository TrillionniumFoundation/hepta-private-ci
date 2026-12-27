"""Bounded, independently authorized read-only B checkpoint exporter.

This entrypoint is source-only at delivery. It does not START another job,
open target source files, call a generator, or approve a prospective run.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]


def raw(path, cap, expected=None):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    try:
        before = os.fstat(fd)
        import stat
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= cap:
            raise ValueError('Bounded single-link regular original')
        data = b''
        while len(data) < before.st_size:
            part = os.read(fd, min(1 << 20, before.st_size-len(data)))
            if not part: raise OSError('Unexpected EOF')
            data += part
        after = os.fstat(fd)
        attrs = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink')
        if any(getattr(before, k) != getattr(after, k) for k in attrs) or os.read(fd, 1):
            raise ValueError('Original changed during complete read')
        if expected is not None and hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Actual complete SHA256 differs')
        return data
    finally:
        os.close(fd)


def source_manifest(root, name, expected):
    value = json.loads(raw(Path(root)/name, 1 << 20, expected)); files = value['files']
    if type(files) is not dict or not files or len(files) > 200:
        raise ValueError('Finite explicit source member set')
    for name, pin in files.items():
        rel = Path(name)
        if rel.is_absolute() or '..' in rel.parts or '\\' in name:
            raise ValueError('Relative source member')
        data = raw(Path(root)/name, 2 << 20, pin['sha256'])
        if len(data) != pin['bytes']: raise ValueError('Full member byte count')
    return files


def main():
    parser = argparse.ArgumentParser()
    for name in ('original-source', 'original-execution', 'output', 'binding', 'publication'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('source-manifest', 'binding-sha256', 'publication-sha256', 'published-commit'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args(); start = time.monotonic()
    if any(not p.is_absolute() or p.is_symlink() for p in
           (args.original_source, args.original_execution, args.output, args.binding, args.publication)):
        raise ValueError('Exact absolute owned paths')
    files = source_manifest(ROOT, 'SOURCE_MANIFEST.json', args.source_manifest)
    original_files = source_manifest(args.original_source, 'SOURCE_MANIFEST.json',
        '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0')
    original_executor = source_manifest(args.original_execution, 'EXECUTOR_MANIFEST.json',
        'fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b')
    publication_raw = raw(args.publication, 131072, args.publication_sha256)
    binding_raw = raw(args.binding, 1 << 20, args.binding_sha256)
    publication, binding = json.loads(publication_raw), json.loads(binding_raw)
    if (publication['schema'] != 'ndu.modal4.prospective-checkpoint.publication.v2'
            or publication['commit'] != args.published_commit
            or publication['source_manifest_sha256'] != args.source_manifest
            or publication['binding_sha256'] != args.binding_sha256
            or publication['authorize_once'] != 'first_checkpoint_export_v2'
            or publication['source_full_readback_passed'] is not True
            or publication['original_B_normal_and_archives_verified'] is not True
            or publication['reserved_media_embedding_target_access_authorized'] is not False):
        raise ValueError('Only this actual reviewed read-only export, not scientific execution')
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (600, 660))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    def timeout(signum, frame):
        raise TimeoutError('Fixed900-second read-only exporter limit')
    signal.signal(signal.SIGALRM, timeout); signal.alarm(900)
    args.output.mkdir(parents=False, exist_ok=False)
    sys.path[:0] = [str(ROOT/'source')] + [str(args.original_source/p) for p in ('runner', 'research', 'core', 'vendor')]
    from actor72_io import save, write, record
    from mm4_environment import before, after, imported_source_files
    from mm4_archive import preserve
    error = None; env = None; passed = False; archive = None
    try:
        write(args.output/'PUBLICATION.original.json', publication_raw)
        write(args.output/'BINDING.original.json', binding_raw)
        env = before(args.original_source, args.output)
        from pe_checkpoint import admit_B, export
        live, admission = admit_B(binding, source=args.original_source, execution=args.original_execution,
            output=args.output/'admission')
        exported = export(live, admission, binding, output=args.output)
        save(args.output/'EXPORT_RESULT.json', {'schema': 'ndu.modal4.prospective-checkpoint-export.v2',
            'passed': True, 'model_freeze': exported, 'new_model_native_solver_targets': 0,
            'actual_B_job': binding['stage_B']['job_id'], 'same_B_selected_menu': True,
            'reserved_public_or_private_data_accesses': 0, 'automatic_scientific_followup': False})
        after(env, args.output)
        save(args.output/'IMPORTED_PRIOR_SOURCE.json', imported_source_files(args.original_source, original_files))
        if (source_manifest(ROOT, 'SOURCE_MANIFEST.json', args.source_manifest) != files
                or source_manifest(args.original_source, 'SOURCE_MANIFEST.json',
                    '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0') != original_files
                or source_manifest(args.original_execution, 'EXECUTOR_MANIFEST.json',
                    'fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b') != original_executor):
            raise ValueError('Source-after unchanged')
        passed = True
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        save(args.output/'PROCESS.json', {'passed': passed, 'error': error,
            'elapsed_seconds': time.monotonic()-start, 'new_model_native_solver_targets': 0,
            'archive_and_normal_completion_still_required': True})
        # Even a failed audit keeps its completed prefix. Archive failure remains
        # failure and is never converted into a successful export marker.
        try:
            archive = preserve(args.output, Path(str(args.output)+'.original.zip'), 256 << 20)
            # preserve() retains failures as a returned dict; no exception is required.
            # The full original return goes outside the already sealed archive.
            save(Path(str(args.output)+'.ARCHIVE_RETURN.original.json'), archive)
            if (type(archive) is not dict or archive.get('preservation_passed') is not True
                    or archive.get('errors') != []
                    or archive.get('full_member_sha_and_eof_crc_checked') is not True
                    or type(archive.get('archive_record')) is not dict
                    or type(archive.get('verification')) is not dict):
                raise RuntimeError('Complete original archive preservation/readback did not pass')
        except BaseException as exc:
            error = error or {'type': type(exc).__name__, 'message': str(exc)}
            passed = False
        save(Path(str(args.output)+'.RECEIPT.json'), {'passed': passed, 'error': error, 'archive': archive,
            'normal_success_is_separate': True, 'new_scientific_followup_authorized': False})
        signal.alarm(0)
    print(json.dumps({'passed': passed, 'error': error, 'new_model_native_solver_targets': 0}, sort_keys=True))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
