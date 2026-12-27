"""Independent bounded streaming archive for six segmented phase stores.

The old 4096-file helper is unchanged. Every actual member is single-link,
fully hashed, ZIP_STORED, and read through EOF/CRC. Failed preservation is
retained as failed, never converted to scientific success.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile
from actor72_io import read, record, write, identity, relative, error_row

MAX_FILES = 131072
MAX_ENTRIES = 262144
MAX_DEPTH = 32
MANIFEST_CAP = 64 << 20
RAW_CAP = 8 << 30


def paths(root):
    root = Path(root)
    if (not root.is_absolute() or any(p.is_symlink() for p in (root, *root.parents))
            or not root.is_dir()):
        raise ValueError('Explicit owned nonsymlink output root')
    queue = [(root, 0)]; found = []; entries = 0
    while queue:
        folder, depth = queue.pop()
        if depth > MAX_DEPTH:
            raise ValueError('Fixed output traversal depth')
        with os.scandir(folder) as it:
            for item in it:
                entries += 1
                if entries > MAX_ENTRIES:
                    raise ValueError('Fixed complete output-entry bound')
                p = Path(item.path); st = item.stat(follow_symlinks=False)
                if stat.S_ISDIR(st.st_mode):
                    queue.append((p, depth + 1))
                elif stat.S_ISREG(st.st_mode) and st.st_nlink == 1:
                    relative(p.relative_to(root).as_posix())
                    found.append(p)
                    if len(found) > MAX_FILES:
                        raise ValueError('Fixed complete output-file bound')
                else:
                    raise ValueError('Only directories and single-link regular originals')
    return sorted(found)


def inventory(root, cap=RAW_CAP):
    root = Path(root); rows = {}; total = 0
    for p in paths(root):
        pin = record(p, cap); total += pin['bytes']
        if total > cap:
            raise ValueError('Complete expanded-byte cap includes every retained member')
        rows[p.relative_to(root).as_posix()] = pin
    return rows


def _manifest(root, files, errors):
    raw = (json.dumps({'files': files, 'inventory_errors': errors},
                     sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    if len(raw) > MANIFEST_CAP:
        raise ValueError('Fixed complete manifest bound')
    return write(Path(root)/'FILE_MANIFEST.json', raw)


def verify_archive(root, archive, wanted, cap):
    root, archive = Path(root), Path(archive)
    actual = record(archive, cap)
    if wanted is not None and actual != wanted:
        raise ValueError('Whole archived byte identity differs')
    raw = read(root/'FILE_MANIFEST.json', MANIFEST_CAP)
    row = json.loads(raw)
    if (set(row) != {'files', 'inventory_errors'} or row['inventory_errors'] != []
            or type(row['files']) is not dict or len(row['files']) >= MAX_FILES):
        raise ValueError('Complete manifest without ignored inventory failures')
    live = inventory(root, min(cap, RAW_CAP) + MANIFEST_CAP)
    if live != dict(row['files'], **{'FILE_MANIFEST.json': identity(raw)}):
        raise ValueError('Expanded originals changed after manifest')
    with zipfile.ZipFile(archive, 'r') as z:
        infos = z.infolist(); names = [x.filename for x in infos]
        if len(names) != len(set(names)) or set(names) != set(live):
            raise ValueError('Complete unique archive membership')
        for item in infos:
            relative(item.filename); pin = live[item.filename]
            if (item.is_dir() or item.file_size != pin['bytes'] or item.flag_bits & 1
                    or item.compress_type != zipfile.ZIP_STORED):
                raise ValueError('Whole regular unencrypted stored member')
            h = hashlib.sha256(); count = 0
            with z.open(item, 'r') as stream:
                while block := stream.read(1 << 20):
                    count += len(block)
                    if count > pin['bytes']:
                        raise ValueError('Member size exceeded before EOF')
                    h.update(block)
            if {'bytes': count, 'sha256': h.hexdigest()} != pin:
                raise ValueError('Complete archived member SHA/EOF/CRC differs')
    return {'archive_record': actual, 'manifest': identity(raw), 'members': len(live),
            'expanded_bytes': sum(v['bytes'] for v in live.values()),
            'full_member_sha_and_eof_crc_checked': True,
            'maximum_files': MAX_FILES, 'archive_chunk_bytes': 1 << 20}


def preserve(root, archive, cap):
    root, archive = Path(root), Path(archive)
    errors = []; files = {}; manifest_pin = None
    try:
        files = inventory(root, min(cap, RAW_CAP))
    except BaseException as e:
        error_row(errors, 'complete_inventory', e)
    try:
        manifest_pin = _manifest(root, files, list(errors))
    except BaseException as e:
        error_row(errors, 'manifest', e)
    try:
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_STORED, allowZip64=True) as z:
            names = list(files)
            if manifest_pin is not None:
                names.append('FILE_MANIFEST.json')
            for name in names:
                pin = manifest_pin if name == 'FILE_MANIFEST.json' else files[name]
                if z.fp.tell() + pin['bytes'] + MANIFEST_CAP > cap:
                    raise ValueError('Fixed physical archive cap before member')
                if record(root/name, cap) != pin:
                    raise ValueError('Original changed before archive append')
                z.write(root/name, name)
        fd = os.open(archive, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except BaseException as e:
        error_row(errors, 'archive_create_write_close', e)
    actual = checked = None
    try:
        actual = record(archive, cap)
    except BaseException as e:
        error_row(errors, 'archive_identity', e)
    if not errors:
        try:
            checked = verify_archive(root, archive, actual, cap)
        except BaseException as e:
            error_row(errors, 'archive_complete_verify', e)
    return {'archive': str(archive), 'archive_record': actual,
            'preservation_passed': not errors, 'within_fixed_cap': actual is not None,
            'full_member_sha_and_eof_crc_checked': checked is not None,
            'verification': checked, 'errors': errors,
            'partial_originals_preserved': True, 'archive_compression': 'ZIP_STORED'}
