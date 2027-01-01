"""Reproduce five explicit local decisions and independently re-encode each receipt."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import check, reference

CATALOG = [{"closure":"c88aa7a0d47c422c573232e574460ee633eeef208725a3d78c3f7df5e4101375","commitment":"42d2b3c514799c53609d200c311337d87a06c252eae4ff0d4c14ea7c708973a70e6030e5bd95a74c9b704c600ce306ca7c6fbfefd6045a018ed9f06383b4fdf0","environment":"23e80fdd713b058ce1b6985308a44aec057e5cb2dd4f65fce7d3717f655fabdd","root":"30dbac76bccfcb251b90b2f1a490f701e220ec329bd96a36dc65aabf83afbff8","v":1,"wire_bytes":3584},{"closure":"5c4fc2012edc56028bc8130ed484a19a1874a8fec66cbee3068509cd83ca74be","commitment":"1ae253cff19011071277589a53eb493666ae6f9494892679900205a39e1aca4354729761206a7d996d51e16acfa51ae389e840d0ec4a4950f11aeef7b984a799","environment":"23e80fdd713b058ce1b6985308a44aec057e5cb2dd4f65fce7d3717f655fabdd","root":"0a828c17c21b6a66488ef0ec1a0bcfd05badd830d56e29aeb6a3626d5b8e1b64","v":2,"wire_bytes":3616}]
NAMES = ['Adopt', 'Defer', 'Retain', 'Rollback']
STEPS = [('Adopt', 0), ('Defer', 1), ('Adopt', 1), ('Retain', 1), ('Rollback', 0)]


def h(x):
    return hashlib.sha256(x).digest()


def h64(x):
    return hashlib.sha512(x).digest()


def pack(n, width):
    return n.to_bytes(width, 'big')


def revision(policy, i, selected, history):
    choice = b'\x00' if selected is None else b'\x01' + selected
    return b'TAS1' + policy + pack(i, 8) + choice + history


def allowed(current, history):
    # This fixture has exactly two candidates. Only 0 is an origin.
    for op in NAMES:
        for candidate, parent in enumerate((None, 0)):
            if op == 'Adopt' and current == parent and current != candidate:
                yield op, candidate, candidate
            elif op == 'Defer' and current != candidate:
                yield op, candidate, current
            elif op == 'Retain' and current == candidate:
                yield op, candidate, current
            elif op == 'Rollback' and current is not None and current != candidate and candidate in history:
                yield op, candidate, candidate


def model():
    frontier = [(None, set(), [])]
    counts = []
    for depth in range(1, 6):
        nxt = []
        for current, history, trace in frontier:
            for op, candidate, after in allowed(current, history):
                if op in ('Retain', 'Defer'):
                    check(after == current, 'unchanged selection')
                if op == 'Rollback':
                    check(after in history and after != current, 'past choice')
                if op == 'Adopt':
                    check((current, candidate) in [(None, 0), (0, 1)], 'lineage')
                new = history | ({after} if after is not None else set())
                check(history <= new and (after is None or after in new), 'selection history')
                nxt.append((after, new, trace + [(op, candidate)]))
        frontier = nxt
        counts.append(len(nxt))
        check(all(len(t) == depth for c, s, t in frontier), 'depth')
    check(sum(t == STEPS for c, s, t in frontier) == 1, 'fixture trace')
    return counts


def check_files(readout, index, selected, expected, paths):
    meta = CATALOG[selected]
    v = selected + 1
    check(readout['selected'] == v and readout['closure'] == meta['closure'], 'active member')
    check(readout['env'] == meta['environment'], 'runtime declaration')
    check(readout['task'] == h(f'isolated-owner-readout-{index}'.encode()).hex(), 'task identity')
    check(readout['bytes'] == [129787, 129801][selected], 'two sealed closures')
    files = readout['files']
    check(len(files) == 5 and {f['name']: f['sha256'] for f in files} == paths[v], 'pinned readout')
    for item in files:
        check(item['declared'] == item['name'].replace('.old.', '.head.').replace('.new.', '.head.'), 'mapping')
    check(len({f['declared'] for f in files}) == 5, 'paths')
    check(sum(f['bytes'] for f in files) + 26541 == readout['bytes'], 'payload')
    rows = {(r['case'], r['version'], r['row']): r['result'] for r in readout['rows']}
    tag = ['old', 'new'][selected]
    check(len(readout['rows']) == 8 and rows == {k: r for k, r in expected.items() if k[1] == tag}, 'owner values')


def validate(folder, fixtures):
    expected, paths = reference(fixtures)
    check([json.loads(line) for line in (folder / 'catalog.txt').read_text().splitlines()] == CATALOG, 'catalog')
    ids = [bytes.fromhex(k['commitment']) for k in CATALOG]
    old = (folder / 'floor-0.bin').read_bytes()
    policy = old[4:68]
    check(len(policy) == 64 and any(policy), 'policy binding')
    check(old == revision(policy, 0, None, h64(b'TRNM/Cell/LocalAdoptionInitial/v1\0' + policy)), 'initial')
    current, history = None, set()
    trace = []
    for i, (op, target) in enumerate(STEPS):
        doc = json.loads((folder / f'step{i}.json').read_bytes())
        new, = [s for action, k, s in allowed(current, history) if (action, k) == (op, target)]
        selected = ids[new]
        req = h(f'qualification-action-{i}'.encode())
        review = h64(f'isolated readout qualification only / {i} / {op} / {ids[target].hex()} / {selected.hex()}'.encode())
        decision = b'TAD1' + req + pack(len(old), 2) + old + pack(NAMES.index(op)+1, 1) + ids[target] + review
        blank = h64(b'TRNM/Cell/CandidateEvidenceReferences/v1\0TCE1' + bytes(4))
        evidence = h64(b'TRNM/Cell/LocalCandidateEvidenceSet/v1\0' + ids[target] + blank)
        hist = h64(b'TRNM/Cell/LocalAdoptionDecision/v1\0' + decision + evidence + b'\x01' + selected)
        after = revision(policy, i+1, selected, hist)
        check(after == (folder / f'floor-{i+1}.bin').read_bytes(), 'exact snapshot')
        should = dict(revision=i+1, replayed=i+1, operation=op, request=req.hex(), review=review.hex(),
                      evidence_set=evidence.hex(), selected=selected.hex(), candidate=ids[target].hex(),
                      before_sha256=h(old).hex(), after_sha256=h(after).hex())
        for key, value in should.items():
            check(value == doc[key], key)
        check_files(doc['result'], i, new, expected, paths)
        check(len(doc['readback']) == 2 and len(doc['loads']) == 3, 'versions')
        for j, r in enumerate(doc['readback']):
            check(r == dict(version=j+1, commitment=ids[j].hex(), model_root=CATALOG[j]['root'],
                            env=CATALOG[j]['environment'], manifests=7, chunks=12, bytes=129787 + 14*j), 'scan')
        for j, r in enumerate(doc['loads']):
            check([r['resident'], r['unique'], r['refs']] == [[26541, 3, 3], [129787, 12, 12], [177300, 16, 21]][j], 'pool')
            if i == 0:
                f = r['fetch']
                check(f['attempts'] == f['served'] == [5, 14, 9][j], 'connections')
                check(f['bytes'] == [26541, 103246, 47513][j] and f['chunks'] == [3, 9, 4][j], 'fetch')
            else:
                check(r['fetch'] is None, 'local replay')
        current = new
        history.add(new)
        old = after
        trace.append([doc['revision'], op, 1+new, doc['replayed'], len(doc['result']['rows'])])
    return dict(abstract_prefix_counts=model(), actual=trace, terminal_sha256=h(old).hex())


def run(exe, fixtures, work):
    work.mkdir(mode=0o700)
    for args, dst in [(['catalog', fixtures.resolve()], 'catalog.txt')] + [
        (['decision', str(i)], f'step{i}.json') for i in range(5)
    ]:
        with (work / dst).open('xb') as out, (work / (dst + '.err')).open('xb') as err:
            subprocess.run([exe.resolve(), *args], cwd=work, stdout=out, stderr=err, check=True)
    return validate(work, fixtures)


if __name__ == '__main__':
    if len(sys.argv) == 3:
        report = validate(Path(sys.argv[1]), Path(sys.argv[2]))
    elif len(sys.argv) == 4:
        report = run(*(Path(p) for p in sys.argv[1:]))
    else:
        raise SystemExit('pass EXE FIXTURES NEW_OUTPUT, or EXISTING_OUTPUT FIXTURES')
    print(json.dumps(report, sort_keys=True, indent=2))
