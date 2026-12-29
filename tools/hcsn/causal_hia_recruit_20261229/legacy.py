"""Read only the 51 already used Git blobs. Never execute the programs."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROWS = json.loads((HERE / 'LEGACY.json').read_bytes())


def need(test, why):
    if not test:
        raise ValueError(why)


def check_records(rows=ROWS):
    need(len(rows) == len({r['blob'] for r in rows}) == 51, 'roster')
    groups = ['development'] * 5 + ['HeptaBao'] * 14 + ['HeptaKernel'] * 32
    need([r['group'] for r in rows] == groups, 'groups')
    for i, r in enumerate(rows):
        o = r['offsets']
        need(all(k % 385 == 0 and 0 <= k <= r['size'] - 385 for k in o), 'span')
        need(o == sorted(set(o)), 'order')
        if i < 5:
            need(o == list(range(0, r['size']-384, 385)), 'development')
        else:
            need(len(o) == 16, 'transfer')
    need(sum(r['size'] for r in rows) == 4564145, 'bytes')
    need(sum(len(r['offsets']) for r in rows) == 1413, 'windows')


def crosscheck(base):
    def prev(folder, name):
        return json.loads((base / ('causal_' + folder + '_20261229') / name).read_bytes())
    old = prev('crosslex', 'INPUTS.json')
    transfer = prev('hialex_transfer', 'SOURCES.json')['groups']
    out = []
    for r in old['development']:
        out.append(dict(group='development', repo=old['repo'], commit=old['commit'], blob=r['blob'],
                        size=r['size'], offsets=list(range(0, r['size']-384, 385))))
    for group in ['HeptaBao', 'HeptaKernel']:
        g = transfer[group]
        for r in g['files']:
            out.append(dict(group=group, repo=g['repo'], commit=g['commit'], blob=r['blob'],
                            size=r['bytes'], offsets=sorted(r['positions'])))
    need(out == ROWS, 'old source ledger mismatch')


def verify(row, raw):
    need(len(raw) == row['size'], 'byte count')
    oid = hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest()
    need(oid == row['blob'], 'wrong Git blob')
    return [raw[p:p+385] for p in row['offsets']]


def read_folder(folder):
    check_records()
    result = []
    for r in ROWS:
        p = folder / (r['blob'] + '.hepta')
        need(p.is_file() and not p.is_symlink(), 'missing old source')
        result.append(verify(r, p.read_bytes()))
    return result


def stage_old(stream, folder):
    """Optional restricted, short-lived staging of verified old windows for split transfers."""
    check_records()
    folder.mkdir(mode=0o700, exist_ok=True)
    need(not folder.is_symlink() and folder.parent == HERE, 'folder')
    known = {r['blob']: r for r in ROWS}
    items = json.load(stream)
    for oid, text in items.items():
        blocks = verify(known[oid], text.encode('utf-8'))
        with (folder / oid).open('xb') as f:
            f.write(b''.join(blocks))
    return len(items)
