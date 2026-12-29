"""Enumerate positive local decisions and compare byte-for-byte with native snapshots."""
from pathlib import Path
import collections
import json
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from journal import CATALOG, NAMES, allowed, check, h, h64, pack, reference, revision


def paths(here=None, history=frozenset(), codes=''):
    if len(codes) == 5:
        yield codes
        return
    for name, candidate, after in allowed(here, history):
        new = history if after is None else history | {after}
        ch = str(NAMES.index(name) * 2 + candidate)
        yield from paths(after, new, codes + ch)


def rows_pins(fixtures):
    expected, _ = reference(fixtures)
    pins = []
    for tag in ('old', 'new'):
        rows = [dict(case=c, version=v, row=i, result=a) for (c, v, i), a in expected.items() if v == tag]
        check(len(rows) == 8, 'counts')
        pins.append(h(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()).hex())
    return pins


def replay(work, fixtures):
    records = [json.loads(line) for line in (work / 'traces.jsonl').read_text().splitlines()]
    check([r['trace'] for r in records] == sorted(paths()), 'all sequences')
    check(len(records) == 254, 'paths')
    ids = [bytes.fromhex(a['commitment']) for a in CATALOG]
    reference_rows = rows_pins(fixtures)
    counts = collections.Counter()
    receipts = set()
    policies = set()
    prefixes = set()
    echo = 0
    uses = collections.Counter()
    for record in records:
        path = record['trace']
        prior = bytes.fromhex(record['initial'])
        policy = prior[4:68]
        policies.add(policy)
        check(prior == revision(policy, 0, None, h64(b'TRNM/Cell/LocalAdoptionInitial/v1\0' + policy)), 'anchor')
        cur, history = None, set()
        check(len(record['states']) == len(path) == 5, 'length')
        for step, (s, row) in enumerate(zip(path, record['states'])):
            code = int(s)
            target = code % 2
            action = NAMES[code // 2]
            selected, = [a for name, idx, a in allowed(cur, history) if (name,idx) == (action,target)]
            key = f'local-trace-{path}-{step}'
            request = h(key.encode())
            check(request not in receipts, 'unique invocation')
            receipts.add(request)
            review_id = h64(f'numeric fixture / {key} / {ord(s)}'.encode())
            encoded = b'TAD1' + request + pack(len(prior),2) + prior + pack(code//2+1,1) + ids[target] + review_id
            single = h64(b'TRNM/Cell/CandidateEvidenceReferences/v1\0TCE1' + bytes(4))
            ev = h64(b'TRNM/Cell/LocalCandidateEvidenceSet/v1\0' + ids[target] + single)
            result = None if selected is None else ids[selected]
            option = b'\0' if selected is None else b'\1' + result
            hist = h64(b'TRNM/Cell/LocalAdoptionDecision/v1\0' + encoded + ev + option)
            after = revision(policy, step+1, result, hist)
            check(after.hex() == row['floor'], 'full historical state')
            check(row['echoes'] == step+1, 'receipt replay')
            echo += step+1
            if selected is None:
                check(row['use'] is None, 'unselected')
                uses['unselected'] += 1
            else:
                check(row['use'] == dict(index=selected, row_sha=reference_rows[selected],
                                        task=h(f'readout-{key}'.encode()).hex()), 'guarded numeric output')
                uses[['old', 'new'][selected]] += 1
                history.add(selected)
            cur = selected
            counts[action] += 1
            prefixes.add(path[:step+1])
            prior = after
    check(len(policies) == 1, 'policy')
    return dict(paths=len(records), distinct_prefixes=len(prefixes), revision_checks=len(receipts),
                receipt_replays=echo, selections=dict(uses), decisions=dict(counts),
                rows=8*(uses['old']+uses['new']), rows_sha256=reference_rows)


def run(binary, fixtures, work):
    work.mkdir(mode=0o700)
    with (work / 'catalog.txt').open('xb') as f:
        subprocess.run([binary.resolve(), 'catalog', fixtures.resolve()], cwd=work, stdout=f, check=True)
    check([json.loads(line) for line in (work / 'catalog.txt').read_text().splitlines()] == CATALOG, 'catalog')
    (work / 'paths.txt').write_text(''.join(k + '\n' for k in sorted(paths())))
    with (work / 'traces.jsonl').open('xb') as f:
        subprocess.run([binary.resolve(), 'enumerate', 'paths.txt', 'trials'], cwd=work, stdout=f, check=True)
    return replay(work, fixtures)


if __name__ == '__main__':
    if len(sys.argv) == 3:
        results = replay(Path(sys.argv[1]), Path(sys.argv[2]))
    elif len(sys.argv) == 4:
        results = run(*(Path(x) for x in sys.argv[1:]))
    else:
        raise SystemExit('pass EXE FIXTURES NEW_DIRECTORY or SAVED_RUN FIXTURES')
    print(json.dumps(results, indent=2, sort_keys=True))
