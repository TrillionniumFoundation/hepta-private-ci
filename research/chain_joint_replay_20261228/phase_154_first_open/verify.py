"""Offline identity, selected test scope, transaction counts and timing bounds."""
import argparse
import difflib
import hashlib
import json
import re
from pathlib import Path

D = Path(__file__).resolve().parent
PARENT = '0fe983d8f9eb10f42748fe63b9a75c374d9d9756'
BEFORE = '1a0be51a5e3673ec7bbe06b1677b9c6ed5412d3e'
AFTER = 'c4f720be7cbc23de6bd12b678e5031e045597cc2'
COMMIT = '5e401b0dd3417c2e7327b1ddb0ee524d76de1b24'


def need(cond, why):
    if not cond:
        raise ValueError(why)


def load(name):
    return json.loads((D/name).read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_ok(data):
    return re.fullmatch('[0-9a-f]{64}', data) is not None


def oid(kind, raw):
    return hashlib.sha1(kind + b' ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def tree(index):
    top = {}
    for path, (mode, digest, n) in index.items():
        d = top
        *bits, name = path.encode().split(b'/')
        for segment in bits:
            d = d.setdefault(segment, {})
        need(name not in d and mode in ['100644', '100755', '120000', '40000'] and n > 0, 'entry')
        d[name] = mode, digest

    def walk(d):
        chunks = []
        for name, v in d.items():
            mode, h = ('40000', walk(v)) if isinstance(v, dict) else v
            chunks.append((name + (b'/' if mode == '40000' else b''), mode.encode()+b' '+name+b'\0'+bytes.fromhex(h)))
        return oid(b'tree', b''.join(data for _, data in sorted(chunks)))
    return walk(top)


def check_source():
    proof, pub = load('source.json'), load('publication.json')
    index = proof['index']
    path = proof['path']
    a, b = [(D/p).read_bytes() for p in ['before.rs','directory.rs']]
    need(tree(index) == proof['parent_tree'] == BEFORE, 'parent tree')
    need(proof['production_activation'] is False and proof['commit'] == pub['parent'] == PARENT, 'scope')
    need(index[path] == ['100644',oid(b'blob',a),1], 'parent blob')
    need(all(index[p][1] == h for p,h in proof['historical_blobs'].items()), 'context paths')
    index[path] = ['100644',oid(b'blob',b),1]
    need(tree(index) == proof['candidate_tree'] == pub['tree'] == AFTER, 'single replacement')
    need(pub['files'] == [[path, oid(b'blob',b)]] and sha(b) == proof['new_sha256'], 'target blob')
    need(pub['commit'] == COMMIT and pub['gates'] == ['--dev','--push'], 'published reference')
    need(sha_ok(pub['review_output_sha256']), 'review')
    diff = ''.join(difflib.unified_diff(a.decode().splitlines(True), b.decode().splitlines(True),
                                         fromfile='a/'+path, tofile='b/'+path))
    need(diff == (D/'candidate.patch').read_text(), 'patch')
    prior = a.decode()
    current = b.decode()
    start = '    pub(super) fn accept_verified('
    limit = lambda text: text[text.index(start):text.index('type RawStored = ')].split('// Keep only compiled')[0]
    need(limit(prior) == limit(current), 'publication and lookup bodies')
    cfg = '#[cfg(all(test, unix))]\nmod deadline_fixture'
    need(current[current.index(cfg):].startswith(prior[prior.index(cfg):]), 'prior tests unchanged')
    statements = lambda text: re.findall(r'"((?:CREATE TABLE|SELECT|UPDATE|INSERT INTO) [^"]+)"', text)
    need(statements(prior) == statements(current), 'unchanged SQL literals')
    need(current.count('prepare_cached(') == 3, 'SELECT plan count')
    need(current.count('db.transaction()?;') == prior.count('db.transaction()?;') + 1, 'opening read transaction')


def check_native():
    data = load('native.json')
    need(data['tree'] == AFTER and data['exit'] == 0, 'native source')
    need((data['materialized'], data['index_only']) == (5694,36222), 'index coverage')
    need(data['roster_size'] == 997 and sha_ok(data['roster_sha256']) and sha_ok(data['binary_sha256']), 'binary')
    flags = ['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']
    need(data['build'] == ['cargo','test',*flags,'--lib','--no-run'], 'package scope')
    need(data['lint'] == ['cargo','clippy',*flags,'--lib','--tests','--','-D','warnings'], 'strict lint')
    need(set(data['steps']) == {'first-dev','first-rustfmt','first-format','staged-first','build-first','first-lint'}, 'steps')
    need(all(rc == 0 and size >= 0 and sha_ok(h) for rc, size, h in data['steps'].values()), 'step status')
    names = [row['argv'][0] for row in data['calls']]
    need(len(set(names)) == len(names) == 12, 'selection')
    need(names[0].endswith('::first_publication_rebinds_reads_and_reopens_without_metadata_writes'), 'regression')
    need(all('::deadline_tests::' in k for k in names[1:7]) and all('::same_clock_tests::' in k for k in names[7:9]), 'clock')
    need([x.split('::')[-1] for x in names[-3:]] == [
        'discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets',
        'provider_identity_survives_budget_refusal_and_consumer_process_restart',
        'first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts'], 'positive tests')
    for i,row in enumerate(data['calls']):
        need(row['rc'] == 0 and sha_ok(row['output_sha256']), 'return code')
        need(row['argv'][1:] == ['--exact','--nocapture','--test-threads=1']+(['--ignored'] if i == 10 else []), 'flags')


def check_probe(record):
    rows = record['arms']
    need(len(rows) == 4 and {(r['cached'],r['snapshot']) for r in rows} == {(i,j) for i in (True,False) for j in (True,False)}, 'four arms')
    need(len({r['file_sha256'] for r in rows}) == 1 and all(r['file_bytes']==16384 for r in rows), 'identical bytes')
    for arm in rows:
        for stage in ['fresh','reopen','final']:
            cold = arm[stage]['open_checks']
            need(cold['read_started'] == (1 if arm['snapshot'] else 6), 'read starts')
            need(cold['prepare'] == (10 if arm['snapshot'] else 8), 'opening cost')
        for stage, case in [('fresh','publication_1'), ('fresh','publication_2'), ('reopen','publication_3')]:
            pub = arm[stage][case]
            expect = 9 if not arm['cached'] else (0 if case == 'publication_2' else 1)
            need(pub['select_prepare'] == expect and pub['select_step'] == 9 and pub['hit'] == 9-expect, case)
            need(pub['auto_reprepare'] == 0 and pub['read_started'] == 1, 'fresh snapshot')


def check_history():
    history = load('historical.json')
    need(history['archive_sha256'] == '282368c3e5614f3d3954a4d41b02919e3014e8175f5a2137ba84d18501dade70', 'previous evidence')
    rows = history['rows']
    need(len(rows) == 12 and len({x['output_sha256'] for x in rows}) == 12, 'announcement records')
    for r in rows:
        need(r['directory_ns'] == r['commit_ns'] + r['other_directory_ns'], 'timing partition')
        need(r['directory_ceiling_at_entry_ns'] - r['directory_ns'] == r['client_slack_at_directory_exit_ns'], 'slack')
        if 'sync_calls_ns' in r:
            need(len(r['sync_calls_ns']) == 4 and sum(r['sync_calls_ns']) == r['sync_total_ns'] <= r['commit_ns'], 'sync partition')
    failures = [r for r in rows if r['caller'] != 'ok']
    need(len(failures) == 3 and all(r['commit_ns'] > 200000000 for r in failures), 'failed announcements')
    need(max(r.get('sync_total_ns',0) for r in rows) == 995336000, 'historical limit')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sqlite',action='store_true',help='also exercise the local libsqlite3.so.0')
    args = ap.parse_args()
    manifest = {}
    for line in (D/'SHA256SUMS').read_text().splitlines():
        h, f = line.split('  ')
        need(sha_ok(h) and re.fullmatch('[A-Za-z0-9_.-]+',f) and f not in manifest, 'manifest row')
        manifest[f] = h
    need(set(manifest) == {'before.rs','directory.rs','candidate.patch','source.json','publication.json','probe.py',
                           'probe.json','native.json','historical.json','README.md','local-trace.txt','verify.py'}, 'files')
    for f,h in manifest.items():
        need(not (D/f).is_symlink() and sha((D/f).read_bytes()) == h, f)
    check_source()
    check_native()
    check_probe(load('probe.json'))
    check_history()
    if args.sqlite:
        import sys,subprocess
        local = json.loads(subprocess.check_output([sys.executable,'-IBO',str(D/'probe.py')]))
        check_probe(local)
        print('New local run', local['sqlite'], 'exact recorded match', local == load('probe.json'))
    print('PASS', COMMIT, 'native=12/12 SQLite=4/4 prior=12 production=false')


if __name__ == '__main__':
    main()
