"""Bounded streaming originals and archives for the desktop CPU backend."""
import hashlib
import os
from pathlib import Path
import stat
import zipfile
from gpu_io import canonical, descriptor, hash_file, need, parse, path, stable, write, sync_directory

ARCHIVE_CAP = 3 << 30
MAX_FILES = 4096


def archive(root, target, other_cap=192 << 20):
    root, target = Path(root), Path(target)
    rows = []
    for p in sorted(root.rglob('*')):
        need(not p.is_symlink(), 'No archived symlink')
        if p.is_file():
            rows.append({'name': p.relative_to(root).as_posix(), **hash_file(p, ARCHIVE_CAP, lambda: None)})
    need(len(rows) <= MAX_FILES and sum(x['bytes'] for x in rows) <= ARCHIVE_CAP - (8 << 20), 'Fixed archive extent')
    need(sum(x['bytes'] for x in rows if x['name'] != 'returns/RETURNS.frames') <= other_cap,
         'Independent finite non-journal output extent')
    write(root / 'FILE_MANIFEST.json', canonical({'schema': 'ndu.cpu28.files.v1', 'files': rows}))
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_STORED, allowZip64=True) as z:
        for row in rows: z.write(root / row['name'], row['name'])
        z.write(root / 'FILE_MANIFEST.json', 'FILE_MANIFEST.json')
    with target.open('rb') as f: os.fsync(f.fileno())
    sync_directory(target.parent)
    record = hash_file(target, ARCHIVE_CAP, lambda: None)
    verify_archive(target, record)
    return record


def verify_archive(archive_path, expected, extract_to=None):
    archive_path = Path(archive_path)
    need(hash_file(archive_path, ARCHIVE_CAP, lambda: None) == {k: expected[k] for k in ('bytes', 'sha256')}, 'Whole archive identity')
    if extract_to is not None:
        extract_to = Path(extract_to)
        need(extract_to.is_absolute() and all(not x.is_symlink() for x in (extract_to, *extract_to.parents)), 'Canonical create-only extraction')
        extract_to.mkdir(mode=0o700, exist_ok=False)
    with zipfile.ZipFile(archive_path) as z:
        infos = z.infolist(); names = [x.filename for x in infos]
        need(len(names) == len(set(names)) <= MAX_FILES + 1 and not z.comment
             and sum(x.file_size for x in infos) <= ARCHIVE_CAP, 'Unique bounded complete archive')
        need(z.getinfo('FILE_MANIFEST.json').file_size <= 8 << 20, 'Bounded archive manifest')
        manifest_raw = z.read('FILE_MANIFEST.json'); manifest = parse(manifest_raw)
        need(manifest['schema'] == 'ndu.cpu28.files.v1', 'CPU archive manifest')
        wanted = {x['name']: x for x in manifest['files']}
        need(len(wanted) == len(manifest['files']) and set(names) == set(wanted) | {'FILE_MANIFEST.json'}, 'Every member declared')
        wanted['FILE_MANIFEST.json'] = descriptor(manifest_raw)
        for info in infos:
            need(not info.is_dir() and stat.S_ISREG(info.external_attr >> 16)
                 and info.compress_type == zipfile.ZIP_STORED and not info.flag_bits & 1, 'Regular stored original')
            # path() rejects absolute, parent, empty and symbolic path components.
            need(not info.filename.startswith('/') and all(p not in ('', '.', '..') for p in info.filename.split('/')), 'Canonical member name')
            destination = path(extract_to, info.filename) if extract_to is not None else None
            h = hashlib.sha256(); n = 0; out = None
            try:
                if extract_to is not None:
                    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    out = destination.open('xb')
                with z.open(info) as f:
                    while True:
                        block = f.read(1 << 20)
                        if not block: break
                        h.update(block); n += len(block)
                        if out is not None: out.write(block)
                if out is not None: out.flush(); os.fsync(out.fileno())
            finally:
                if out is not None: out.close()
            need({'bytes': n, 'sha256': h.hexdigest()} == {k: wanted[info.filename][k] for k in ('bytes', 'sha256')}, 'Whole member SHA/CRC/EOF')
    return {'members': len(names), 'all_member_SHA_CRC_EOF': True, 'archive': {k: expected[k] for k in ('bytes', 'sha256')}}
