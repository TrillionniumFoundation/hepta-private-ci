"""Reproduce the pinned history delta using Git and Python 3.10+ only."""
import argparse
import collections
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

BASE = '978549db24bf0a352466b4b0bd95b0e50ec051f8'
BASE_DIR = 'qualification/hcsn_indexed_ports_20261130/audit'
REPO_URL = 'https://github.com/TrillionniumFoundation/hepta-private-ci.git'
MARKER = re.compile(rb'hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk', re.I)
TOPICS = {key: re.compile(pattern, re.I) for key, pattern in {
    'free_boundary': rb'free[-_ ]boundar|smooth[-_ ]past|value[-_ ]matching',
    'biological_dynamics': rb'first[-_ ]passage|integrate[-_ ]and[-_ ]fire|refractory|spike[-_ ]tim',
    'weight_edit': rb'AlphaEdit|StableEdit|weight[-_ ]edit|model[-_ ]edit|direct[-_ ]weight',
    'sequence_models': rb'spiking neural|spiking network|\btransformers?\b|multimodal encoder',
}.items()}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args, data=None):
    return subprocess.check_output(['git', '-C', str(repo), *args], input=data)


def oid_lines(values):
    return b''.join(v + b'\n' for v in sorted(values))


def fetch(repo, ids):
    if ids:
        git(repo, '-c', 'gc.auto=0', '-c', 'fetch.negotiationAlgorithm=noop', '-c', 'fetch.unpackLimit=1', 'fetch', '--no-tags', '--no-write-fetch-head', '--no-recurse-submodules', '--filter=blob:none', 'origin', '--stdin', data=oid_lines(ids))


def graph(repo, roots):
    args = ['rev-list', '--objects', '--no-object-names', '--stdin']
    raw = git(repo, *args, '--missing=print', data=oid_lines(roots))
    all_ids = {value.lstrip(b'?') for value in raw.splitlines()}
    meta_ids = set(git(repo, *args, '--filter=blob:none', data=oid_lines(roots)).splitlines())
    assert meta_ids <= all_ids
    return meta_ids, all_ids - meta_ids


def read_objects(repo, ids):
    with tempfile.TemporaryFile() as requests:
        requests.write(oid_lines(ids)); requests.seek(0)
        with subprocess.Popen(['git', '-C', str(repo), 'cat-file', '--batch'], stdin=requests, stdout=subprocess.PIPE) as proc:
            for oid in sorted(ids):
                header = proc.stdout.readline().rstrip().split()
                assert len(header) == 3 and header[0] == oid, header
                _, kind, size = header
                raw = proc.stdout.read(int(size))
                assert len(raw) == int(size) and proc.stdout.read(1) == b'\n'
                git_hash = hashlib.sha1(kind + b' ' + size + b'\0')
                git_hash.update(raw)
                assert git_hash.hexdigest().encode() == oid, oid
                yield oid, kind, raw
            assert proc.wait() == 0


def rows_for_blobs(repo, ids, names, with_topics):
    ledger = bytearray(); scanned = []; hits = collections.Counter(); size = 0; lfs = 0
    for oid, kind, raw in read_objects(repo, ids):
        assert kind == b'blob'
        size += len(raw)
        is_text = b'\0' not in raw
        marker = is_text and bool(MARKER.search(raw))
        hits['hcsn'] += marker
        ledger.extend(b'\t'.join((oid, str(len(raw)).encode(), sha(raw).encode(), str(int(is_text)).encode(), str(int(marker)).encode())) + b'\n')
        lfs += raw.startswith(b'version https://git-lfs.github.com/spec/v1')
        if with_topics and is_text:
            flags = [k for k, rex in TOPICS.items() if rex.search(raw)]
            hits.update(flags)
            if flags or marker:
                scanned.append([oid.decode(), names.get(oid, b'').decode('utf8', 'backslashreplace'), flags + (['hcsn'] if marker else [])])
    return bytes(ledger), scanned, dict(blobs=len(ids), bytes=size, topics=dict(hits), lfs_pointers=lfs, row_sha256=sha(ledger))


def save_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + '\n')


def write_gzip(path, payload):
    # Using fileobj and an empty filename keeps gzip headers independent of the output path.
    with path.open('wb') as stream, gzip.GzipFile(filename='', mode='wb', fileobj=stream, compresslevel=9, mtime=0) as zipped:
        zipped.write(payload)


