#!/usr/bin/env python3
"""Verify and optionally unpack two fixed local evidence archives. Python 3.10+."""
import argparse
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
INDEX_SHA256 = 'f8fad58e76dfb0c454d14c62d81e45fe2c562b5098f75cddafe9da8c970d8baf'
PART = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,118}')


def need(condition, context):
    if not condition:
        raise ValueError(context)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(name, root=None):
    components = name.split('/')
    need(1 <= len(components) <= 10 and len(name) <= 400, 'path depth or length')
    for value in components:
        need(PART.fullmatch(value) and not value.endswith('.'), 'invalid path component')
    if root is None:
        need(len(components) == 1, 'unexpected input subdirectory')
    else:
        need(components[0] == root, 'unexpected archive root')
    return components


def local(name, limit=200_000):
    safe_name(name)
    path = HERE / name
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_size <= limit, 'input ' + name)
    with path.open('rb') as fd:
        current = os.fstat(fd.fileno())
        need(os.path.samestat(info, current), 'source changed ' + name)
        data = fd.read(limit + 1)
    need(len(data) == info.st_size, 'size changed ' + name)
    return data


def manifest(files):
    return ''.join(f'{digest(files[k])}  ./{k}\n' for k in sorted(files)).encode('ascii')


def restore_one(entry, inputs):
    raw_parts = []
    for seq, item in enumerate(entry['parts'], 1):
        name = item['file']
        need(name == entry['name'].removesuffix('.tar.gz') + f'.{seq:03}.b64', 'part order')
        data = inputs[name]
        need(len(data) == item['bytes'] and digest(data) == item['sha256'], name)
        compact = data.replace(b'\n', b'')
        part = base64.b64decode(compact, validate=True)
        need(len(part) == item['decoded_bytes'] and digest(part) == item['decoded_sha256'], 'decoded ' + name)
        b64 = base64.b64encode(part)
        need(data == b''.join(b64[i:i+96] + b'\n' for i in range(0, len(b64), 96)), 'encoding ' + name)
        raw_parts.append(part)
    archive = b''.join(raw_parts)
    need(len(archive) == entry['bytes'] and digest(archive) == entry['sha256'], 'whole gzip')
    with gzip.GzipFile(fileobj=io.BytesIO(archive), mode='rb') as stream:
        raw = stream.read(entry['tar_bytes'] + 1)
    need(len(raw) == entry['tar_bytes'] and digest(raw) == entry['tar_sha256'], 'whole tar')
    root = entry['root']
    files, dirs, seen = {}, set(), set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as bundle:
        for member in bundle:
            name = member.name
            parts = safe_name(name, root)
            need(name.casefold() not in seen and len(seen) < entry['members'], 'duplicate or excessive member')
            seen.add(name.casefold())
            need(len(parts) == 1 or '/'.join(parts[:-1]) in dirs, 'missing parent directory')
            need(not member.linkname and not member.sparse and not member.pax_headers, 'unexpected member metadata')
            if member.type == tarfile.DIRTYPE:
                need(member.size == 0 and member.mode in (0o700, 0o755), 'directory')
                dirs.add(name)
                continue
            need(member.type == tarfile.REGTYPE and member.mode == 0o644, 'only ordinary files allowed')
            need(len(parts) > 1 and 0 <= member.size <= 300_000, 'file size')
            stream = bundle.extractfile(member)
            need(stream is not None, 'file unavailable')
            with stream:
                body = stream.read(member.size + 1)
            need(len(body) == member.size, 'member size')
            files[name] = body
    need(len(seen) == entry['members'] and len(files) == entry['regular_files'], 'file count')
    need(sum(map(len, files.values())) == entry['content_bytes'], 'payload length')
    need({p for p in files if p.endswith('/SHA256SUMS')} == set(entry['manifests']), 'manifest coverage')
    for path, expected in entry['manifests'].items():
        prefix = path.removesuffix('SHA256SUMS')
        subset = {k[len(prefix):]: v for k, v in files.items() if k.startswith(prefix) and k != path}
        need(digest(files[path]) == expected and files[path] == manifest(subset), 'inner inventory ' + path)
    print(entry['name'], digest(archive), len(files), 'files verified', flush=True)
    return {entry['name']: archive, **files}, dirs


