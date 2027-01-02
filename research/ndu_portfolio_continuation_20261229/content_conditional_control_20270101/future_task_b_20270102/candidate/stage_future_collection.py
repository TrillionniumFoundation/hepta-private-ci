"""Create-only frozen archive staging; no scientific imports or execution."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import sys
import zipfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), 'wb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    require(path.read_bytes() == raw, 'complete new staged bytes')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', required=True, type=Path)
    p.add_argument('--phase', required=True, choices=('part', 'extract'))
    p.add_argument('--index', type=int)
    p.add_argument('--part-sha256')
    p.add_argument('--archive-sha256')
    p.add_argument('--freeze-sha256')
    p.add_argument('--parts', type=int)
    args = p.parse_args()
    os.umask(0o077)
    root = args.root
    require(root.is_absolute() and not root.is_symlink() and '..' not in root.parts,
            'explicit new absolute staging directory')
    if args.phase == 'part':
        require(type(args.index) is int and 0 <= args.index < 4, 'bounded numbered source part')
        if args.index == 0:
            root.mkdir(mode=0o700, parents=False, exist_ok=False)
        require(root.is_dir() and not root.is_symlink(), 'same original new staging root')
        encoded = sys.stdin.buffer.read(1024*1024+1)
        require(len(encoded) <= 1024*1024, 'bounded supplied archive bytes')
        raw = base64.b64decode(encoded, validate=True)
        require(0 < len(raw) <= 600000 and identity(raw)['sha256'] == args.part_sha256,
                'exact supplied source part')
        save(root/('SOURCE.part'+str(args.index)), raw)
        result = dict(phase='part', index=args.index, identity=identity(raw), scientific_imports=0)
    else:
        require(args.index is None and type(args.parts) is int and 1 <= args.parts <= 4,
                'explicit complete part count')
        parts = []
        for index in range(args.parts):
            path = root/('SOURCE.part'+str(index))
            require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 600000,
                    'original bounded staged source part')
            parts.append(path.read_bytes())
        raw = b''.join(parts)
        require(len(raw) <= 2400000 and identity(raw)['sha256'] == args.archive_sha256,
                'complete immutable source archive identity')
        archive = zipfile.ZipFile(io.BytesIO(raw))
        infos = archive.infolist()
        names = [row.filename for row in infos]
        require(len(names) == len(set(names)) and 180 <= len(names) <= 257,
                'unique complete bounded archive members')
        require(sum(row.file_size for row in infos) <= 8*1024**2 and all(
            0 < row.file_size <= 4*1024**2 and not row.is_dir() and
            ((row.external_attr >> 16) & 0o170000) in (0, 0o100000) for row in infos),
            'regular bounded archive members')
        for name in names:
            rel = PurePosixPath(name)
            require(not rel.is_absolute() and '..' not in rel.parts and name == rel.as_posix(),
                    'contained canonical archive member')
        freeze_raw = archive.read('SOURCE_FREEZE.json')
        require(identity(freeze_raw)['sha256'] == args.freeze_sha256, 'caller-frozen source manifest')
        freeze = json.loads(freeze_raw)
        rows = {row['path']:row for row in freeze['files']}
        require(freeze['schema'] == 'hepta.future-owner-collection-source.v1' and
            len(rows) == len(freeze['files']) and set(names) == set(rows)|{'SOURCE_FREEZE.json'},
            'archive is exactly the declared frozen closure')
        contents = {name:archive.read(name) for name in names}
        for name, row in rows.items():
            require(identity(contents[name]) == {k:row[k] for k in ('bytes', 'sha256')},
                    'every original source and input identity')
        target = root/'source'
        target.mkdir(mode=0o700, exist_ok=False)
        for name, data in contents.items():
            dest = target/name
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            save(dest, data)
        result = dict(phase='extract', archive=identity(raw), source_freeze=identity(freeze_raw),
            files=len(rows), staged_bytes=sum(len(x) for x in contents.values()),
            source=str(target), scientific_imports=0, scientific_calls=0)
        save(root/'STAGE_RESULT.json', (json.dumps(result, sort_keys=True, indent=2)+'\n').encode())
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
