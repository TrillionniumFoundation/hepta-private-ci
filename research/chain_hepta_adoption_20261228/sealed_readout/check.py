"""Check the local Rust readout against the independently pinned Hepta case index."""
from pathlib import Path
from hashlib import sha256
from time import perf_counter_ns
import json
import subprocess
import sys

INDEX = '3224d37b9ef94dabdcc7b0d9ca8827947038382ad471ba00f31208db53a17f71'
ROOTS = {
    1: '2cf6981064c996e9563875de56ca6b38ac4dfcbe2126bfc46afe6cee86bfbd2d',
    2: '33b3e6b6e7540e5c43e321dea7ac4faa0bc9b68743f0a2caf4988595758d4ece',
}


def check(value, field):
    if not value:
        raise ValueError(field)


def reference(folder):
    source = (folder / 'CASES.json').read_bytes()
    check(sha256(source).hexdigest() == INDEX, 'index')
    expected = {}
    paths = {k: {'CASES.json': INDEX} for k in ROOTS}
    for case in json.loads(source)['cases']:
        for v, name in [(1, 'old'), (2, 'new')]:
            paths[v][case['frame_path']] = case['frame_sha256']
            spec, = [item for item in case['projections'] if item['name'] == name]
            paths[v][spec['path']] = spec['sha256']
            for i, q in enumerate(spec['expected_q24']):
                expected[case['name'], name, i] = dict(
                    q24=q, echo=q, negate=[-x for x in q], shared=True, cache=1)
    check(len(expected) == 16, 'case count')
    return expected, paths


def verify(record, phase, reverse, expected, paths):
    check(record['mode'] == phase and record['reversed'] == reverse, 'mode')
    check(record['after_evict'] == 103246, 'old residency')
    loads = record['loads']
    check([x['version'] for x in loads] == ([2, 1] if reverse else [1, 2]), 'order')
    total = [0] * 4
    for i, load in enumerate(loads):
        check(load['id'] == ROOTS[load['version']], 'closure')
        r = load['receipt']
        check([r['unique'], r['refs'], r['members']] == [[9, 9, 1], [13, 18, 2]][i], 'limits')
        check(r['resident'] == ([103246, 103260][int(reverse)] if not i else 150759), 'RAM')
        if phase == 'cold':
            f = r['fetch']
            check(f['served'] == f['attempts'] == [14, 9][i], 'connections')
            for j, name in enumerate(['attempts', 'chunks', 'bytes', 'rx']):
                total[j] += f[name]
        else:
            check(r['fetch'] is None, 'local reopen')
    check(total == ([23, 13, 150759, 153994] if phase == 'cold' else [0] * 4), 'network')
    tasks = record['tasks']
    check([t['version'] for t in tasks] == [1, 2, 1], 'version')
    check(len({t['task'] for t in tasks}) == 3, 'distinct tasks')
    for j, t in enumerate(tasks):
        v = t['version']
        check(t['revision'] == j + 1 and t['closure'] == ROOTS[v], 'selection')
        check(t['snapshot_files'] == len(t['consumed']) == 5, 'members')
        check(t['snapshot_bytes'] == [103246, 103260][v - 1], 'snapshot')
        check(sum(p['bytes'] for p in t['consumed']) == t['snapshot_bytes'], 'size')
        check({p['name']: p['sha256'] for p in t['consumed']} == paths[v], 'inputs')
        rows = {(r['case'], r['version'], r['row']): r['result'] for r in t['rows']}
        which = ['old', 'new'][v - 1]
        check(len(rows) == len(t['rows']) == 8, 'eight rows')
        check(rows == {k: a for k, a in expected.items() if k[1] == which}, 'Q24 output')
    return total


def main(binary, folder, output):
    exe = binary.resolve(strict=True)
    fixtures = folder.resolve(strict=True)
    expected, paths = reference(fixtures)
    output.mkdir()
    summary = {}
    with (output / 'publish.txt').open('xb') as f:
        subprocess.run([exe, 'publish', fixtures], cwd=output, stdout=f, check=True)
    for order in ('forward', 'reverse'):
        for mode in ('cold', 'cache'):
            key = order + '-' + mode
            start = perf_counter_ns()
            r = subprocess.run([exe, mode, order + '.sqlite', order], cwd=output, capture_output=True)
            elapsed = (perf_counter_ns() - start) // 1000
            (output / (key + '.stderr')).write_bytes(r.stderr)
            (output / (key + '.json')).write_bytes(r.stdout)
            r.check_returncode()
            doc = json.loads(r.stdout)
            traffic = verify(doc, mode, order == 'reverse', expected, paths)
            summary[key] = dict(rows=24, sealed_bytes=sum(t['snapshot_bytes'] for t in doc['tasks']),
                                network=traffic, elapsed_us=elapsed)
    print(json.dumps(summary, sort_keys=True, indent=2))


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit('pass executable, fixture directory and a new output directory')
    main(*(Path(a) for a in sys.argv[1:]))

