#!/usr/bin/env python3
"""Restore retired research source snapshots into a new, independent directory."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import io
import json
import os
import stat
import zipfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def restore(reference_path, archive_path, output):
    reference_path, archive_path, output = map(Path, (reference_path, archive_path, output))
    reference = json.loads(reference_path.read_bytes())
    require(reference['schema'] == 'hepta.retired-research-source-snapshots.v1', 'unsupported manifest')
    require(output.is_absolute() and output.resolve() == output and not output.exists(),
            'restore output must be a new absolute directory without aliases')
    require(output.parent.is_dir(), 'restore parent must already exist')
    raw_archive = archive_path.read_bytes()
    require(len(raw_archive) == reference['archive']['bytes']
            and sha(raw_archive) == reference['archive']['sha256'], 'archive length or digest differs')
    prefix = PurePosixPath(reference['retired_prefix'])
    require(not prefix.is_absolute() and '..' not in prefix.parts, 'invalid retired prefix')
    entries = reference['files']
    require(entries and len(entries) == reference['file_count'], 'file inventory count differs')
    blobs = {}
    total = 0
    for name, row in entries.items():
        path = PurePosixPath(name)
        require(path.as_posix() == name and not path.is_absolute() and '..' not in path.parts
                and path.is_relative_to(prefix) and path != prefix, 'unsafe or unrelated restored path')
        require(row['mode'] == '100644' and type(row['bytes']) is int and 0 <= row['bytes'] <= 1_048_576,
                'snapshot mode or extent differs')
        require(len(row['sha256']) == 64 and all(c in '0123456789abcdef' for c in row['sha256']),
                'invalid payload digest')
        if row['sha256'] in blobs:
            require(blobs[row['sha256']] == row['bytes'], 'same blob has inconsistent size')
        blobs[row['sha256']] = row['bytes']
        total += row['bytes']
    require(total == reference['total_source_bytes'] and total <= 2_097_152, 'unexpected source extent')
    payloads = {}
    with zipfile.ZipFile(io.BytesIO(raw_archive)) as archive:
        infos = archive.infolist()
        wanted = {'manifest.json'} | {'blobs/' + digest for digest in blobs}
        require(len(infos) == len(wanted) and {i.filename for i in infos} == wanted, 'archive inventory differs')
        require(all(stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG) and not i.is_dir()
                    and i.file_size <= 1_048_576 for i in infos), 'unsupported archive member')
        manifest = archive.read('manifest.json')
        require(sha(manifest) == reference['archive']['manifest_sha256'], 'archived manifest differs')
        frozen = json.loads(manifest)
        require(frozen['source_commit'] == reference['source_commit']
                and frozen['source_tree'] == reference['source_tree']
                and frozen['candidate_prefix'] == reference['retired_prefix']
                and frozen['files'] == entries
                and frozen['total_bytes'] == total, 'archived source inventory differs')
        for digest, size in blobs.items():
            raw = archive.read('blobs/' + digest)
            require(len(raw) == size and sha(raw) == digest, 'archived source blob differs')
            payloads[digest] = raw
    for row in entries.values():
        raw = payloads[row['sha256']]
        require(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == row['git_blob'],
                'Git source blob identity differs')
    # Every member is checked before publishing any restored source.
    output.mkdir()
    for name, row in entries.items():
        raw = payloads[row['sha256']]
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        target.chmod(0o644)
    actual = sorted(p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file())
    require(actual == sorted(entries), 'restored source inventory differs')
    for name, row in entries.items():
        target = output / name
        require(target.is_file() and not target.is_symlink()
                and stat.S_IMODE(target.stat().st_mode) == 0o644
                and sha(target.read_bytes()) == row['sha256'], 'restored source verification failed')
    return {'restored_files': len(entries), 'restored_bytes': total,
            'unique_payloads': len(payloads), 'all_source_bytes_modes_and_git_blob_ids_verified': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path,
                        default=Path(__file__).with_name('research_source_snapshots.json'))
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(restore(args.manifest, args.archive, args.output), sort_keys=True))


if __name__ == '__main__':
    main()
