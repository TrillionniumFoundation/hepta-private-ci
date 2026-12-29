"""One bounded saved-word transform. No subprocess, HIA, model, codec or network."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
import zipfile

ARCHIVE_CAP = 25 << 20
RAW_CAP = 64 << 20
FILE_CAP = 8 << 20


def encoded(v):
    return (json.dumps(v, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def unique(pairs):
        v = {}
        for k, x in pairs:
            if k in v:
                raise ValueError('duplicate JSON key')
            v[k] = x
        return v
    def bad(v):
        raise ValueError('nonfinite JSON value: ' + v)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def name_ok(n):
    p = PurePosixPath(n)
    return type(n) is str and 0 < len(n) <= 512 and not p.is_absolute() and str(p) == n and '\\' not in n and '\x00' not in n and all(x not in ('', '.', '..') for x in p.parts)


def read(path, cap=FILE_CAP, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_size > cap:
            raise ValueError('bounded regular original required')
        data = bytearray()
        while len(data) < a.st_size:
            block = os.read(fd, min(1 << 20, a.st_size-len(data)))
            if not block:
                raise IOError('premature EOF')
            data.extend(block)
        if os.read(fd, 1):
            raise IOError('original grew')
        b = os.fstat(fd)
        if any(getattr(a, k) != getattr(b, k) for k in ['st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns']):
            raise IOError('original changed during read')
        raw = bytes(data)
        if expected is not None and pin(raw) != {k: expected[k] for k in ['bytes', 'sha256']}:
            raise ValueError('whole original identity mismatch: ' + str(path))
        return raw
    finally:
        os.close(fd)


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save(root, name, value, raw=False):
    if not name_ok(name):
        raise ValueError('owned relative output path')
    data = value if raw else encoded(value)
    if type(data) is not bytes or len(data) > FILE_CAP:
        raise ValueError('bounded output bytes')
    path = root / name
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    syncdir(path.parent)
    p = pin(data)
    if read(path, FILE_CAP, p) != data:
        raise IOError('complete output readback')
    return {'path': name, **p}


def source_inventory(root, expected_sha):
    mfraw = read(root / 'SOURCE_MANIFEST.json', 2 << 20)
    if pin(mfraw)['sha256'] != expected_sha:
        raise ValueError('explicit published source manifest binding')
    mf = parse(mfraw)
    members = mf['members']
    if mf['schema'] != 'ndu.q13-split-metadata.source-manifest.v2' or mf['member_count'] != len(members) or not 0 < len(members) <= 128:
        raise ValueError('bounded source manifest schema')
    seen = set()
    for row in members:
        n = row['path']
        if not name_ok(n) or n in seen or n == 'SOURCE_MANIFEST.json':
            raise ValueError('unique source namespace')
        seen.add(n)
        read(root / n, FILE_CAP, row)
    return {'manifest': pin(mfraw), 'members': members}


def copy_source(root, out, inventory):
    rows = inventory['members'] + [{'path': 'SOURCE_MANIFEST.json', **inventory['manifest']}]
    total = 0
    for row in rows:
        raw = read(root / row['path'], FILE_CAP, row)
        total += len(raw)
        if total > 2 << 20:
            raise ValueError('fixed source-copy budget')
        save(out, 'frozen_package/' + row['path'], raw, raw=True)


def inventory(root):
    rows, total = [], 0
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise ValueError('owned archive excludes symlinks')
        if p.is_dir():
            continue
        name = p.relative_to(root).as_posix()
        if not name_ok(name):
            raise ValueError('archive path')
        raw = read(p)
        total += len(raw)
        rows.append({'path': name, **pin(raw)})
        if total > RAW_CAP or len(rows) > 3072:
            raise ValueError('complete raw output bound')
    return rows


class CappedFile:
    def __init__(self, f):
        self.f = f
    def write(self, raw):
        if self.f.tell() + len(raw) > ARCHIVE_CAP:
            raise ValueError('25 MiB artifact hard cap')
        return self.f.write(raw)
    def tell(self):
        return self.f.tell()
    def seek(self, *args):
        return self.f.seek(*args)
    def flush(self):
        return self.f.flush()


def preserve(out):
    members = inventory(out)
    save(out, 'OUTER_FILE_MANIFEST.json', {'members': members})
    members = inventory(out)
    part, archive = Path(str(out) + '.original.zip.partial'), Path(str(out) + '.original.zip')
    if archive.exists() or part.exists():
        raise FileExistsError('archive paths are create-only')
    with part.open('xb') as target:
        with zipfile.ZipFile(CappedFile(target), 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=False) as z:
            for row in members:
                raw = read(out / row['path'], FILE_CAP, row)
                info = zipfile.ZipInfo(row['path'], date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (stat.S_IFREG | 0o600) << 16
                z.writestr(info, raw)
        target.flush()
        os.fsync(target.fileno())
    zip_pin = pin(read(part, ARCHIVE_CAP))
    with zipfile.ZipFile(part, 'r') as z:
        if z.comment or z.namelist() != [r['path'] for r in members]:
            raise ValueError('archive exact member order')
        for row in members:
            with z.open(row['path']) as f:
                raw = f.read(row['bytes'] + 1)
                if f.read(1) or pin(raw) != {k: row[k] for k in ['bytes', 'sha256']}:
                    raise IOError('archive full SHA/EOF/CRC gate')
    if pin(read(part, ARCHIVE_CAP)) != zip_pin:
        raise IOError('archive changed')
    os.link(part, archive)  # Fails if the final path already exists; never replaces it.
    syncdir(out.parent)
    part.unlink()
    syncdir(out.parent)
    return {'passed': True, 'archive': {'path': str(archive), **zip_pin}, 'members': members,
            'member_count': len(members), 'full_member_sha_eof_crc_checked': True}


def error(exc):
    return {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}


def main(root_arg, binding_arg, out_arg, expected_sha):
    started = time.monotonic()
    root, binding_path, out = Path(root_arg).resolve(), Path(binding_arg).absolute(), Path(out_arg).absolute()
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError('entry requires Python -I -B')
    if len(expected_sha) != 64 or any(c not in '0123456789abcdef' for c in expected_sha):
        raise ValueError('explicit lowercase source manifest SHA256')
    if not out.parent.is_dir():
        raise ValueError('root prepares the parent directory before the one invocation')
    out.mkdir(mode=0o700, exist_ok=False)
    syncdir(out.parent)
    primary = None
    late_errors = []
    result = None
    preservation = None
    before = None
    passed = False
    def timed_out(signum, frame):
        raise TimeoutError('fixed process wall/CPU limit reached')
    try:
        signal.signal(signal.SIGALRM, timed_out)
        signal.signal(signal.SIGXCPU, timed_out)
        signal.setitimer(signal.ITIMER_REAL, 70)
        resource.setrlimit(resource.RLIMIT_CPU, (55, 60))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
        save(out, 'REQUEST.json', {'schema': 'ndu.q13-split-metadata.once-request.v2', 'argv': list(sys.argv),
             'source_manifest_sha256': expected_sha, 'source_root': str(root), 'binding_path': str(binding_path),
             'work_seconds': 55, 'total_wall_seconds': 70, 'cpu_soft_hard_seconds': [55, 60],
             'AS_bytes': 512 << 20, 'raw_bytes': RAW_CAP, 'archive_bytes': ARCHIVE_CAP,
             'single_process': True, 'auto_retry': False, 'actual_HIA_or_model_calls_allowed': False})
        free = shutil.disk_usage(out.parent).free
        save(out, 'DISK_ADMISSION.json', {'observed_free_bytes': free, 'required_bytes': 128 << 20})
        if free < 128 << 20:
            raise ValueError('fixed available disk gate')
        before = source_inventory(root, expected_sha)
        save(out, 'SOURCE_BEFORE.json', before)
        copy_source(root, out, before)
        binding_raw = read(binding_path, 2 << 20)
        save(out, 'BINDING.original.json', binding_raw, raw=True)
        binding = parse(binding_raw)
        if (set(binding) != {'schema', 'authorized_saved_metadata_extraction', 'new_hia_or_model_execution_authorized', 'source_manifest_sha256', 'fixed_input', 'note'}
                or binding['schema'] != 'ndu.q13-split-metadata.binding.v2'
                or binding['authorized_saved_metadata_extraction'] is not True
                or binding['new_hia_or_model_execution_authorized'] is not False
                or binding['source_manifest_sha256'] != expected_sha):
            raise ValueError('exact new binding and metadata-only authorization required')
        copied_root = out / 'frozen_package'
        if source_inventory(copied_root, expected_sha) != before:
            raise ValueError('complete execution source-copy identity')
        sys.path.insert(0, str(copied_root / 'source'))
        from split_saved import run
        result = run(copied_root, binding, out / 'role_map', started + 55)
        save(out, 'EXTRACTION_RESULT.json', result)
        if result['passed'] is not True:
            raise ValueError('metadata extraction failed; see complete original return')
        after = {'original': source_inventory(root, expected_sha), 'execution_copy': source_inventory(copied_root, expected_sha)}
        save(out, 'SOURCE_AFTER.json', after)
        if after != {'original': before, 'execution_copy': before}:
            raise ValueError('source identity changed')
        passed = True
    except BaseException as exc:
        primary = error(exc)
        try:
            save(out, 'FAILED_PREFIX.json', {'error': primary, 'extraction_result_present': result is not None})
        except BaseException as late:
            late_errors.append(error(late))
    try:
        if before is not None and not (out / 'SOURCE_AFTER.json').exists():
            save(out, 'SOURCE_AFTER_FAILURE.json', {'original': source_inventory(root, expected_sha),
                 'execution_copy': source_inventory(out/'frozen_package', expected_sha)})
    except BaseException as late:
        late_errors.append(error(late))
        passed = False
    usage = resource.getrusage(resource.RUSAGE_SELF)
    process = {'wall_seconds_before_archive': time.monotonic()-started,
               'cpu_user_seconds': usage.ru_utime, 'cpu_system_seconds': usage.ru_stime,
               'maxrss_platform_units': usage.ru_maxrss, 'single_process': True, 'retry': False}
    try:
        save(out, 'PROCESS.json', process)
        preservation = preserve(out)
        if preservation.get('passed') is not True or preservation.get('full_member_sha_eof_crc_checked') is not True:
            raise ValueError('complete successful preservation required')
    except BaseException as exc:
        late_errors.append(error(exc))
        passed = False
        partial = Path(str(out) + '.original.zip.partial')
        preservation = {'passed': False, 'error': late_errors[-1], 'partial_path': str(partial) if partial.exists() else None}
    signal.setitimer(signal.ITIMER_REAL, 0)
    receipt = {'schema': 'ndu.q13-split-metadata.once-receipt.v2', 'passed': passed and primary is None and not late_errors,
               'error': primary, 'late_errors': late_errors, 'process': process, 'preservation': preservation,
               'source_manifest_sha256': expected_sha, 'total_wall_seconds': time.monotonic()-started,
               'extraction_passed': result is not None and result.get('passed') is True,
               'new_HIA_calls': 0, 'new_quantizations': 0, 'new_Core_reference_calls': 0,
               'new_model_codec_target_calls': 0, 'retry': False}
    save(out.parent, out.name + '.RECEIPT.json', receipt)
    print(json.dumps({'passed': receipt['passed'], 'extraction_passed': receipt['extraction_passed'],
                      'archive': preservation.get('archive'), 'partial_archive': preservation.get('partial_path'),
                      'cases_if_complete': 4512, 'batches_if_complete': 24, 'new_HIA_calls': 0,
                      'error_type': None if primary is None else primary['type'], 'late_error_count': len(late_errors)}, sort_keys=True))
    return 0 if receipt['passed'] else 1


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit('usage: python -I -B run_once.py PACKAGE_ROOT ROOT_BINDING NEW_OUTPUT_DIR EXPECTED_SOURCE_MANIFEST_SHA256')
    raise SystemExit(main(*sys.argv[1:]))
