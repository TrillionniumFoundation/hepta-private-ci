"""Check the pinned main increment, manifest and optional Git object store."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path
import re
import subprocess
import struct
from fractions import Fraction

from route_delta import HERE, require, sha, snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--git', type=Path)
    opts = parser.parse_args()
    report = json.loads((HERE/'route_inventory.json').read_bytes())
    first = json.loads((HERE/'route_delta.json').read_bytes())
    src, tip = report['prior'], report['target']
    require(first['main_commits'][-1] == src, 'parent')
    old, new = [(HERE/f'route_{s}.tsv').read_bytes() for s in ('delta', 'inventory')]
    require(sha(old) == first['table_sha256'] and sha(new) == report['sha256'], 'tables')
    entries = list(csv.DictReader(io.StringIO(new.decode()), delimiter='\t'))
    by_path = {v['path']: v for v in entries}
    require(len(by_path) == len(entries) == report['changes'] == 252, 'paths')
    require(sum(int(r['bytes']) for r in entries) == report['bytes'], 'sizes')
    for k in ('added', 'modified'):
        require(sum(r['status'] == k for r in entries) == report[k], 'status')
    for r in entries:
        require(re.fullmatch('[a-f0-9]{40}', r['git_blob']) and
                re.fullmatch('[a-f0-9]{64}', r['sha256']), 'identity')
    nd = report['publication']
    pub = {p[len(nd):]: v for p, v in by_path.items() if p.startswith(nd)}
    originals = [r for k, r in pub.items() if k.startswith('originals/')]
    require(len(pub) == report['ndu_files'] and len(originals) == report['ndu_originals']
            and sum(int(r['bytes']) for r in originals) == report['ndu_original_bytes'], 'dyadic')

    def read(*args):
        return subprocess.check_output(['git', '-C', str(opts.git), *args])

    if opts.git:
        raw = read('diff', '--name-only', '--no-renames', '-z', src, tip)
        require({p.decode() for p in raw.split(b'\0') if p} == set(by_path), 'diff')
        require(int(read('rev-list', '--count', src+'..'+tip)) == report['ahead'], 'count')
        for p, obj in by_path.items():
            ref = tip+':'+p
            require(read('rev-parse', ref).decode().strip() == obj['git_blob'], p)
            data = read('cat-file', 'blob', ref)
            require(len(data) == int(obj['bytes']) and sha(data) == obj['sha256'], p)
        man = json.loads(read('cat-file', 'blob', tip+':'+nd+'PUBLICATION_MANIFEST_V1.json'))
        require(len(man['paths']) == report['manifest_verified'], 'published size')
        require({r['path'] for r in man['paths']} == set(pub)-{'PUBLICATION_MANIFEST_V1.json'},
                'published paths')
        for v in man['paths']:
            require(all(str(v[k]) == pub[v['path']][k] for k in ('bytes', 'sha256', 'git_blob')),
                    'publication')
        accepted = json.loads(read('cat-file', 'blob', tip+':'+nd+'reviews/ROOT_ACTUAL_ACCEPTANCE_V1.json'))
        require(accepted['status'] == report['acceptance'] and
                accepted['claim_limits'] == report['claim_limits'], 'scope')
        path = tip+':tools/hcsn/window_task_edit_20261230_r3/'
        legacy = json.loads(read('cat-file', 'blob', path+'LEGACY_GUARD.json'))
        executed = json.loads(read('cat-file', 'blob', path+'RESULTS.json'))
        for rows, side in ((legacy['rows'], 0), (executed['task_guard']['rows'], 1)):
            require(len(rows) == 4, 'controls')
            for v in rows:
                change = Fraction(v['after_loss_interval'][side])-Fraction(v['before_loss_interval'][1-side])
                require(change == Fraction(v['loss_change_interval'][side])
                        and change*(1-2*side) > 0, 'control intervals')
        stored = read('cat-file', 'blob', path+'ADOPTED_PARAMETERS.npy')
        weights = [x for row in executed['adopted_parameters'] for x in row]
        require(stored[128:] == struct.pack('<20d', *weights) and
                sha(stored) == executed['adopted_sha256'], 'adopted weights')
        data = read('cat-file', 'blob', tip+':'+first['manifest']['path'])
    else:
        data = opts.manifest.read_bytes() if opts.manifest else None
    if data is not None:
        require(sha(data) == first['manifest']['sha256'], 'manifest')
        tree = {}
        for row in gzip.decompress(data).decode().splitlines():
            git, size, p = row.split('\t')
            require(p not in tree, p)
            tree[p] = (git, int(size))
        source = first['main_commits'][2]
        require(snapshot(tree) == first['normalized_inventory'][source], 'origin')
        for v in csv.DictReader(io.StringIO(old.decode()), delimiter='\t'):
            if v['side'] == 'main' and v['part3'] != '-':
                tree[v['path']] = (v['git_blob'], int(v['bytes']))
        require(snapshot(tree) == first['normalized_inventory'][src], 'prior')
        for p, v in by_path.items():
            require(v['status'] == ('modified' if p in tree else 'added'), p)
            tree[p] = (v['git_blob'], int(v['bytes']))
        current = snapshot(tree)
        require(all(current[k] == v for k, v in report['snapshot'].items()), 'snapshot')
        if opts.git:
            actual = {}
            for row in read('ls-tree', '-rlz', tip).split(b'\0'):
                if row:
                    head, p = row.split(b'\t', 1)
                    _, kind, git, size = head.split()
                    if kind == b'blob':
                        actual[p.decode()] = (git.decode(), int(size))
            require(actual == tree, 'ls-tree')
    print(json.dumps(dict(paths=len(by_path), bytes=report['bytes'],
                          full_tree=data is not None, git=bool(opts.git), ok=True)))


if __name__ == '__main__':
    main()