def run(args):
    config = json.loads(args.delta.read_text()); repo = args.graph; dest = args.out; dest.mkdir(parents=True, exist_ok=True)
    if not repo.exists():
        subprocess.run(['git', 'init', '--bare', '--quiet', str(repo)], check=True)
        git(repo, 'remote', 'add', 'origin', REPO_URL)
        git(repo, 'config', 'remote.origin.promisor', 'true')
        git(repo, 'config', 'remote.origin.partialclonefilter', 'blob:none')
    assert git(repo, 'rev-parse', '--is-shallow-repository').strip() == b'false'
    if args.fetch:
        fetch(repo, {BASE.encode()})
    def prior_file(name):
        return git(repo, 'show', f'{BASE}:{BASE_DIR}/{name}')
    original = gzip.decompress(b''.join(prior_file(f'frozen-advertisement.tsv.gz.part00{i}') for i in (1,2)))
    receipt = json.loads(prior_file('COMPLETE.json'))
    assert sha(original) == config['previous_sha256'] == receipt['advertisement_sha256']
    old = {name: oid for oid, name in (l.split(b'\t') for l in original.splitlines())}; new = old.copy()
    for name, before, after in config['changes']:
        name = name.encode(); assert new.get(name) == (before.encode() if before else None)
        if after is None: del new[name]
        else: new[name] = after.encode()
    assembled = b''.join(new[n] + b'\t' + n + b'\n' for n in sorted(new))
    assert sha(assembled) == config['current_sha256']
    if args.fetch:
        fetch(repo, set(old.values()) | set(new.values()))
    old_meta, old_bodies = graph(repo, set(old.values())); new_meta, new_bodies = graph(repo, set(new.values()))
    assert len(old_meta) == sum(receipt['metadata_by_type'].values()) and len(old_bodies) == receipt['history']['distinct']
    assert not old_bodies - new_bodies  # old receipt's byte total can be carried forward exactly
    novel = new_bodies - old_bodies
    main_tree = git(repo, 'ls-tree', '-r', '-z', new[b'HEAD'])
    main_paths = {} ; main_n = 0
    for line in main_tree.rstrip(b'\0').split(b'\0'):
        head, path = line.split(b'\t',1); _, kind, oid = head.split()
        assert kind == b'blob'; main_paths[oid] = path; main_n += 1
    if args.fetch:
        fetch(repo, novel | set(main_paths))
    names = {}
    for row in git(repo, 'rev-list', '--objects', '--missing=allow-any', '--stdin', data=oid_lines(set(new.values()))).splitlines():
        oid, _, path = row.partition(b' ')
        if oid in novel: names[oid] = path
    assert set(names) == novel
    ledger, topics, changes = rows_for_blobs(repo, novel, names, True)
    write_gzip(dest/'new-blobs.tsv.gz',ledger)
    write_gzip(dest/'new-topic-paths.json.gz',json.dumps(topics,ensure_ascii=False,separators=(',',':')).encode())
    main_ledger, _, main = rows_for_blobs(repo, set(main_paths), main_paths, False)
    main['paths'] = main_n; main['commit'] = new[b'HEAD'].decode(); main['tree'] = git(repo,'rev-parse',main['commit']+'^{tree}').decode().strip()
    main_rows = main_ledger.splitlines(keepends=True)
    for first in range(0, len(main_rows), 5500):
        write_gzip(dest / f'main-blobs-{first // 5500 + 1}.tsv.gz', b''.join(main_rows[first:first + 5500]))
    metadata = hashlib.sha256(); kinds = collections.Counter(); gitlinks = set()
    for oid, kind, raw in read_objects(repo, new_meta):
        metadata.update(b'\t'.join((oid,kind,str(len(raw)).encode(),sha(raw).encode())) + b'\n'); kinds[kind.decode()] += 1
        if kind == b'tree':
            cur=0
            while cur < len(raw):
                space=raw.index(b' ',cur); end=raw.index(b'\0',space); target=raw[end+1:end+21]
                if raw[cur:space]==b'160000': gitlinks.add(target.hex())
                cur=end+21
    total_topics = dict(receipt['additional_topic_counts']); total_topics['hcsn'] = receipt['history']['hcsn_marker_objects']
    for k,v in changes['topics'].items(): total_topics[k] = total_topics.get(k,0)+v
    summary = dict(previous_refs=len(old), current_refs=len(new), new_metadata=len(new_meta-old_meta), retired_metadata=len(old_meta-new_meta), metadata_by_type=dict(kinds), metadata_row_sha256=metadata.hexdigest(), gitlink_targets=sorted(gitlinks), main=main, delta=changes, history=dict(distinct=len(new_bodies), bytes=receipt['history']['bytes']+changes['bytes'], topics=total_topics, retired_blobs=len(old_bodies-new_bodies), lfs_pointers=receipt['lfs_pointers']+changes['lfs_pointers'], prior_history_row_sha256=receipt['history']['row_sha256']))
    save_json(dest/'snapshot.json',summary)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--graph', type=Path,required=True); parser.add_argument('--delta', type=Path,default=Path(__file__).with_name('refs-delta.json'))
    parser.add_argument('--out',type=Path,required=True);parser.add_argument('--fetch',action='store_true')
    run(parser.parse_args())
