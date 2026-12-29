"""Positive identity and execution-scope checks. Python 3.10+, no network."""
import argparse
import base64
import hashlib
import json
import lzma
import os
import subprocess
import re
import runpy
from collections import Counter
from pathlib import Path

D = Path(__file__).resolve().parent
BASE = ('660e56ddb933c9a30740599d86ea932d07dc6f5e', '2cf04cbc100c84c59eb8c834532816dcbf116673')
PAIR = ('8115db44df8d1cec656fb28747a6bb71441ca83b', 'eb96facb236a5fb3fdd6858ac4656746789ffbfd')
PREV = ('f233aef5d0749e14900734eddf900bb8d12d80f9', 'a2cdb87027e8783c15747e86c45e8f3ade385b9a')
TIP = ('0fe983d8f9eb10f42748fe63b9a75c374d9d9756', '1a0be51a5e3673ec7bbe06b1677b9c6ed5412d3e')
CORPUS = 'config/pon/pq-cross-branch-corpus-v1.json'
USES = 'config/pon/hash-use-contract-v1.json'
QUAL = 'config/pon/joint-consensus-qualification-v1.json'
STORE = 'trillionnium/crates/trnm-data-availability/src/cell/store.rs'
TAGS = 'base pair release95 archive96 recover114 route118 directory124 window126 clock131 discovery132 cold133 keep144'.split()
LOCKS = {'Cargo.toml', 'Cargo.lock', 'MODULE.bazel', 'MODULE.bazel.lock', 'rust-toolchain.toml', 'rust-toolchain'}


def need(cond, label):
    if not cond:
        raise ValueError(label)


