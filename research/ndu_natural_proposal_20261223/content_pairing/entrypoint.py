"""Isolated source-bound launcher. Only standard-library modules load before pins."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import sys

FILES = {
    'pairing_inputs.py', 'pairing_scores.py', 'run_content_pairing.py',
    'qualify_pairing.py', 'entrypoint.py', 'PROTOCOL.json',
    'IMPLEMENTATION_PLAN_ZH.md', 'README_ZH.md',
    'inherited/audit_bank.py', 'inherited/audit_bundle.py', 'inherited/audit_codec.py',
}
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')


def need(condition, message):
    if not condition:
        raise ValueError(message)


def stamp(info):
    return tuple(getattr(info, key) for key in FIELDS)


def read(path, cap):
    need(path.is_absolute() and path.resolve() == path, 'Canonical frozen source path')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap, 'Bounded single-link source')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Opened source identity')
        raw = stream.read(cap + 1)
        need(len(raw) == before.st_size and stamp(os.fstat(stream.fileno())) == stamp(before),
             'Whole source read without mutation')
    need(stamp(path.lstat()) == stamp(before), 'Source path unchanged')
    return raw


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'Duplicate source manifest field')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('qualify', 'diagnostic'), required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--request', type=Path)
    parser.add_argument('--request-sha256')
    args = parser.parse_args()
    need(sys.flags.isolated == 1 and sys.dont_write_bytecode,
         'Use -I -B; inherited cwd/PYTHONPATH cannot supply candidate siblings')
    root = Path(__file__).resolve().parent
    raw = read(root / 'SOURCE_MANIFEST.json', 65536)
    need(hashlib.sha256(raw).hexdigest() == args.source_manifest_sha256,
         'External full closure identity before any candidate import')
    manifest = parse(raw)
    need(type(manifest) is dict and set(manifest) == {'schema', 'files'}
         and manifest['schema'] == 'natural-content-pairing-source-v1'
         and set(manifest['files']) == FILES, 'Exact complete candidate source set')
    observed_names = set()
    def walk_error(error):
        raise error
    for parent, children, names in os.walk(root, followlinks=False, onerror=walk_error):
        parent = Path(parent)
        relative = parent.relative_to(root).as_posix()
        need(relative in ('.', 'inherited') and len(children) <= 1
             and all(relative == '.' and child == 'inherited' for child in children),
             'Only the inherited helper subdirectory is admitted')
        need(stat.S_ISDIR(parent.lstat().st_mode)
             and all(stat.S_ISDIR((parent / child).lstat().st_mode) for child in children),
             'No source-directory symlink or package redirection')
        observed_names.update((parent / name).relative_to(root).as_posix() for name in names)
        need(len(observed_names) <= len(FILES) + 1, 'Finite exact staged source namespace')
    need(observed_names == FILES | {'SOURCE_MANIFEST.json'},
         'Only declared source files may enter the candidate sibling import directory')
    total = 0
    for name in sorted(FILES):
        descriptor = manifest['files'][name]
        need(type(descriptor) is dict and set(descriptor) == {'bytes', 'sha256'}
             and type(descriptor['bytes']) is int and 0 < descriptor['bytes'] <= 262144,
             'Explicit bounded source descriptor')
        words = read(root / name, 262144)
        need({'bytes': len(words), 'sha256': hashlib.sha256(words).hexdigest()} == descriptor,
             'Every source byte including launcher and unchanged helpers pinned')
        total += len(words)
    need(total <= 512 * 1024, 'Complete finite source closure')
    if args.mode == 'diagnostic':
        need(args.request is not None and args.request_sha256 is not None, 'Fixed actual request required')
        extra = ['--request', str(args.request), '--request-sha256', args.request_sha256]
        target = root / 'run_content_pairing.py'
    else:
        need(args.request is None and args.request_sha256 is None, 'Synthetic mode has no actual input')
        extra, target = [], root / 'qualify_pairing.py'
    sys.path.insert(0, str(root))
    sys.argv = [str(target), '--source-manifest-sha256', args.source_manifest_sha256,
                '--output', str(args.output), *extra]
    runpy.run_path(str(target), run_name='__main__')


if __name__ == '__main__':
    main()
