"""Read the frozen branch census through Git. Scope and object hashing are independent of builds."""
import csv
import gzip
import hashlib
import json
import re
import subprocess as sp
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / 'decentralized-cell-learning-r13-20261212' / 'audit'
SUFFIX = set('rs py hia hepta md toml h hpp c cc cpp mjs cjs js ts tsx go sh proto sol cu java swift kt'.split())
TERMS = {
    'intake': rb'native_terminal|terminal_capture|trajectory|consent|external_agent',
    'cell': rb'CellHeadV1|HeadStatisticsV1|CellRole|SharedEncoder|hepta.neuron',
    'edge': rb'circuit|cell.edge|routing.graph|circuit.growth|cell.split',
    'editing': rb'weight.edit|rank.one|weight.space|cholesky|sherman.morrison',
    'withdrawal': rb'revocati|revok|withdrawal|retraction',
    'utility': rb'useful.work|usefulness|clustered|adoption|retained.panel|mixture.ledger',
    'chain': rb'reward.budget|work.scale|joint.consensus|nakamoto|chainwork',
    'hia': rb'hepta.hia|hia.runtime|hia.program|hia.native',
}
RX = {k: re.compile(v.lower()) for k, v in TERMS.items()}


def oid(*pieces):
    return hashlib.sha256(b''.join(pieces)).hexdigest()


def scan(repo, work, download=False):
    info = json.loads((work / (repo + '_summary.json')).read_text())
    git = ['git', '--no-lazy-fetch', '-C', repo]
    prior = {r['ref']: r['commit'] for r in csv.DictReader(gzip.open(BASE / (repo + '_tips.csv.gz'), 'rt'))}
    refs = {r['ref']: r['commit'] for r in csv.DictReader(gzip.open(work / (repo + '_tips.csv.gz'), 'rt'))}
    assert len(refs) == info['refs'] and refs['refs/heads/main'] == info['head']
    info['branch_delta'] = dict(added=len(refs.keys() - prior.keys()), removed=len(prior.keys() - refs.keys()),
                                moved=sum(refs[r] != prior[r] for r in refs.keys() & prior.keys()))
    files = {}
    main = {}
    for r in sp.check_output(git + ['ls-tree', '-rz', info['head']]).split(b'\0')[:-1]:
        h, p = r.split(b'\t', 1)
        main[p.decode()] = h.split()[2].decode()
    for r in csv.DictReader(gzip.open(work / (repo + '_index.csv.gz'), 'rt')):
        path = r['example_path']
        ext = path.rsplit('.', 1)[-1].lower()
        if ext in SUFFIX or (path in main and (repo == 'hepta' or not path.startswith('evidence/'))):
            files[r['oid']] = (path, ext)
    print(repo, len(files), 'objects selected', flush=True)
    keys = sorted(files)
    if download:
        missing = [r.split()[0] for r in sp.check_output(git + ['cat-file', '--batch-check'],
                    input=''.join(k+'\n' for k in keys).encode()).decode().splitlines() if r.endswith(' missing')]
        for i in range(0, len(missing), 3000):
            sp.run(['git', '-C', repo, '-c', 'fetch.negotiationAlgorithm=noop', 'fetch', '-q',
                    '--no-tags', '--no-write-fetch-head', '--no-auto-maintenance', '--stdin', 'origin'],
                   input=''.join(k+'\n' for k in missing[i:i+3000]).encode(), check=True)
            print('read', i, len(missing), flush=True)
    lines, ext, sizes, totals, focus = Counter(), Counter(), Counter(), Counter(), Counter()
    proc = sp.Popen(git + ['cat-file', '--batch'], stdin=sp.PIPE, stdout=sp.PIPE)
    sig = hashlib.sha256()
    roots = Counter(p.split('/')[0] if '/' in p else '.' for p in main)
    with (work / (repo+'_read.csv')).open('w', newline='') as fd:
        writer = csv.writer(fd)
        for key in keys:
            path, typ = files[key]
            proc.stdin.write((key+'\n').encode())
            proc.stdin.flush()
            h = proc.stdout.readline().split()
            assert h[:2] == [key.encode(), b'blob'], h
            b = proc.stdout.read(int(h[2]))
            assert proc.stdout.read(1) == b'\n'
            assert hashlib.sha1(b'blob ' + h[2] + b'\0' + b).hexdigest() == key
            val = oid(b)
            sig.update((key+' '+val+'\n').encode())
            chosen = typ if typ in SUFFIX else 'other_main'
            ext[chosen] += 1
            sizes[chosen] += len(b)
            hits = []
            if typ in SUFFIX:
                lines[typ] += b.count(b'\n') + int(bool(b) and not b.endswith(b'\n'))
                lower = b.lower()
                hits = [k for k, pattern in RX.items() if pattern.search(lower)]
                totals.update(hits)
                if main.get(path) == key:
                    focus.update(hits)
            writer.writerow([key, val, len(b), path, *hits])
    proc.stdin.close()
    assert proc.wait() == 0
    info.update(digest=sig.hexdigest(), objects_read=len(keys), bytes_read=sum(sizes.values()),
                counts=ext, sizes=sizes, text_lines=lines, term_objects=totals, main_first_path_terms=focus,
                main_paths_read=sum(x in files for x in main.values()), main_by_root=roots)
    (HERE / (repo+'.json')).write_text(json.dumps(info, indent=2, sort_keys=True)+'\n')
    print(repo, info['digest'], info['bytes_read'], flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run with assertions enabled')
    scan(sys.argv[1], Path(sys.argv[2]), '--fetch' in sys.argv)