def get(p):
    return json.loads(p.read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def oid(kind, data):
    obj = kind.encode() + b' ' + str(len(data)).encode() + b'\0' + data
    return hashlib.sha1(obj).hexdigest()


def valid(s, n=40):
    return isinstance(s, str) and re.fullmatch('[0-9a-f]{%d}' % n, s)


def git_tree(index):
    """Compute object identity, allowing an unchanged subtree to remain opaque."""
    top = {}
    for path, (mode, obj, count) in index.items():
        bits = path.encode().split(b'/')
        need(all(k not in (b'', b'.', b'..') and b'\0' not in k for k in bits), 'path')
        need(mode in ('100644', '100755', '120000', '40000') and valid(obj), 'entry')
        need(type(count) is int and count >= 1 and (count == 1 or mode == '40000'), 'size')
        d = top
        for segment in bits[:-1]:
            d = d.setdefault(segment, {})
            need(type(d) is dict, 'overlap')
        need(bits[-1] not in d, 'duplicate entry')
        d[bits[-1]] = mode, obj

    def visit(d):
        stream = []
        for name, value in d.items():
            mode, digest = ('40000', visit(value)) if type(value) is dict else value
            key = name + (b'/' if mode == '40000' else b'')
            stream.append((key, mode.encode() + b' ' + name + b'\0' + bytes.fromhex(digest)))
        return oid('tree', b''.join(block for _, block in sorted(stream)))
    return visit(top)


def replay(index, history):
    need([r['name'] for r in history] == TAGS, 'sequence')
    need(len({r['commit'] for r in history}) == len(TAGS), 'unique references')
    head = None
    trees = {}
    for i, r in enumerate(history):
        pair = r['commit'], r['tree']
        need(valid(pair[0]) and r['previous'] == head, 'reference chain')
        if i in (0, 1, 10, 11):
            need(pair == {0: BASE, 1: PAIR, 10: PREV, 11: TIP}[i], 'anchor')
        if i >= 2:
            need(r['review'] == ['--dev', '--push'] and valid(r['review_sha256'], 64), 'review')
        delta = r['delta']
        need(len(delta) == len(set(row[0] for row in delta)), 'duplicate edit')
        need((not i) == (not delta), 'empty step')
        state = dict(index)
        for p, mode, before, after in delta:
            need(index.get(p) == (None if before is None else [mode, before, 1]), 'before ' + p)
            need(after != before and mode != '40000', 'change')
            state[p] = [mode, after, 1]
        need(git_tree(state) == pair[1], 'tree ' + r['name'])
        trees[r['name']] = state
        index, head = state, list(pair)
    return trees


def span(before, after):
    """Compare exact LF-terminated source lines, without relying on a Rust parser."""
    a, b = (x.splitlines(keepends=True) for x in (before, after))
    prefix = len(os.path.commonprefix([a, b]))
    suffix = len(os.path.commonprefix([a[::-1], b[::-1]]))
    need(prefix + suffix < min(len(a), len(b)), 'store splice')
    row = lambda lines: dict(total=len(lines), first=prefix+1, last=len(lines)-suffix,
                             middle_sha256=sha(b''.join(lines[prefix:-suffix])))
    return dict(common_prefix=prefix, common_suffix=suffix, before=row(a), after=row(b),
                prefix_sha256=sha(b''.join(a[:prefix])), suffix_sha256=sha(b''.join(a[-suffix:])))


def metrics(left, right):
    a, b = set(left), set(right)
    changed = sorted(p for p in a & b if left[p] != right[p])
    return dict(added=len(b-a), removed=len(a-b), replaced=len(changed),
                unchanged=sum(left[p][2] for p in a & b if left[p] == right[p]))


def build_review(build, history):
    by = {r['name']: r for r in history}
    prior = build['all_features']
    need((prior['commit'], prior['tree']) == (by['archive96']['commit'], by['archive96']['tree']), 'older scope')
    need(prior['tree'] != TIP[1] and prior['physical_binaries'] == 389, 'older build')
    for phase, cmd in [('check', 'check'), ('build', 'build'), ('tests', 'test')]:
        row = prior['phases'][phase]
        argv = row['argv']
        need(argv[:2] == ['cargo', cmd] and {'--offline', '--locked', '--all-features', '--workspace'} <= set(argv), phase)
        need(row['rc'] == 0 and valid(row['log_sha256'], 64) and row['events'] > 0, 'prior rc')
        need(phase != 'tests' or '--no-run' in argv, 'test compile only')
        need(phase != 'check' or '--all-targets' in argv, 'targets')
    failed, current, more = (build[k] for k in ('intermediate', 'current', 'readback'))
    need(failed['tree'] != TIP[1] and failed['reason'] == 'unused_mut' and failed['exit'] == 1, 'failed build')
    need(current['tree'] == more['tree'] == TIP[1] and current['exit'] == more['exit'] == 0, 'selected build')
    need(current['binary_sha256'] == more['binary_sha256'] and current['roster_sha256'] == more['roster_sha256'], 'same binary')
    need(failed['binary_sha256'] != current['binary_sha256'], 'distinct builds')
    for case, n in ((failed, 29), (current, 29), (more, 10)):
        need(valid(case['binary_sha256'], 64) and valid(case['roster_sha256'], 64), 'binary')
        need(len(case['cases']) == n and case['physical'] == 5694 and case['index_only'] == 36222, 'observed scope')
        for name, rc, digest, flag in case['cases']:
            need(rc == 0 and valid(digest, 64) and name and flag == name.endswith('consumer_process_restart'), 'selected rc')
    for record, lint in ((failed, 101), (current, 0)):
        need(record['roster_size'] == 996 and sum(x[3] for x in record['cases']) == 1, 'roster')
        for key in ('format', 'staged', 'compile', 'lint'):
            rc, size, digest = record['steps'][key]
            need(rc == (lint if key == 'lint' else 0) and size >= 0 and valid(digest, 64), key)
        need(record['compile_argv'] == ['cargo', 'test', '--locked', '--offline', '--manifest-path',
             'trillionnium/Cargo.toml', '-p', 'trnm-data-availability', '--lib', '--no-run'], 'candidate build scope')
        need(record['lint_argv'] == ['cargo', 'clippy', *record['compile_argv'][2:-2], '--lib', '--tests', '--', '-D', 'warnings'], 'lint scope')
    need([r[0] for r in failed['cases']] == [r[0] for r in current['cases']], 'rerun')
    need(len({r[0].split('::')[-1] for r in current['cases'] + more['cases']}) == 39, 'distinct selectors')
    need({p: [obj, by['keep144']['verified_files'][p]] for p, _, _, obj in by['keep144']['delta']} == current['edits'], 'selected source')
    return dict(older_all_feature_commit=prior['commit'], earlier_workspace={'applies_to_tip': False},
                target_package='trnm-data-availability', target_selected=29, extra_selected=10,
                target_all_feature_workspace_verified_here=False, initial_strict_clippy=101,
                target_strict_clippy=0, target_observed_roster=996)


def assess(proof, history, build):
    trees = replay(proof['index'], history)
    base, prev, tip = (trees[k] for k in ('base', 'cold133', 'keep144'))
    pins = proof['pins']
    req = set(proof['required'])
    files, uses, gate = (proof[k] for k in ('use_sources', 'uses', 'gate_sources'))
    need(len(req) == len(proof['required']) == 2517 and req <= set(pins) and len(pins) == 2613, 'required')
    need(all(valid(v) for v in pins.values()), 'pin')
    need(len(files) == 31 and len(uses) == 19 and set().union(*uses.values()) == set(files), 'use coverage')
    need(len(gate) == 23 and all(valid(x[1], 64) for x in [*files.values(), *gate.values()]), 'gate sources')
    need(proof['qualification'] == 'HOLD_NO_GO' and proof['production_activation'] is False, 'hold')
    need(proof['status'] == 'research-only-hold-no-go', 'corpus')
    need(set(proof['registry']) == {CORPUS, QUAL, USES}, 'registry')
    need(all(base[p][1] == v[0] for p, v in files.items()), 'historical use files')
    need(all(trees['route118'][p][1] == v[0] for p, v in gate.items()), 'gate file binding')
    need(proof['gate_source'] == history[5]['commit'], 'gate source')
    need(all(sha256 and valid(sha256, 64) for _, sha256 in proof['registry'].values()), 'registry bytes')
    need(all(base[p][1] == proof['registry'][p][0] for p in [CORPUS, USES]), 'baseline registry')
    for row in history[2:]:
        need(set(row['verified_files']) == {p for p, _, _, _ in row['delta']} and
             all(valid(h, 64) for h in row['verified_files'].values()), 'verified files')
    drifts, stats = {}, []
    for row in history:
        tag = row['name']
        index = trees[tag]
        need(all(p in index and index[p][0] != '40000' for p in set(pins) | set(gate) | set(files)), 'presence')
        doc_diff = sorted(p for p, v in proof['registry'].items() if index[p][1] != v[0])
        need(doc_diff == ([QUAL] if tag == 'base' else []), 'registry change')
        drifts[tag] = drift = {p for p in pins if index[p][1] != pins[p]}
        need(drift <= req, 'outside required')
        use_diff = sorted(p for p, v in files.items() if index[p][1] != v[0])
        gate_diff = sorted(p for p, v in gate.items() if index[p][1] != v[0])
        uses_diff = sorted(k for k, v in uses.items() if set(v).intersection(use_diff))
        stats.append(dict(name=tag, commit=row['commit'], tree=row['tree'],
            tracked=sum(v[2] for v in index.values()), pins_present=len(pins), pins_different=len(drift),
            pins_exact=len(pins)-len(drift), required_present=len(req), required_exact=len(req-drift),
            registry_diff=doc_diff, gate_diff=gate_diff, uses_diff=uses_diff, use_files_diff=use_diff))
    inherited = drifts['base']
    final = drifts['keep144']
    need(len(inherited) == 208 and all(p.startswith('evidence/') for p in inherited), 'inherited')
    need(inherited <= final and all(base[p] == tip[p] for p in inherited), 'historical evidence')
    need(len(final) == 244 and final == drifts['cold133'], 'drift set')
    need(stats[-1]['use_files_diff'] == [STORE] and stats[-1]['uses_diff'] == ['storage-bep52-root', 'storage-cell-chunks'], 'use scope')
    need(not stats[-1]['gate_diff'], 'qualification inputs')
    edited = {p for p in tip if prev.get(p) != tip[p]}
    need(len(edited) == 6 and edited <= final and edited & set(files) == {STORE}, 'edited bindings')
    changed = {p for p in tip if base.get(p) != tip[p]}
    need(not any(p.split('/')[-1] in LOCKS for p in changed), 'manifest names')
    need(not (set(base) - set(tip)), 'base path retention')
    need(not (set(prev) ^ set(tip)), 'previous path retention')
    def ids(p):
        return dict(path=p, pin=pins.get(p), base=base[p][1] if p in base else None,
                    previous=prev[p][1] if p in prev else None, discovery132=trees['discovery132'][p][1] if p in trees['discovery132'] else None, target=tip[p][1])
    transitions = {k: metrics(trees[k], tip) for k in ['base', 'pair', 'archive96', 'discovery132', 'cold133']}
    old = trees['discovery132']
    tri = {p for p in tip if len({tuple(t.get(p, [])) for t in (old, prev, tip)}) > 1}
    retained = sorted(p for p in tri if prev[p] == tip[p])
    reverted = sorted(p for p in tri if old[p] == tip[p])
    other = sorted(tri - set(retained + reverted))
    need(len(tri) == 8 and [len(retained), len(reverted), len(other)] == [2, 3, 3], 'transition partition')
    intermediate = dict(prev)
    for p, (blob, _) in build['intermediate']['edits'].items():
        intermediate[p] = ['100644', blob, 1]
    need(git_tree(intermediate) == build['intermediate']['tree'], 'failed tree')
    need(metrics(intermediate, tip)['replaced'] == 1, 'failed tree delta')
    sp = proof['store_span']
    need([sp['common_prefix'], sp['common_suffix'], sp['before']['total'], sp['after']['total']] == [313,1275,1705,1633], 'store span')
    for r in (sp['before'], sp['after']):
        need(r['first'] == sp['common_prefix']+1 and r['last'] == r['total']-sp['common_suffix'], 'line range')
    need(transitions['base'] == dict(added=44, removed=0, replaced=42, unchanged=41830), 'base transition')
    need(transitions['cold133'] == dict(added=0, removed=0, replaced=6, unchanged=41910), 'prior transition')
    rows = {p: dict(**ids(p), recorded_sha256=v[1]) for p, v in files.items()}
    for row in history[2:]:
        for p, digest in row['verified_files'].items():
            if p in rows:
                rows[p][row['name'] + '_sha256'] = digest
    result = dict(qualification=proof['qualification'], production_activation=False,
        scope='positive source identity and selected native execution only', steps=stats,
        target_vs=transitions, three_version_delta=dict(retained_from_previous=retained,
            restored_to_discovery132=reverted, other_target_objects=other), inherited_unchanged=len(inherited),
        new_drift_by_area=dict(Counter(p.split('/')[0] for p in final-inherited)),
        previous_drift_retained=len(final), edited_within_previous_drift=sorted(edited),
        use_sources_exact=len(files)-len(stats[-1]['use_files_diff']),
        uses_all_sources_exact=len(uses)-len(stats[-1]['uses_diff']), gate_sources_exact=len(gate),
        build=build_review(build, history))
    return {'result.json': result, 'changes.json': [ids(p) for p in sorted(changed | edited)],
            'bindings.json': dict(sources=rows, by_use={k:dict(paths=v, different=sorted(p for p in v if tip[p][1] != files[p][0])) for k, v in uses.items()},
                store_span=sp, gate_sources=gate, gate_source=proof['gate_source'], registry=proof['registry']),
            'drift.json': [ids(p) for p in sorted(final)]}


def envelope():
    entries = {}
    for line in (D/'SHA256SUMS').read_text().splitlines():
        h, f = line.split('  ')
        need(valid(h, 64) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', f) and f not in entries, 'manifest')
        entries[f] = h
    parts = sorted(f for f in entries if f.startswith('proof.'))
    need(parts == ['proof.%02d.xz64' % i for i in range(1, len(parts)+1)] and parts, 'parts')
    need(set(entries) == {'verify.py', 'capture.py', 'tests.py', 'README.md', 'build.json', 'history.json',
                          'changes.json', 'drift.json', 'bindings.json', 'result.json', *parts}, 'manifest files')
    for f, v in entries.items():
        need((D/f).is_file() and not (D/f).is_symlink() and sha((D/f).read_bytes()) == v, f)
    encoded = b''.join((D/f).read_bytes().rstrip(b'\n') for f in parts)
    payload = lzma.decompress(base64.b64decode(encoded, validate=True))
    return json.loads(payload), get(D/'history.json'), get(D/'build.json')


def read_git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL='',
               GIT_NO_REPLACE_OBJECTS='1', GIT_OPTIONAL_LOCKS='0')
    return subprocess.check_output(['git', '--no-pager', '-C', str(repo), *args], env=env)


def repo_check(repo, proof, history):
    """Optional second source. No checkout or fetch. Requires complete local Git objects."""
    def git(*args):
        return read_git(repo, *args)

    def blob(h):
        need(valid(h), 'blob ID')
        b = git('cat-file', 'blob', h)
        need(oid('blob', b) == h, 'raw blob')
        return b

    for i, row in enumerate(history):
        meta = git('cat-file', 'commit', row['commit'])
        need(oid('commit', meta) == row['commit'], 'commit identity')
        header = meta.split(b'\n\n', 1)[0].splitlines()
        need(header[0] == b'tree ' + row['tree'].encode(), 'commit tree')
        if i >= 2:
            need([k[7:].decode() for k in header if k.startswith(b'parent ')] == [row['previous'][0]], 'parent')
        raw = git('ls-tree', '-r', '-z', row['commit'])
        actual = {}
        for entry in raw.rstrip(b'\0').split(b'\0'):
            data, p = entry.decode().split('\t', 1)
            mode, kind, h = data.split()
            need(kind == 'blob' and p not in actual, 'blob index')
            actual[p] = [mode,h,1]
        if not i:
            state = dict(actual)
            compact = runpy.run_path(str(D/'capture.py'))['compact']
            exposed = {p for p, value in proof['index'].items() if value[0] != '40000'}
            exposed.update(p for step in history for p, *_ in step['delta'])
            need(compact(actual, exposed) == proof['index'], 'compacted snapshot')
        for p, mode, _, obj in row['delta']:
            state[p] = [mode, obj, 1]
            if i >= 2:
                need(sha(blob(obj)) == row['verified_files'][p], 'edit bytes')
        need(state == actual and git_tree(state) == row['tree'], 'entire index')

    docs = {}
    for p, (obj, digest) in proof['registry'].items():
        raw = blob(obj)
        need(sha(raw) == digest, 'registry bytes')
        docs[p] = json.loads(raw)
    c, h, q = docs[CORPUS], docs[USES], docs[QUAL]
    need(c['pinned_blobs'] == proof['pins'] and c['required_paths'] == proof['required'] and c['status'] == proof['status'], 'corpus')
    need(proof['uses'] == {k: v['source_paths'] for k, v in h['uses'].items()}, 'usage map')
    need(set(proof['use_sources']) == set(h['source_files']), 'use files')
    for p, (obj, digest) in proof['use_sources'].items():
        raw = blob(obj)
        need(sha(raw) == digest == h['source_files'][p]['sha256'] and len(raw) == h['source_files'][p]['bytes'], 'use bytes')
    need(q['production_activation'] is False and q['qualification'] == proof['qualification'], 'qualification')
    need({p: v[1] for p, v in proof['gate_sources'].items()} == q['source_sha256'], 'gate roster')
    need(all(sha(blob(obj)) == digest for obj, digest in proof['gate_sources'].values()), 'gate bytes')
    left, right = (blob(next(h for p, _, _, h in step['delta'] if p == STORE)) for step in history[-2:])
    need(span(left, right) == proof['store_span'], 'exact line spans')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workspace', type=Path, help='optional read-only re-capture from the full local audit snapshot')
    ap.add_argument('--repo', type=Path, help='optional complete local public Git history, no fetch')
    args = ap.parse_args()
    proof, history, build = envelope()
    computed = assess(proof, history, build)
    for name, content in computed.items():
        need(content == get(D/name), 'report ' + name)
    if args.repo:
        repo_check(args.repo.resolve(), proof, history)
    if args.workspace:
        collect = runpy.run_path(str(D/'capture.py'))['capture']
        need(collect(args.workspace.resolve()) == (proof, history, build), 'fresh capture')
    print('PASS', TIP[0], TIP[1], 'trees=12 matches=2369/2613 required=2273/2517 uses=17/19 HOLD_NO_GO')


if __name__ == '__main__':
    main()
