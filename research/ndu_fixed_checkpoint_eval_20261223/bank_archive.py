"""Transport the exact 295-file E64 bank without decoding targets or vectors."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

BANK_SHA = 'c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc'
RESULT_SHA = 'bc52939f7ee6257b274f58c6ac0300210ba2883e06c85ce6b6a440b7c610b7c3'
TOTAL_BYTES = 2766359
FILE_CAP = 262144
ZIP_CAP = 4194304


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _x: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def relative(name):
    if (not isinstance(name, str) or not name.isascii() or len(name) > 192
            or name.startswith('/') or any(p in ('', '.', '..') for p in name.split('/'))):
        raise ValueError('Bounded original relative name required')
    return name


def identities(raw):
    if len(raw) != 51949 or sha(raw) != RESULT_SHA:
        raise ValueError('Original completed E64 result differs')
    result = parse(raw)
    rows = result['completed_files']
    if (len(rows) != 294 or result['complete'] is not True or result['exit_code'] != 0
            or len({row['name'] for row in rows}) != 294):
        raise ValueError('Original 294 completed-file contract differs')
    expected = {}
    for row in rows:
        if (set(row) != {'name','bytes','sha256'} or type(row['bytes']) is not int
                or not 0 <= row['bytes'] <= FILE_CAP
                or not isinstance(row['sha256'], str) or len(row['sha256']) != 64):
            raise ValueError('Original bounded file descriptor differs')
        expected[relative(row['name'])] = dict(row)
    expected['result.json'] = dict(name='result.json', bytes=len(raw), sha256=RESULT_SHA)
    if (len(expected) != 295 or sum(r['bytes'] for r in rows) != result['completed_file_bytes']
            or sum(r['bytes'] for r in expected.values()) != TOTAL_BYTES
            or expected['BANK_MANIFEST.json']['sha256'] != BANK_SHA):
        raise ValueError('Original full count/byte/manifest identity differs')
    return dict(sorted(expected.items()))


def read(path, cap):
    path = Path(path)
    if path.resolve() != path or not path.is_absolute():
        raise ValueError('Canonical path without symlink required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_uid != os.geteuid() or before.st_mode & 0o077
                or not 0 <= before.st_size <= cap):
            raise ValueError('Bounded private single-link file required')
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    fields = ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_nlink')
    if len(raw) != before.st_size or any(getattr(before,k) != getattr(after,k)
            or getattr(before,k) != getattr(path.lstat(),k) for k in fields):
        raise ValueError('File changed during bounded read')
    return raw


def walk_error(error):
    raise error


def inventory(root, names=None):
    names = [] if names is None else names
    directories = 0
    for parent, children, files in os.walk(root, followlinks=False, onerror=walk_error):
        directories += 1
        if directories > 600 or len(names)+len(files) > 295:
            raise ValueError('Unexpected original bank namespace')
        for name in children:
            if not stat.S_ISDIR((Path(parent)/name).lstat().st_mode):
                raise ValueError('Non-directory/symlink in original bank')
        names.extend(relative((Path(parent)/n).relative_to(root).as_posix()) for n in files)
    return sorted(names)


def validate(root, observed=None, details=None):
    observed = {} if observed is None else observed
    details = {} if details is None else details
    root = Path(root)
    if root.resolve() != root or not root.is_dir() or root.stat().st_mode & 0o077:
        raise ValueError('Canonical private original bank required')
    result = read(root/'result.json', FILE_CAP)
    observed['result.json'] = dict(name='result.json',bytes=len(result),sha256=sha(result))
    expected = identities(result)
    if inventory(root,details.setdefault('bank_names_seen',[])) != list(expected):
        raise ValueError('Original bank has extra or missing files')
    for name, item in expected.items():
        raw = read(root/name, FILE_CAP)
        observed[name] = dict(name=name,bytes=len(raw),sha256=sha(raw))
        if observed[name] != item:
            raise ValueError('Original bank file identity differs')
    if inventory(root,details.setdefault('bank_second_names_seen',[])) != list(expected):
        raise ValueError('Original bank namespace changed')
    return expected


def put(path, raw):
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def build(root, output):
    root, output = Path(root), Path(output)
    expected = validate(root)
    if (output.parent.resolve() != output.parent or not output.is_absolute()
            or output.resolve().is_relative_to(root)):
        raise ValueError('Fresh transport outside original bank required')
    bound = TOTAL_BYTES+295*(30+46+2*192)+22
    if bound > ZIP_CAP:
        raise ValueError('Transport cannot fit the admitted file cap')
    fd = os.open(output, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w+b') as stream, zipfile.ZipFile(
            stream, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, item in expected.items():
            raw = read(root/name, FILE_CAP)
            if len(raw) != item['bytes'] or sha(raw) != item['sha256']:
                raise ValueError('Bank changed during transport build')
            info = zipfile.ZipInfo(name, (1980,1,1,0,0,0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, raw)
    if validate(root) != expected:
        raise ValueError('Bank changed after complete transport build')
    raw = read(output, ZIP_CAP)
    return dict(schema='natural-private-bank-transport-v2', bytes=len(raw), sha256=sha(raw),
        original_files=295, original_bytes=TOTAL_BYTES, bank_manifest_sha256=BANK_SHA,
        original_result_sha256=RESULT_SHA, original_ZIP_identity_claimed=False,
        payloads_decoded=0, vector_words_parsed=0, original_directory_modified=False)


def extract(archive_path, expected, output):
    raw = read(Path(archive_path), ZIP_CAP)
    if len(raw) != expected['bytes'] or sha(raw) != expected['sha256']:
        raise ValueError('Private input transport identity differs')
    output = Path(output)
    if not output.is_absolute() or output.parent.resolve() != output.parent:
        raise ValueError('Canonical fresh extracted bank required')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [relative(item.filename) for item in infos]
        if (len(infos) != 295 or len(set(names)) != 295 or archive.comment
                or any(item.compress_type != zipfile.ZIP_STORED or item.flag_bits & 1
                       or item.is_dir() or item.extra or item.comment
                       or not stat.S_ISREG(item.external_attr >> 16)
                       or not 0 <= item.file_size <= FILE_CAP for item in infos)
                or sum(item.file_size for item in infos) != TOTAL_BYTES):
            raise ValueError('Bounded plain bank ZIP namespace/format differs')
        original = identities(archive.read('result.json'))
        if sorted(names) != list(original):
            raise ValueError('Bank transport has extra or missing original files')
        output.mkdir(mode=0o700, exist_ok=False)
        for name, item in original.items():
            body = archive.read(name)
            if len(body) != item['bytes'] or sha(body) != item['sha256']:
                raise ValueError('Transport original file identity differs')
            put(output/name, body)
    if validate(output) != original:
        raise ValueError('Extracted complete original bank differs')
    return dict(files=295, original_bytes=TOTAL_BYTES, bank_manifest_sha256=BANK_SHA,
        original_result_sha256=RESULT_SHA, transport=dict(expected),
        all_original_file_bytes_verified=True, semantic_target_or_vector_decodes=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--bank-root', required=True)
    parser.add_argument('--output', required=True)
    arguments = parser.parse_args()
    print(json.dumps(build(arguments.bank_root, arguments.output), sort_keys=True))
