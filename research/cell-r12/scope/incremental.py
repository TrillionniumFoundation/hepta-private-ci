"""Inventory all changed ordinary branch tips after the fixed R11 snapshot.

This is an object inventory and literal source scan, not a claim of semantic
review of every line. HIA-named refs are recorded but never fetched as roots.
"""
import argparse
import collections
import csv
import gzip
import hashlib
import io
import json
import subprocess
import concurrent.futures
import urllib.parse
import urllib.request
from pathlib import Path
from table import read_table, write_table

HERE = Path(__file__).resolve().parent
SUFFIXES = {'.rs', '.py', '.md', '.toml', '.hia', '.hepta'}
TERMS = (
    'CellFunctionalRoleV1', 'CellRoleV1', 'CellRoleTransitionV1',
    'RoleSplitMetricAdmissionV1', 'RoleSplitAdmissionV1',
    'CellStateSplitPlanV1', 'CellSplitV1', 'AgentdSharedReplayHostV1',
    'refresh_native_terminal', 'NativeCaptureCommitIntent',
    'SharedEncoder', 'MAX_INPUT_FEATURES',
)


def git(*args, data=None):
    return subprocess.check_output(['git', '--no-replace-objects', '--no-lazy-fetch', *args], input=data)


def refs(path):
    text = gzip.decompress(path.read_bytes()).decode() if path.suffix == '.gz' else path.read_text()
    rows = [line.split() for line in text.splitlines()]
    result = {ref.removeprefix('refs/heads/'): sha for sha, ref in rows}
    assert len(rows) == len(result)
    return result


