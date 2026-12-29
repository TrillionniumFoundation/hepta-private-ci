"""Root-only saved-byte extraction after actual independent J1 reader PASS.

Verifies frozen sources and already-admitted original archive bytes, then uses
the reader's inert graph decoder for eight records. It does not call its full
semantic verifier, any original scientific primitive, or the new DP calculator.
"""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import re
import resource
import stat
import sys
import time

ROOT = Path('/data/HeptaRuntimeTasks/ndu-j1-text-bottleneck-bound-29c21622-v1')
READER = Path('/data/HeptaRuntimeTasks/ndu-j1-independent-saved-reader-29c21622-v1/source_package')
PRODUCER = Path('/data/HeptaRuntimeTasks/ndu-common-event-joint-allocation-29c21622-v1/first_joint_v1')
WORK, CPU_SOFT, CPU_HARD = 300, 300, 360
START = time.monotonic()


def need(value, message):
    if not value:
        raise ValueError(message)


def check():
    need(time.monotonic() - START <= WORK, 'Bounded saved-only extraction deadline')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, indent=2,
        ensure_ascii=True, allow_nan=False).encode('ascii') + b'\n'


def parse(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, 'Duplicate metadata key')
            value[key] = item
        return value
    def nonfinite(_):
        raise ValueError('Nonfinite metadata token')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def read(path, cap, expected=None):
    check()
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts
        and all(not p.is_symlink() for p in (path, *path.parents)), 'Canonical original path')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and 0 < before.st_size <= cap, 'Bounded original regular file')
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(all(getattr(before, k) == getattr(after, k) == getattr(current, k) for k in fields)
        and len(raw) == before.st_size <= cap, 'Complete stable original through EOF')
    if expected is not None:
        need(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'Exact original file pin')
    return raw


def source(root, expected):
    raw = read(root / 'SOURCE_MANIFEST.json', 4 << 20)
    need(pin(raw)['sha256'] == expected, 'Exact frozen source manifest')
    files = parse(raw)['files']
    need(type(files) is dict and 1 <= len(files) <= 256, 'Bounded complete source inventory')
    total = len(raw)
    for name, wanted in files.items():
        p = PurePosixPath(name)
        need(type(name) is str and p.as_posix() == name and not p.is_absolute()
            and '..' not in p.parts and '\\' not in name, 'Canonical source member')
        total += len(read(root / name, 4 << 20, wanted))
        need(total <= 8 << 20, 'Bounded full source closure')
    need({p.relative_to(root).as_posix() for p in root.rglob('*.py')}
        == {name for name in files if name.endswith('.py')}, 'No unmanifested source Python')
    return {'manifest': pin(raw), 'payload_files': len(files), 'total_bytes': total}


