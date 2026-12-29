"""Verify the frozen roots and directory coverage from exported public Git tree metadata."""
import argparse
import json
from pathlib import Path
import sys

from branch_audit import HERE, RECRUIT, audit, need, read
sys.path.insert(0, str(RECRUIT))
from rootcheck import tree_id


def from_export(folder, ref, recursive=False):
    path = folder / (ref + ('.recursive.json' if recursive else '.json'))
    need(path.is_file() and not path.is_symlink(), 'missing metadata export: ' + ref)
    data = json.loads(path.read_bytes())
    need(not data.get('truncated', True), 'incomplete export')
    return data['tree']


def canonical(rows):
    return tree_id([[r['mode'], r['path'], r['sha']] for r in rows])


def program_files(rows):
    return [[v['path'], v['sha'], v['size'], v['mode']] for v in rows
            if v['type'] == 'blob' and v['path'].endswith('.hepta')]


def verify(roots, scans, folder, include_recursive):
    audit(roots, scans)
    catalog = roots['catalog']
    commits = {head: root for group in roots['repositories'] for _, head, count, root in group['commits']}
    checked = 0
    for head, root in commits.items():
        entries = from_export(folder, head)
        need(root == canonical(entries), 'root ID: ' + head)
        n, ids, links, files = roots['roots'][root]
        need(n == len(entries) and sorted(catalog[i] for i in ids) ==
             sorted(t['sha'] for t in entries if t['mode'] == '040000'), 'tree membership')
        need(program_files(entries) == files and links == sum(t['mode'] == '160000' for t in entries), 'root')
        checked += 1
    recursive = 0
    if include_recursive:
        prior = json.loads((RECRUIT / 'TREES.json').read_bytes())
        old_rows = [[v[1], v[3], [], None, None, []] for p in prior['public'] for v in p['verified']]
        for s, n, _, links, extra, hits, *other in old_rows + scans['proof']:
            rows = from_export(folder, s, True)
            need(len(rows) == n and program_files(rows) == hits, 'recursive evidence: ' + s)
            if links is not None:
                need(sum(v['mode'] == '160000' for v in rows) == links, 'gitlinks')
                need(sum(v['type'] == 'blob' and v['path'].lower().endswith('.hepta') and
                         not v['path'].endswith('.hepta') for v in rows) == extra, 'case')
            recursive += 1
    return dict(roots=checked, recursive_receipts=recursive)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--recursive', action='store_true')
    a = p.parse_args()
    print(verify(read('ROOTS.json'), read('SCANS.json'), a.folder, a.recursive))
