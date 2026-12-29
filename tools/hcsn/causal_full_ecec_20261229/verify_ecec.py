"""Check frozen tree identities, counts, static anchor totals, and optionally the fresh blobs."""
from pathlib import Path
import json
import sys
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ecec import OLD, NEW, HERE, PREV, need, tree, manifest, incoming, load_prior

# GitHub Git database commits API, fetched separately from the Git trees.
ROOTS = {OLD: '5595fc7a1dfc86094605f5a4808268480f705cea',
         NEW: 'dfa1f05133c35ad89cf47a2bcdaa0a7a15ff9516'}


def verify(cache=None):
    app, scan = load_prior()
    spec, rows = manifest()
    report = json.loads((HERE / 'AUDIT.json').read_bytes())
    old = json.loads((PREV / 'A811.json').read_bytes())
    new = json.loads((HERE / 'ECEC.json').read_bytes())
    for kind, group in [('old', old), ('new', new)]:
        part = spec[kind]
        entries = [(m, p, h) for m, p, h, n in part['root']]
        need(group['pin'] == part['pin'], 'commit')
        need(tree(entries) == report[kind]['root_tree'] == ROOTS[group['pin']], 'commit tree')
        need(sum(part['counts'].values()) + sum(m != '040000' for m, p, h in entries)
             == group['paths'] == report[kind]['paths'], 'count')
        need(report[kind]['git_listing'] == group['git_listing'] and group['problem'] is None, 'listing')
        need(len(group['other_focal']) + group['named_focal'] == group['focal_paths'], 'focus')
    counts = Counter(p.split('/', 1)[0] for p, h, n, m, previous in rows if previous is None)
    before, after = spec['old']['counts'], spec['new']['counts']
    need(set(before) == set(after) and all(after[k] - before[k] == counts[k] for k in before), 'subtree delta')
    need(report['added'] == sum(counts.values()) == 454 and report['replaced'] == 6 and not report['removed'],
         'patch')
    need(report['delta_dirs'] == Counter(v[0].split('/', 1)[0] for v in rows), 'touched directories')
    need(report['delta_bytes'] == sum(r[2] for r in rows) == 6239410, 'patch size')
    for word in scan.WORDS:
        pairs = [[len(g['rs'][word]), sum(len(v) for p, v in g['rs'][word])] for g in (old, new)]
        need(pairs == report['rust_files_lines'][word], 'Rust counts')
    for topic in scan.TOPICS:
        need([old['tags'][topic], new['tags'][topic]] == report['topics'][topic], 'topic')
    if cache is not None:
        objects = incoming(cache, rows)
        need(sum(map(len, objects.values())) == report['distinct_delta_bytes'] == 5919094, 'cached bytes')
        paths = {p: [s, n] for p, s, n, m, h in rows}
        need(paths == json.loads((cache / 'sources.json').read_bytes()), 'private manifest')
        def focus(p):
            b = objects[paths[p][0]]
            return 'hcsn' in p.lower() or (b'\0' not in b and b'hcsn' in b.lower())
        need(sum(map(focus, paths)) == report['delta_focal'], 'new hits')
    print('verified', old['paths'], new['paths'], 'roots', 2, 'patch', len(rows),
          'cached_blobs', 0 if cache is None else len(objects))


if __name__ == '__main__':
    need(len(sys.argv) in [1, 2], '[extra460]')
    verify(Path(sys.argv[1]) if len(sys.argv) == 2 else None)