def sha256(path):
    data = path.read_bytes()
    return hashlib.sha256(gzip.decompress(data) if path.suffix == '.gz' else data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def csv_gz(path, header, rows):
    write_table(path, header, rows)


def verify_object(oid, kind, data):
    got = hashlib.sha1(f'{kind} {len(data)}\0'.encode() + data).hexdigest()
    assert got == oid, (oid, got)


def collect(old_path, new_path):
    old, new = refs(old_path), refs(new_path)
    added, removed = new.keys() - old.keys(), old.keys() - new.keys()
    changed = {k for k in old.keys() & new.keys() if old[k] != new[k]}
    selected = {k: new[k] for k in sorted(added | changed) if 'hia' not in k.lower()}
    rows = [[k, old.get(k, ''), new.get(k, ''), 'hia' in k.lower()]
            for k in sorted(added | removed | changed)]
    csv_gz(HERE / 'refs_delta.csv.gz', ['branch', 'r11', 'r12', 'reserved'], rows)
    commits = sorted(set(selected.values()))
    print(json.dumps({'ordinary_delta_heads': len(selected), 'commits': len(commits)}), flush=True)
    git('fetch', '--quiet', '--no-auto-maintenance', '--depth=1', '--no-tags',
        '--no-write-fetch-head', '--refmap=', '--no-recurse-submodules',
        '--filter=blob:none', 'origin', '--stdin',
        data=''.join(x + '\n' for x in commits).encode())
    roots = {}
    for oid in commits:
        content = git('cat-file', 'commit', oid)
        verify_object(oid, 'commit', content)
        roots[oid] = content.splitlines()[0][5:].decode()
    csv_gz(HERE / 'delta_heads.csv.gz', ['branch', 'sha', 'tree'],
           ([k, h, roots[h]] for k, h in selected.items()))
    parsed = {}
    pairs = collections.Counter()
    for branch, commit in selected.items():
        tree = roots[commit]
        if tree not in parsed:
            entries = []
            for row in git('ls-tree', '-rz', '--full-tree', tree).split(b'\0'):
                if not row:
                    continue
                header, path = row.split(b'\t', 1)
                mode, kind, oid = header.decode().split()
                entries.append((path.decode(), mode, kind, oid))
            parsed[tree] = entries
        pairs.update(parsed[tree])
    csv_gz(HERE / 'delta_files.csv.gz', ['path', 'mode', 'kind', 'oid', 'heads'],
           ([*row, n] for row, n in sorted(pairs.items())))
    main_tree = roots.get(new['main']) or git('rev-parse', new['main'] + '^{tree}').decode().strip()
    main_entries = parsed.get(main_tree)
    assert main_entries is not None, 'Current main must be included in delta inventory'
    csv_gz(HERE / 'main_files.csv.gz', ['path', 'mode', 'kind', 'oid'], sorted(main_entries))
    sources = collections.defaultdict(set)
    for path, mode, kind, oid in pairs:
        if kind == 'blob' and Path(path).suffix.lower() in SUFFIXES:
            sources[oid].add(path)
    csv_gz(HERE / 'source_paths.csv.gz', ['oid', 'path'],
           ([oid, path] for oid, paths in sorted(sources.items()) for path in sorted(paths)))
    report = {
        'schema': 'hepta-r12-incremental-inventory-v1',
        'new_snapshot_sha256': sha256(new_path),
        'old_snapshot_sha256': sha256(old_path),
        'old_heads': len(old), 'heads': len(new),
        'added_heads': len(added), 'removed_heads': len(removed),
        'changed_heads': len(changed),
        'reserved_heads': sum('hia' in k.lower() for k in new),
        'reserved_added': sum('hia' in k.lower() for k in added),
        'reserved_removed': sum('hia' in k.lower() for k in removed),
        'reserved_changed': sum('hia' in k.lower() for k in changed),
        'ordinary_delta_heads': len(selected), 'delta_commits': len(commits),
        'delta_root_trees': len(parsed), 'delta_file_occurrences': sum(pairs.values()),
        'delta_paths': len({row[0] for row in pairs}),
        'delta_blob_objects': len({row[3] for row in pairs if row[2] == 'blob'}),
        'source_objects': len(sources),
        'main_sha': new['main'], 'main_tree': main_tree,
        'main_paths': len(main_entries),
        'main_blobs': len({row[3] for row in main_entries if row[2] == 'blob'}),
        'main_suffixes': dict(sorted(collections.Counter(Path(row[0]).suffix.lower() for row in main_entries).items())),
    }
    write_json(HERE / 'inventory.json', report)
    print(json.dumps(report, ensure_ascii=False), flush=True)


def scan(transport):
    paths = collections.defaultdict(list)
    for row in read_table(HERE / 'source_paths.csv.gz'):
        paths[row['oid']].append(row['path'])
    oids = sorted(paths)
    # Explicit bounded batches avoid thousands of individual lazy requests.
    # Blob requests must not themselves be filtered out by blob:none.
    checked = git('cat-file', '--batch-check', data=''.join(x + '\n' for x in oids).encode())
    missing = [line.split()[0] for line in checked.splitlines() if line.endswith(b' missing')]
    print(json.dumps({'source_objects_missing': len(missing)}), flush=True)
    if transport == 'git':
        for start in range(0, len(missing), 750):
            git('fetch', '--quiet', '--no-auto-maintenance', '--no-tags',
                '--no-write-fetch-head', '--refmap=', '--no-recurse-submodules',
                'origin', '--stdin', data=b'\n'.join(missing[start:start + 750]) + b'\n')
            print(json.dumps({'fetched': min(start + 750, len(missing)), 'of': len(missing)}), flush=True)
    else:
        wanted = {x.decode() for x in missing}
        locations = {}
        with gzip.open(HERE / 'delta_heads.csv.gz', 'rt') as f:
            heads = list(csv.DictReader(f))
        for head in heads:
            if wanted <= locations.keys():
                break
            for row in git('ls-tree', '-rz', '--full-tree', head['tree']).split(b'\0'):
                if not row:
                    continue
                header, path = row.split(b'\t', 1)
                oid = header.decode().split()[2]
                if oid in wanted:
                    locations.setdefault(oid, (head['sha'], path.decode()))
        assert wanted == locations.keys()

        def download(oid):
            commit, path = locations[oid]
            url = ('https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/'
                   + commit + '/' + urllib.parse.quote(path, safe='/'))
            with urllib.request.urlopen(url, timeout=60) as response:
                raw = response.read()
            verify_object(oid, 'blob', raw)
            assert git('hash-object', '-w', '--stdin', data=raw).decode().strip() == oid
            return oid

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for index, oid in enumerate(pool.map(download, sorted(wanted)), 1):
                if index % 100 == 0 or index == len(wanted):
                    print(json.dumps({'verified_raw_objects': index, 'of': len(wanted)}), flush=True)
    p = subprocess.Popen(['git', '--no-replace-objects', '--no-lazy-fetch', 'cat-file', '--batch'],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    records, matches = [], []
    total_bytes = total_lines = 0
    for oid in oids:
        p.stdin.write((oid + '\n').encode())
        p.stdin.flush()
        header = p.stdout.readline().decode().split()
        assert len(header) == 3 and header[:2] == [oid, 'blob'], header
        length = int(header[2])
        content = p.stdout.read(length)
        assert len(content) == length and p.stdout.read(1) == b'\n'
        verify_object(oid, 'blob', content)
        lines = content.count(b'\n') + bool(content and not content.endswith(b'\n'))
        total_bytes += length
        total_lines += lines
        records.append([oid, length, lines, hashlib.sha256(content).hexdigest()])
        for term in TERMS:
            count = content.count(term.encode())
            if count:
                for path in paths[oid]:
                    matches.append([term, oid, path, count])
    p.stdin.close()
    assert p.wait() == 0
    csv_gz(HERE / 'sources.csv.gz', ['oid', 'bytes', 'lines', 'sha256'], records)
    csv_gz(HERE / 'identifiers.csv.gz', ['term', 'oid', 'path', 'occurrences'], sorted(matches))
    result = {'source_objects': len(oids), 'bytes': total_bytes, 'lines': total_lines,
              'missing_source_transport': transport, 'retrieved_missing_objects': len(missing),
              'terms': {term: len({row[1] for row in matches if row[0] == term}) for term in TERMS},
              'claim': 'literal occurrence inventory; not a call graph or semantic proof'}
    write_json(HERE / 'source_scan.json', result)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['collect', 'scan'])
    parser.add_argument('--old', type=Path)
    parser.add_argument('--new', type=Path, default=HERE / 'refs-20261214.tsv.gz')
    parser.add_argument('--source-transport', choices=['git', 'raw'], default='git')
    args = parser.parse_args()
    if args.phase == 'collect':
        assert args.old is not None
        collect(args.old, args.new)
    else:
        scan(args.source_transport)
