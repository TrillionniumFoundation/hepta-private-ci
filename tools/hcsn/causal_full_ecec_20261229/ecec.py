"""Pinned, content-complete ECEC audit. Treat every checked object as inert data."""
import hashlib
import json
from pathlib import Path
import sys
from collections import Counter

HERE = Path(__file__).resolve().parent
PREV = HERE.parent / 'causal_full_main_20261229'
OLD = 'a8119162d689c9b5ee950ff85bad29226a501c78'
NEW = 'ececf3c599e54097f38d7534880b8d00f95c1782'


def need(ok, what):
    if not ok:
        raise ValueError(what)


def load_prior():
    # These are the published review tools only. No audited revision is on sys.path.
    pin = (HERE / 'PRIOR.sha256').read_bytes()
    need(not PREV.is_symlink() and (PREV / 'SHA256SUMS').read_bytes() == pin, 'earlier manifest')
    for line in pin.decode().splitlines():
        h, name = line.split('  ')
        p = PREV / name
        need(name == Path(name).name and not p.is_symlink()
             and hashlib.sha256(p.read_bytes()).hexdigest() == h, 'earlier receipt: ' + name)
    sys.path.insert(0, str(PREV))
    import appended
    import scan
    need(appended.PIN == OLD, 'earlier tip')
    return appended, scan


def oid(t, b):
    return hashlib.sha1(t + b' %d\0' % len(b) + b).hexdigest()


def tree(entries):
    parts = []
    for mode, name, h in entries:
        raw = name.encode()
        kind = mode.lstrip('0').encode()
        pieces = kind + b' ' + raw + b'\0' + bytes.fromhex(h)
        parts.append((raw + (b'/' if kind == b'40000' else b''), pieces))
    need(len(entries) == len({name for m, name, h in entries}), 'duplicate tree path')
    return oid(b'tree', b''.join(body for key, body in sorted(parts)))


def identity(table, spec):
    """Recompute all directory objects bottom-up from content, modes and paths."""
    folders = {'': []}
    counts = Counter()
    listing = []
    modes = spec['nondefault']
    need(set(modes) <= set(table), 'unknown mode path')
    for p, (h, n) in table.items():
        need(not any(t in p for t in ('\x00', '\n', '\t')) and not set(p.split('/')) & {'', '.', '..'}, 'name')
        directory, _, leaf = p.rpartition('/')
        m = modes.get(p, '100644')
        need(m in {'100644', '100755', '120000'}, 'mode')
        folders.setdefault(directory, []).append((m, leaf, h))
        while directory:
            directory = directory.rpartition('/')[0]
            folders.setdefault(directory, [])
        if '/' in p:
            counts[p.split('/', 1)[0]] += 1
        listing.append('%s\t%d\t%s\n' % (h, n, p))
    for key in sorted((s for s in folders if s), key=lambda v: -v.count('/')):
        parent, _, leaf = key.rpartition('/')
        folders[parent].append(('040000', leaf, tree(folders[key])))
    direct = [(m, name, h) for m, name, h, n in spec['root']]
    need(sorted(direct) == sorted(folders['']), 'root directory identities')
    need(len(spec['counts']) == 23 and counts == spec['counts'], 'directory sizes')
    for m, name, h, n in spec['root']:
        if m != '040000':
            need(table[name] == (h, n), 'root file')
    return dict(root_tree=tree(direct), paths=len(table), directories=len(folders)-1,
                git_listing=hashlib.sha256(''.join(sorted(listing)).encode()).hexdigest())


def manifest():
    snap = json.loads((HERE / 'SNAPSHOT.json').read_bytes())
    rows = json.loads((HERE / 'PATCH.json').read_bytes())
    need(snap['old']['pin'] == OLD and snap['new']['pin'] == NEW, 'pins')
    need(len(rows) == len({r[0] for r in rows}) == 460 and rows == sorted(rows), 'delta paths')
    need(sum(h is not None for p, s, n, mode, h in rows) == 6, 'replacements')
    need(len({s for p, s, n, m, h in rows}) == 379, 'objects')
    for p, s, n, m, h in rows:
        need(n >= 0 and len(s) == 40 and bytes.fromhex(s).hex() == s, 'blob')
        need(snap['new']['nondefault'].get(p, '100644') == m, 'patch mode')
    return snap, rows


