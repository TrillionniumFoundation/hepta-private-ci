"""Verify the path ledger, reconstruct full counts, optionally re-read both Git tips."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent


def require(ok, name):
    if not ok:
        raise ValueError(name)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def snapshot(tree):
    paths = sorted(tree)
    selected = [p for p in paths if p.startswith('tools/hcsn/')]
    buf = hashlib.sha256()
    for p in paths:
        oid, size = tree[p]
        buf.update(f'{oid}\t{size}\t{p}\n'.encode())
    return dict(paths=len(paths), hcsn=len(selected),
                modules=len({p.split('/')[2] for p in selected if p.count('/') > 2}),
                hcsn_direct=[p for p in selected if p.count('/') == 2],
                bytes=sum(n for _, n in tree.values()), normalized_sha256=buf.hexdigest())


def verify(manifest=None, git=None):
    meta = json.loads((HERE/'route_delta.json').read_bytes())
    raw = (HERE/'route_delta.tsv').read_bytes()
    require(sha(raw) == meta['table_sha256'], 'ledger sha256')
    rows = list(csv.DictReader(io.StringIO(raw.decode()), delimiter='\t'))
    refs = meta['main_commits']
    end = refs[-1]
    require(len({(r['side'], r['path']) for r in rows}) == len(rows), 'overlap')
    require(set(r['side'] for r in rows) == {'main', 'branch'}, 'partitions')
    for side in ('main', 'branch'):
        selected = [r for r in rows if r['side'] == side]
        require(len(selected) == meta[side+'_paths'], side+' size')
        require(sum(int(r['bytes']) for r in selected) == meta[side+'_bytes'], side+' bytes')
        for r in selected:
            require(re.fullmatch('[a-f0-9]{40}', r['git_blob']) and
                    re.fullmatch('[a-f0-9]{64}', r['sha256']), r['path'])
            require(side == 'main' or r['path'].startswith(meta['branch_selection']), 'scope')
    main = [r for r in rows if r['side'] == 'main']
    for j, segment in enumerate(meta['segments'], 1):
        paths = [r for r in main if r['part'+str(j)] != '-']
        require(len(paths) == segment['files'] < 300, 'compare segment')

    def read(*args):
        return subprocess.check_output(['git', '-C', str(git), *args])

    if git:
        for j, segment in enumerate(meta['segments'], 1):
            a, b = segment['base'], segment['head']
            changed = read('diff', '--name-only', '--no-renames', '-z', a, b)
            names = {p.decode() for p in changed.split(b'\0') if p}
            require(names == {r['path'] for r in main if r['part'+str(j)] != '-'}, 'diff')
            require(int(read('rev-list', '--count', a+'..'+b)) == segment['ahead'], 'commits')
        for r in rows:
            tip = end if r['side'] == 'main' else meta['branch']
            obj = tip+':'+r['path']
            require(read('rev-parse', obj).decode().strip() == r['git_blob'], obj)
            b = read('cat-file', 'blob', obj)
            require(len(b) == int(r['bytes']) and sha(b) == r['sha256'], obj+' bytes')
        archive = read('cat-file', 'blob', end+':'+meta['manifest']['path'])
    elif manifest:
        archive = manifest.read_bytes()
    else:
        archive = None
    if archive is not None:
        require(sha(archive) == meta['manifest']['sha256'], 'full manifest')
        tree = {}
        for row in gzip.decompress(archive).decode().splitlines():
            oid, size, name = row.split('\t')
            require(name not in tree, 'duplicate')
            tree[name] = (oid, int(size))
        require(snapshot(tree) == meta['normalized_inventory'][refs[2]], 'source snapshot')
        for row in main:
            key = row['path']
            actual = (row['git_blob'], int(row['bytes']))
            if row['part3'] == '-':
                require(tree[key] == actual, key)
            else:
                require(row['part3'] == ('modified' if key in tree else 'added'), key)
                tree[key] = actual
        require(snapshot(tree) == meta['normalized_inventory'][end], 'reconstructed snapshot')
        if git:
            actual = {}
            for record in read('ls-tree', '-rlz', end).split(b'\0'):
                if not record:
                    continue
                head, name = record.split(b'\t', 1)
                mode, kind, oid, size = head.split()
                if kind == b'blob':
                    actual[name.decode()] = (oid.decode(), int(size))
            require(actual == tree, 'full target tree')
    return dict(path_counts=dict(Counter(r['side'] for r in rows)),
                table_sha256=meta['table_sha256'], full_manifest_replayed=archive is not None,
                checked_git_bytes=bool(git))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--manifest', type=Path)
    cli.add_argument('--git', type=Path, help='clone containing both exact Git tips')
    args = cli.parse_args()
    print(json.dumps(verify(args.manifest, args.git), sort_keys=True))
