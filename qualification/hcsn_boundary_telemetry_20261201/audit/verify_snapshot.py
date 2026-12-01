"""Replay the frozen full-ref delta and the main-tree payload audit. Python 3.10+, Git."""
import argparse
import collections
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PRIOR = 'c3d8073bf2d190c2c276642ba2e7b8643399d1af'
BEFORE = '978549db24bf0a352466b4b0bd95b0e50ec051f8'
PRIOR_DIR = 'qualification/hcsn_stopped_voltage_20261201/audit-refresh'
BEFORE_DIR = 'qualification/hcsn_indexed_ports_20261130/audit'
MARKER = re.compile(rb'hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk', re.I)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ids(values):
    return b''.join(value + b'\n' for value in sorted(values))


def assembled(refs):
    return b''.join(refs[name] + b'\t' + name + b'\n' for name in sorted(refs))


def apply_changes(refs, changes):
    updated = refs.copy()
    for name, previous, current in changes:
        key = name.encode()
        assert updated.get(key) == (previous.encode() if previous else None)
        if current:
            updated[key] = current.encode()
        else:
            del updated[key]
    return updated


def verify(repo):
    def git(*args, data=None, env=None):
        return subprocess.check_output(['git', '-C', str(repo), *args], input=data, env=env)

    def ensure(objects):
        listing = git('cat-file', '--batch-check=%(objectname) %(objecttype)', data=ids(objects),
                      env=dict(os.environ, GIT_NO_LAZY_FETCH='1'))
        missing = {line.split()[0] for line in listing.splitlines() if line.endswith(b' missing')}
        if missing:
            git('-c', 'gc.auto=0', '-c', 'fetch.negotiationAlgorithm=noop', '-c', 'fetch.unpackLimit=1',
                'fetch', '--no-tags', '--no-write-fetch-head', '--no-recurse-submodules',
                '--filter=blob:none', 'origin', '--stdin', data=ids(missing))

    def graph(refs):
        heads = ids(set(refs.values()))
        raw = git('rev-list', '--objects', '--no-object-names', '--stdin', '--missing=print', data=heads)
        objects = {line.lstrip(b'?') for line in raw.splitlines()}
        metadata = set(git('rev-list', '--objects', '--no-object-names', '--stdin',
                           '--filter=blob:none', data=heads).splitlines())
        assert metadata <= objects
        return metadata, objects - metadata

    def bodies(objects):
        with tempfile.TemporaryFile() as stream:
            stream.write(ids(objects))
            stream.seek(0)
            with subprocess.Popen(['git', '-C', str(repo), 'cat-file', '--batch'], stdin=stream,
                                  stdout=subprocess.PIPE) as proc:
                for expected in sorted(objects):
                    oid, kind, size = proc.stdout.readline().strip().split()
                    data = proc.stdout.read(int(size))
                    assert expected == oid and proc.stdout.read(1) == b'\n'
                    assert hashlib.sha1(kind + b' ' + size + b'\0' + data).hexdigest().encode() == oid
                    yield oid, kind, data
                assert proc.wait() == 0

    assert git('rev-parse', '--is-shallow-repository').strip() == b'false'
    ensure({PRIOR.encode(), BEFORE.encode()})
    previous_raw = gzip.decompress(b''.join(git('show', f'{BEFORE}:{BEFORE_DIR}/frozen-advertisement.tsv.gz.part00{i}')
                                             for i in (1, 2)))
    original = {name: oid for oid, name in (line.split(b'\t') for line in previous_raw.splitlines())}
    previous_delta = json.loads(git('show', f'{PRIOR}:{PRIOR_DIR}/refs-delta.json'))
    archive = json.loads(git('show', f'{PRIOR}:{PRIOR_DIR}/snapshot.json'))
    assert sha(previous_raw) == previous_delta['previous_sha256']
    previous = apply_changes(original, previous_delta['changes'])
    current = apply_changes(previous, json.loads((HERE / 'refs.json').read_text())['changes'])
    expected = json.loads((HERE / 'graph.json').read_text())
    assert sha(assembled(previous)) == previous_delta['current_sha256'] == expected['prior_refs_sha256']
    assert sha(assembled(current)) == expected['current_refs_sha256']
    assert [len(previous), len(current)] == [expected['prior_refs'], expected['current_refs']]
    ensure(set(previous.values()) | set(current.values()))
    old_meta, old_blobs = graph(previous)
    new_meta, new_blobs = graph(current)
    assert len(old_blobs) == archive['history']['distinct']
    assert len(old_meta) == sum(archive['metadata_by_type'].values())
    added, lost = new_blobs - old_blobs, old_blobs - new_blobs
    assert (len(added), len(lost)) == (expected['added_blobs'], expected['retired_blobs'])
    tree = git('ls-tree', '-rz', current[b'HEAD'])
    paths = collections.Counter()
    for line in tree.rstrip(b'\0').split(b'\0'):
        _, kind, oid = line.split(b'\t', 1)[0].split()
        assert kind == b'blob'
        paths[oid] += 1
    ensure(added | lost | paths.keys())
    delta_rows, metadata_rows = [], []
    sizes = collections.Counter()
    for oid, kind, data in bodies(added | lost):
        assert kind == b'blob'
        change = 'added' if oid in added else 'retired'
        sizes[change] += len(data)
        delta_rows.append([oid.decode(), change, len(data), sha(data),
                           b'\0' not in data and bool(MARKER.search(data))])
    assert sha((json.dumps(delta_rows, indent=2) + '\n').encode()) == expected['delta_blobs_sha256']
    assert archive['history']['bytes'] + sizes['added'] - sizes['retired'] == expected['distinct_bytes']
    assert len(new_blobs) == expected['current_history']
    types = collections.Counter(archive['metadata_by_type'])
    for oid, kind, data in bodies(new_meta - old_meta):
        types[kind.decode()] += 1
        metadata_rows.append([oid.decode(), kind.decode(), len(data), sha(data)])
    for _, kind, _ in bodies(old_meta - new_meta):
        types[kind.decode()] -= 1
    assert sha((json.dumps(metadata_rows, indent=2) + '\n').encode()) == expected['delta_metadata_sha256']
    assert types == expected['metadata_by_type']
    # Rebuild all independently hashed main payloads and the exact archived row order.
    main = json.loads((HERE / 'main.json').read_text())
    checksum = hashlib.sha256()
    distinct_bytes = path_bytes = 0
    for oid, kind, data in bodies(set(paths)):
        assert kind == b'blob'
        is_text = b'\0' not in data
        marker = int(is_text and bool(MARKER.search(data)))
        checksum.update(b'\t'.join([oid, str(len(data)).encode(), sha(data).encode(),
                                    str(int(is_text)).encode(), str(marker).encode()]) + b'\n')
        distinct_bytes += len(data)
        path_bytes += paths[oid] * len(data)
    assert current[b'HEAD'].decode() == main['commit']
    assert git('rev-parse', main['commit'] + '^{tree}').decode().strip() == main['tree']
    assert [sum(paths.values()), len(paths), distinct_bytes, path_bytes] == [
        main[k] for k in ('path_count','unique_blob_count','unique_blob_bytes','checked_out_path_bytes')]
    assert checksum.hexdigest() == main['ledger_sha256'] == archive['main']['row_sha256']
    print(json.dumps({'main': main, 'graph': expected}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('repository', type=Path, help='Nonshallow Git mirror with origin. Missing objects are fetched.')
    verify(parser.parse_args().repository)
