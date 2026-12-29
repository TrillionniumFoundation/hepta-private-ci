"""Static update by 106 new paths after ECEC, reusing the original stream and search terms."""
import json
from pathlib import Path
import hashlib
import sys

HERE = Path(__file__).resolve().parent
PREV = HERE.parent / 'causal_full_ecec_20261229'
PIN = '08224d23147d45716c604c9da0f314483bba46b7'
PREVIOUS = '7d919d18024283d0298e0242f435e0ffa31de113b2054dff17d83460763f18ab'
TREE = 'a4c55c3fabf4aeff11c530c5858dd8201ff84fa1'


def require(ok, what):
    if not ok:
        raise ValueError(what)


def prior():
    checks = (PREV / 'SHA256SUMS').read_bytes()
    require(hashlib.sha256(checks).hexdigest() == PREVIOUS, 'ecec manifest')
    for line in checks.decode().splitlines():
        h, name = line.split('  ')
        require(name == Path(name).name and hashlib.sha256((PREV / name).read_bytes()).hexdigest() == h, name)
    sys.path.insert(0, str(PREV))
    import ecec
    return ecec


def run(args):
    require(len(args) == 7 or len(args) == 8 and args[-1] == '--record', 'six input paths')
    archive, updates, recovery, extra, bundle, add = map(Path, args[1:7])
    # The pinned recovery helper reads argv[3] if the archive is incomplete.
    require(Path(sys.argv[3]) == recovery, 'recovery argument')
    lib = prior()
    app, scan = lib.load_prior()
    previous, patch = lib.manifest()
    latest = json.loads((HERE / 'TIP.json').read_bytes())
    require(latest['pin'] == PIN, 'new tip')
    plus = json.loads((HERE / 'PLUS.json').read_bytes())
    require(len(plus) == 106 and len({h for h, n in plus.values()}) == 101, 'additions')
    older = lib.incoming(bundle, patch)
    newer = lib.incoming(add, [(p, h, n, '', None) for p, (h, n) in plus.items()])
    replacement = {p: (s, h) for p, s, _, _, h in patch if h is not None}
    before, old, new = {}, {}, {}
    def original():
        for p, b in app.updated(archive, updates, extra):
            digest = lib.oid(b'blob', b)
            require(p not in before, 'duplicate')
            before[p] = (digest, len(b))
            if p in replacement:
                h, was = replacement[p]
                require(digest == was, p)
                b = older[h]
            yield p, b
        require(set(replacement) <= set(before), 'replacements')
        for p, h, _, _, was in patch:
            if was is None:
                require(p not in before, 'ecec addition')
                yield p, older[h]
    def all_rows():
        for p, b in original():
            old[p] = (lib.oid(b'blob', b), len(b))
            yield p, b
        for p, (h, n) in plus.items():
            require(p not in old, 'replacement in append')
            yield p, newer[h]
    focus = set()
    def gather():
        for p, b in all_rows():
            new[p] = (lib.oid(b'blob', b), len(b))
            if 'hcsn' in p.lower() or (b'\0' not in b and b'hcsn' in b.lower()):
                focus.add(p)
            yield p, b
    out = scan.scan(gather())
    audit = json.loads((PREV / 'AUDIT.json').read_bytes())
    for tag, table in [('old', before), ('new', old)]:
        require(lib.identity(table, previous[tag]) == audit[tag], 'prior tree ' + tag)
    result = lib.identity(new, latest)
    require(result['root_tree'] == TREE and result['paths'] == out['paths'] == 24689
            and result['git_listing'] == out['git_listing'], 'new full tree')
    old_report = json.loads((PREV / 'ECEC.json').read_bytes())
    require(out['rs'] == old_report['rs'] and out['rs_all_sha256'] == old_report['rs_all_sha256'], 'Rust')
    del out['match']
    out.update(pin=PIN, focal_paths=len(focus), named_focal=sum('hcsn' in p.lower() for p in focus),
               other_focal=sorted(p for p in focus if 'hcsn' not in p.lower()), root_tree=TREE,
               added_focal=sum(p in focus for p in plus), added_bytes=sum(n for h, n in plus.values()),
               distinct_added_bytes=sum(map(len, newer.values())))
    raw = json.dumps(out, sort_keys=True, indent=2, ensure_ascii=False) + '\n'
    dest = HERE / 'MAIN.json'
    if len(args) == 8:
        with dest.open('x') as f:
            f.write(raw)
    require(dest.read_text() == raw, 'replay')
    print({k: v for k, v in out.items() if k not in ('rs', 'other_focal', 'first_path_outside_hcsn')})


if __name__ == '__main__':
    run(sys.argv)