def write(path, raw):
    need(len(raw) <= 4 << 20, 'Small extracted private file')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(stat.S_IMODE(path.lstat().st_mode) == 0o600 and read(path, 4 << 20) == raw,
        'Create-only private0600 file and full readback')
    return {'path': str(path), **pin(raw)}


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SOFT, CPU_HARD))
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser()
    parser.add_argument('--request', required=True)
    parser.add_argument('--request-sha', required=True)
    args = parser.parse_args()
    raw = read(Path(args.request), 128 << 10)
    need(pin(raw)['sha256'] == args.request_sha, 'Exact root extraction request')
    request = parse(raw)
    need(type(request) is dict and set(request) == {'schema', 'own_source_sha256',
        'reader_admission', 'reader_files', 'producer_archive', 'archive_report',
        'colab_task_id', 'license_name'}, 'Complete root extraction request')
    need(request['schema'] == 'ndu.j1.text-bottleneck-bound.v1.host-extract'
        and ROOT.resolve(strict=True) == ROOT
        and Path(__file__).resolve() == ROOT / 'source_package/source/host_extract.py',
        'New exact source/extraction namespace')
    own_before = source(ROOT / 'source_package', request['own_source_sha256'])
    sys.path.insert(0, str(ROOT / 'source_package/source'))
    from bound_core import READER_SOURCE, ARCHIVE, ARCHIVE_REPORT, reader_admission
    from extract_admitted import extract, RUN
    admission = reader_admission(request['reader_admission'])
    reader_before = source(READER, READER_SOURCE)
    need(type(request['reader_files']) is dict and set(request['reader_files']) == {'result', 'process', 'receipt'},
        'Actual three independent reader terminal files')
    actual = {}
    for role, desc in request['reader_files'].items():
        need(type(desc) is dict and set(desc) == {'path', 'bytes', 'sha256'}
            and {k: desc[k] for k in ('bytes', 'sha256')} == admission[role],
            'Root admission pin equals this actual reader file')
        actual[role] = parse(read(Path(desc['path']), 4 << 20, desc))
    result, process, receipt = (actual[k] for k in ('result', 'process', 'receipt'))
    need(result['passed'] is True and result['producer_succeeded'] is True
        and result['independent_saved_semantics'] is True and result['reader_source'] == READER_SOURCE
        and result['original_archive'] == {k: ARCHIVE[k] for k in ('bytes', 'sha256')}
        and result['every_original_member_SHA_CRC_EOF_checked'] is True
        and result['experiment_decision'] == 'HOLD', 'Actual original full reader PASS and HOLD')
    need(process['passed_before_archive'] is True and process['error'] is None
        and process['preservation_errors'] == [] and process['new_scientific_calls'] == 0
        and receipt['passed'] is True and receipt['error'] is None
        and receipt['preservation_errors'] == [] and receipt['new_scientific_calls'] == 0
        and receipt['actual_experiment_decision'] == 'HOLD', 'Actual complete successful reader close')
    need(request['producer_archive'] == {'path': str(PRODUCER / 'ORIGINALS.zip'),
        **{k: ARCHIVE[k] for k in ('bytes', 'sha256')}}
        and request['archive_report'] == {'path': str(PRODUCER / 'ARCHIVE_REPORT.json'), **ARCHIVE_REPORT},
        'Exact original producer archive and report')
    report = parse(read(PRODUCER / 'ARCHIVE_REPORT.json', 4 << 20, ARCHIVE_REPORT))
    sys.path.insert(0, str(READER / 'source'))
    from reader_io import Archive
    from retained import Retained
    archive = Archive(PRODUCER / 'ORIGINALS.zip',
        {k: ARCHIVE[k] for k in ('bytes', 'sha256')}, report, check)
    try:
        need(len(archive.infos) == ARCHIVE['members'], 'Original complete archive namespace')
        ret = Retained(archive, RUN, check, endpoint=('before', 'after'))
        data = extract(ret, admission)
        archive.stable()
        read_members = sorted(archive.used)
    finally:
        archive.close()
    need(source(ROOT / 'source_package', request['own_source_sha256']) == own_before
        and source(READER, READER_SOURCE) == reader_before, 'Both complete sources unchanged')
    for role, desc in request['reader_files'].items():
        read(Path(desc['path']), 4 << 20, desc)
    read(PRODUCER / 'ARCHIVE_REPORT.json', 4 << 20, ARCHIVE_REPORT)
    task, license_name = request['colab_task_id'], request['license_name']
    need(type(task) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,119}', task)
        and type(license_name) is str and re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', license_name),
        'Explicit root private owner task and authorization label')
    out = ROOT / 'first_extract_v1'
    out.mkdir(mode=0o700, exist_ok=False)
    inputs = out / 'private_inputs'
    inputs.mkdir(mode=0o700, exist_ok=False)
    entries = []
    input_raw = canonical(data)
    need(len(input_raw) <= 128 << 10, 'Minimal input128KiB cap')
    for name, body in (( 'INPUT.json', input_raw), *(
        (name, read(ROOT / 'source_package/source' / name, 128 << 10))
        for name in ('ieee64_exact.py', 'bound_core.py'))):
        entries.append({'name': name, **write(inputs / name, body)})
    manifest = {'schema': 'hepta-private-input-manifest-v1', 'owning_task': task,
        'is_private': True, 'license_name': license_name,
        'total_bytes': sum(x['bytes'] for x in entries), 'files': entries}
    manifest_pin = write(out / 'PRIVATE_MANIFEST.json', canonical(manifest))
    write(out / 'REQUEST.original.json', raw)
    report = {'schema': 'ndu.j1.text-bottleneck-bound.v1.host-extract-result',
        'passed': True, 'reader_admission': admission, 'own_source': own_before,
        'reader_source': reader_before, 'private_manifest': manifest_pin,
        'minimal_input': entries[0], 'source_records': data['original_extraction']['source_records'],
        'decoded_original_records_only': 8, 'original_archive_members_read': read_members,
        'new_model_native_codec_target_loader_calls': 0, 'DP_or_word_bound_calculations': 0,
        'full_saved_semantics_revalidated_here': False,
        'wall_seconds': time.monotonic() - START}
    report_pin = write(out / 'EXTRACTION_RESULT.json', canonical(report))
    check()
    print(json.dumps({'passed': True, 'private_manifest': manifest_pin,
        'EXTRACTION_RESULT': report_pin}, sort_keys=True, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    main()
