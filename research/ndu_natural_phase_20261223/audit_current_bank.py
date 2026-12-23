"""Hash-only current E64 bank admission; never decodes media or vector words."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

RESULT_SHA = 'bc52939f7ee6257b274f58c6ac0300210ba2883e06c85ce6b6a440b7c610b7c3'
BANK_SHA = 'c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc'
TOTAL_BYTES = 2766359


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def read(root, name):
    if (not name.isascii() or name.startswith('/') or len(name) > 192
            or any(p in ('', '.', '..') for p in name.split('/'))):
        raise ValueError('Bounded relative original name required')
    path = root
    for part in name.split('/'):
        path /= part
        if path.is_symlink():
            raise ValueError('Input symlink forbidden')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or not 0 <= before.st_size <= 262144 or before.st_mode & 0o077):
            raise ValueError('Private bounded single-link original required')
        raw = stream.read(262145)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
    if len(raw) != before.st_size or identity(before) != identity(after):
        raise ValueError('Input changed during read')
    return raw, dict(name=name, bytes=len(raw), sha256=sha(raw),
                     observed_stat=list(identity(after)))


def inventory(root):
    files, directories = [], 0
    for parent, children, names in os.walk(root, followlinks=False):
        directories += 1
        if directories > 600 or len(files)+len(names) > 295:
            raise ValueError('Unexpected bounded directory/file count')
        for name in children:
            p = Path(parent)/name
            if p.is_symlink() or not stat.S_ISDIR(p.lstat().st_mode):
                raise ValueError('Unexpected directory entry')
        files.extend((Path(parent)/name).relative_to(root).as_posix() for name in names)
    return sorted(files), directories


def write(path, raw):
    with path.open('xb') as stream:
        os.chmod(path, 0o600)
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(bytes=len(raw), sha256=sha(raw))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bank-root', required=True)
    ap.add_argument('--output', required=True)
    ap.add_argument('--source-sha256', required=True)
    args = ap.parse_args()
    started = time.monotonic()
    root, output = Path(args.bank_root), Path(args.output)
    source = Path(__file__).read_bytes()
    if sha(source) != args.source_sha256:
        raise ValueError('Reviewed source identity differs')
    if (not root.is_absolute() or root.resolve() != root or not root.is_dir()
            or root.stat().st_mode & 0o077 or not output.is_absolute()
            or output.parent.resolve() != output.parent
            or output.resolve().is_relative_to(root)):
        raise ValueError('Canonical private bank and distinct receipt directory required')
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    write(output/'source.original.py', source)
    report = dict(schema='natural-phase-current-bank-hash-only-v1', passed=False,
        source_sha256=sha(source), model_imports=0, payloads_decoded=0,
        vector_words_parsed=0, evaluation_semantics_read=False,
        original_files_modified=False, private_durable_original_directory_present=True,
        storage_reservation_claimed=False)
    observed = {}
    try:
        raw, _ = read(root, 'result.json')
        if len(raw) != 51949 or sha(raw) != RESULT_SHA:
            raise ValueError('Completed original result identity differs')
        result = parse(raw)
        files = result['completed_files']
        if (len(files) != 294 or len({r['name'] for r in files}) != 294
                or not result['complete'] or result['exit_code'] != 0):
            raise ValueError('Completed original file contract differs')
        expected = {r['name']:r for r in files}
        expected['result.json'] = dict(name='result.json', bytes=51949, sha256=RESULT_SHA)
        if (sum(r['bytes'] for r in files) != result['completed_file_bytes']
                or sum(r['bytes'] for r in expected.values()) != TOTAL_BYTES
                or expected['BANK_MANIFEST.json']['sha256'] != BANK_SHA):
            raise ValueError('Full original byte/count/manifest identity differs')
        actual, directory_count = inventory(root)
        if actual != sorted(expected):
            raise ValueError('Original directory has extra or missing files')
        for name in actual:
            raw, item = read(root, name)
            if set(expected[name]) != {'name','bytes','sha256'} or any(item[k] != expected[name][k] for k in expected[name]):
                raise ValueError('Original file identity differs: '+name)
            observed[name] = item
        for name in actual:
            _, item = read(root, name)
            if item != observed[name]:
                raise ValueError('Original changed between complete passes: '+name)
        if inventory(root)[0] != actual:
            raise ValueError('Original directory changed after full reads')
        report.update(passed=True, files=295, bytes=TOTAL_BYTES, complete_hash_passes=2,
            directory_count=directory_count, bank_manifest_sha256=BANK_SHA,
            original_result_sha256=RESULT_SHA, extra_or_missing_files=0,
            all_originals_private_regular_single_link=True,
            complete_original_identity_sha256=sha(canonical(expected)))
    except BaseException as error:
        report['error'] = dict(type=type(error).__name__, message=str(error))
    report['wall_seconds'] = time.monotonic()-started
    private = write(output/'CURRENT_BANK_IDENTITIES.private.json',
                    canonical(dict(report=report, observed=observed)))
    summary = {k:v for k,v in report.items() if k != 'error'}
    if 'error' in report:
        summary['failure_type'] = report['error']['type']
    summary['private_receipt'] = private
    write(output/'ADMISSION_SUMMARY.json', canonical(summary))
    print(json.dumps(dict(passed=report['passed'], files=report.get('files'),
                          bytes=report.get('bytes'), private_receipt=private), sort_keys=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