def incoming(cache, rows):
    files = {}
    need(cache.is_dir() and not cache.is_symlink(), 'delta cache')
    for p, s, n, m, h in rows:
        if s not in files:
            f = cache / s
            need(f.is_file() and not f.is_symlink() and f.resolve().parent == cache.resolve(), 'file: ' + s)
            raw = f.read_bytes()
            need(oid(b'blob', raw) == s, 'Git object: ' + s)
            files[s] = raw
        need(n == len(files[s]), 'length')
    return files


def report(archive, updates, recovered, extra212, delta):
    app, scan = load_prior()
    snap, rows = manifest()
    body = incoming(delta, rows)
    baseline = json.loads((PREV / 'A811.json').read_bytes())
    old, new, focused = {}, {}, set()
    replaced = {p: (s, h) for p, s, n, mode, h in rows if h is not None}
    # complete.complete() reads its recovery directory from argv[3].
    def stream():
        saved = sys.argv
        try:
            sys.argv = [saved[0], str(archive), str(updates), str(recovered), str(extra212)]
            for p, b in app.updated(archive, updates, extra212):
                need(p not in old, 'duplicate prior')
                h = oid(b'blob', b)
                old[p] = (h, len(b))
                if p in replaced:
                    s, previous = replaced[p]
                    need(h == previous and s != previous, 'replacement: ' + p)
                    b = body[s]
                yield p, b
        finally:
            sys.argv = saved
        need(set(replaced) <= set(old), 'missing replacement')
        for p, s, n, m, h in rows:
            if h is None:
                need(p not in old, 'addition exists')
                yield p, body[s]

    def gather():
        for p, b in stream():
            need(p not in new, 'duplicate result')
            new[p] = (oid(b'blob', b), len(b))
            if 'hcsn' in p.lower() or (b'\0' not in b and b'hcsn' in b.lower()):
                focused.add(p)
            yield p, b

    out = scan.scan(gather())
    before = identity(old, snap['old'])
    after = identity(new, snap['new'])
    need(before['paths'] == 24129 and before['git_listing'] == app.LISTING == baseline['git_listing'], 'old listing')
    need(after['paths'] == out['paths'] == 24583 and after['git_listing'] == out['git_listing'], 'new listing')
    need(not (old.keys() - new.keys()) and len(new.keys() - old.keys()) == 454, 'path counts')
    need({p for p in old if old[p] != new[p]} == set(replaced), 'replacement set')
    need(out['problem'] is None, 'incomplete scan')
    del out['match']
    out.update(pin=NEW, focal_paths=len(focused), named_focal=sum('hcsn' in p.lower() for p in focused),
               other_focal=sorted(p for p in focused if 'hcsn' not in p.lower()))
    def count(word):
        def info(r):
            files = r['rs'][word]
            return [len(files), sum(len(lines) for path, lines in files)]
        return [info(baseline), info(out)]
    diff = dict(old=before, new=after, new_programs_run=0, added=454, replaced=len(replaced), removed=0,
                delta_paths=len(rows), delta_bytes=sum(r[2] for r in rows), delta_objects=len(body),
                distinct_delta_bytes=sum(map(len, body.values())),
                delta_dirs=dict(Counter(r[0].split('/')[0] for r in rows)),
                delta_focal=sum(r[0] in focused for r in rows),
                topics={w: [baseline['tags'].get(w, 0), out['tags'].get(w, 0)] for w in scan.TOPICS},
                rust_files_lines={word: count(word) for word in scan.WORDS})
    return out, diff


def main(argv):
    need(len(argv) == 6 or len(argv) == 7 and argv[6] == '--record', 'archive delta195 recovery400 extra212 extra460')
    output, diff = report(*map(Path, argv[1:6]))
    for name, data in [('ECEC.json', output), ('AUDIT.json', diff)]:
        raw = json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2) + '\n'
        path = HERE / name
        if len(argv) == 7:
            with path.open('x') as fp:
                fp.write(raw)
        need(path.read_text() == raw, 'replay: ' + name)
    print(json.dumps(diff, ensure_ascii=False, sort_keys=True))
    print({k:v for k,v in output.items() if k not in ('other_focal','first_path_outside_hcsn','rs','tags')})


if __name__ == '__main__':
    main(sys.argv)