def results(files):
    """Reduce evidence already present in the two original bundles."""
    joint = json.loads(files['discovery124/joint131/verified.json'])
    storage = json.loads(files['disc137/summary.json'])
    need(joint['published'] == storage['commit'] and joint['binary'] == storage['rust_binary'], 'baseline mismatch')
    groups = json.loads(files['discovery124/budget.json'])
    cases = [c for v in groups.values() for c in v['cases']]
    rows = [e for c in cases for e in c['rows']]
    observations = {}
    for device in ('desktop', 'rog'):
        data = json.loads(files['discovery124/floor-final/summary-' + device + '.json'])
        observations[device] = {
            'tree': data['tree'],
            'ordered_attempts': [[e['label'], e['rc']] for e in data['paired']],
            'other_exit_codes': {k: v['rc'] for k, v in data['other'].items()},
        }
    return {
        'blocker': 'B06', 'production_acceptance': False,
        'fixed_tree_rog': {'commit': joint['published'], 'tree': joint['candidate'], 'passed': joint['passed']},
        'prior_tree_comparison': observations,
        'traced_exchanges': {
            'trials': len(cases), 'exchanges': len(rows), 'complete': sum(e['caller'] == 'ok' for e in rows),
            'incomplete': sum(e['caller'] != 'ok' for e in rows), 'sync_traces': sum('sync_calls_ns' in e for e in rows),
        },
        'storage': {
            'rust_tests': storage['rust_cases'],
            'first_publication_sync_ns': storage['first_announcement_sync_ns'],
            'projection_cases': {tag: len(storage[tag]['cases']) for tag in ['matA', 'replay']},
            'options': storage['storage_options'],
            'eligible_replacements': storage['eligible_replacements'],
        },
    }


def validate():
    index = local('archives.json')
    need(digest(index) == INDEX_SHA256, 'unexpected archive inventory')
    entries = json.loads(index)['archives']
    names = ['README.md', 'unpack.py', 'archives.json', 'results.json']
    names += [p['file'] for a in entries for p in a['parts']]
    inputs = {name: local(name) for name in names}
    need(len(names) == len(inputs) and local('SHA256SUMS') == manifest(inputs), 'outer inventory')
    files, dirs = {}, set()
    for entry in entries:
        payload, folders = restore_one(entry, inputs)
        need((files.keys() | dirs).isdisjoint(payload.keys() | folders), 'archive overlap')
        files.update(payload)
        dirs.update(folders)
    need(json.loads(inputs['results.json']) == results(files), 'results summary')
    return files, dirs


def materialize(output, files, dirs):
    # Only create an absent destination and fresh descendants. No tar extraction API.
    for name in sorted(dirs, key=lambda k: (k.count('/'), k)):
        (output / name).mkdir(mode=0o700)
    for name, data in files.items():
        path = output / name
        need(path.resolve(strict=False).is_relative_to(output), 'outside destination')
        with path.open('xb') as handle:
            handle.write(data)
        need(path.read_bytes() == data, 'write verification ' + name)


def check(output):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_') and k not in ('BASH_ENV', 'ENV')}
    subprocess.run(['bash','check.sh'], cwd=output / 'discovery124', env=env, check=True)
    for flags in ('-IB', '-IBO'):
        subprocess.run([sys.executable, flags, 'verify.py', '--check'], cwd=output / 'disc137', env=env, check=True)
    print('Both offline rechecks passed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='new directory in an existing parent')
    parser.add_argument('--recheck', action='store_true', help='also run the two fixed offline verifiers')
    args = parser.parse_args()
    files, dirs = validate()
    if args.output is not None:
        need('..' not in args.output.parts and args.output.name not in ('','.','..'), 'destination')
        parent = args.output.parent.resolve(strict=True)
        need(parent == args.output.parent.absolute() and parent.is_dir(), 'choose an existing, direct destination parent')
        output = parent / args.output.name
        output.mkdir(mode=0o700, exist_ok=False)
        materialize(output, files, dirs)
        if args.recheck:
            check(output)
    elif args.recheck:
        with tempfile.TemporaryDirectory(prefix='discovery-recheck-') as tmp:
            output = Path(tmp).resolve()
            materialize(output, files, dirs)
            check(output)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, tarfile.TarError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
