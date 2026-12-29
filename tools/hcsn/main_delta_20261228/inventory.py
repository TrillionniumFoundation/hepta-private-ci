"""Offline mainline delta reconciler. Does not clone or alter either checkout."""
import argparse
from collections import Counter
import gzip
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess

BASE = '6f9c1d5adba582098378573a56cee66a112c15ec'
HEAD = '6bb85878eed3cacb0e1f11a18efcae0d610e734e'
MISSING = 'research/ndu_portfolio_audit_20261228/C2C_INDEPENDENT_REVIEW_ZH.md'


def check(test, name):
    if not test:
        raise ValueError(name)


def read(path):
    return json.loads(path.read_bytes())


def identity(file):
    b = file.read_bytes()
    return dict(bytes=len(b), sha256=sha256(b).hexdigest(),
                git_blob=sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())


def numstat(old, new):
    res = subprocess.run(['git', 'diff', '--no-index', '--no-renames', '--no-ext-diff',
                           '--no-textconv', '--diff-algorithm=myers', '--numstat', '--',
                           str(old.resolve()) if old else '/dev/null', str(new.resolve())],
                          text=True, capture_output=True)
    check(res.returncode == 1, 'diff '+new.name)
    added, removed = res.stdout.split('\t')[:2]
    return None if added == '-' else [int(added), int(removed)]


def collect(folder):
    comparison = read(folder/'compare.json')
    extra = read(folder/'extra.json')
    check((comparison['base'], comparison['head'], comparison['ahead_by'], comparison['behind_by'],
           comparison['merge_base_commit']['sha']) == (BASE, HEAD, 20, 0, BASE), 'compare')
    rows = []
    for i,(file,meta) in enumerate(zip(comparison['files'],read(folder/'files.json'),strict=True)):
        key = file['filename']
        before = folder/('b'+str(i)) if file['status'] == 'modified' else None
        current = folder/str(i)
        history = identity(before) if before else None
        if before:
            origin = extra[before.name]
            check((origin['ref'], origin['path'], origin['sha']) == (BASE,key,history['git_blob']), key)
        obj = identity(current)
        check((meta['ref'],meta['path'],meta['sha']) == (HEAD,key,obj['git_blob']), key)
        rows.append(dict(path=key, old=history, new=obj, status=file['status'],
                         github=[file['additions'],file['deletions']], git=numstat(before,current)))
    ids = {item['path']:i for i,item in enumerate(rows)}
    chain = []
    for step in read(folder/'steps.json'):
        check(step['merge_base_commit']['sha'] == step['base'] and step['status'] == 'ahead'
              and step['ahead_by'] == 1 and step['behind_by'] == 0, 'non-adjacent commits')
        chain.append(dict(base=step['base'], head=step['head'], title=step['message'],
                          files=[ids[k['filename']] for k in step['files']]))
    pins = []
    for idx in range(14):
        source = extra['s'+str(idx)]
        frozen = identity(folder/('s'+str(idx)))
        check(frozen['git_blob'] == source['sha'] and source['ref'] == HEAD, 'source')
        matched = 'read-only-context'
        if idx < 10:
            matched = 'local-rustcell'
            check(frozen == identity(Path('rustcell')/Path(source['path']).name), 'previous source')
        elif idx >= 11:
            matched = 'both-revisions'
            prior = read(folder/'prev.json')[idx-11]
            check(prior['ref'] == BASE and prior['sha'] == source['sha'] and prior['path'] == source['path']
                  and identity(folder/('prev'+str(idx))) == frozen, 'prior')
        pins.append(dict(path=source['path'], pin=frozen, against=matched))
    return dict(repository=comparison['repository_full_name'], base=BASE, head=HEAD,
                commits=chain, files=rows, bindings=pins, unavailable=dict(path=MISSING, status=404))


def verify(record, research, old_tree=None, new_tree=None):
    check(record['base'] == BASE and record['head'] == HEAD, 'range')
    rows = record['files']
    names = {x['path'] for x in rows}
    check(len(rows) == len(names) == 127 and len(record['commits']) == 20, 'coverage')
    last = BASE
    files = []
    for step in record['commits']:
        check(step['base'] == last, 'commit chain')
        last = step['head']
        files += step['files']
    check(last == HEAD and set(files) == set(range(len(rows))), 'changed file union')
    totals = Counter()
    for item in rows:
        check((item['old'] is None and item['status'] == 'added') or
              (item['old'] is not None and item['status'] == 'modified'), 'type')
        if old_tree and new_tree:
            old = old_tree/item['path']
            new = new_tree/item['path']
            check(identity(new) == item['new'] and
                  (identity(old) == item['old'] if item['old'] else not old.exists()), item['path'])
            check(numstat(old if item['old'] else None, new) == item['git'], 'lines')
        totals[item['status']] += 1
        totals['current_bytes'] += item['new']['bytes']
        for method in ['git', 'github']:
            values = item[method]
            if values is None:
                totals['binary'] += 1
            else:
                totals[method+'_added_lines'] += values[0]
                totals[method+'_removed_lines'] += values[1]
        if item['git'] and item['github'] == [0,0]:
            totals['reported_zero_text_changes'] += 1
        totals[item['path'].split('/')[0]] += 1
    rust = read(research/'hcsn_rust_consume_20261228'/'tree.json')
    pft = json.loads((research/'hcsn_field_binding_20261228'/'RUST.jsonl').read_text().splitlines()[0])
    check(not names.intersection('codex-rs/'+k for k in rust), 'pinned Rust crate changed')
    for loc in record['bindings']:
        key = loc['path']
        check(key not in names, 'changed binding')
        if old_tree and new_tree:
            check(identity(old_tree/key) == identity(new_tree/key) == loc['pin'], 'source drift')
        if key.removeprefix('codex-rs/') in rust:
            check(rust[key.removeprefix('codex-rs/')] == loc['pin']['git_blob'], 'crate drift')
            totals['rust_blob_rechecked'] += 1
        if Path(key).name in pft['pins']:
            check(pft['pins'][Path(key).name] == loc['pin']['sha256'], 'PFT drift')
            totals['local_pft_source_matches'] += 1
    totals.update(dict(changes_per_commit_summed=len(files), tracked_rust_pins=len(rust)))
    return dict(totals)


def verify_material(record, tree, rerun):
    files = record['files']
    def file(i):
        return tree/files[i]['path']
    def verify_entry(path, entry):
        info = identity(path)
        check(all(info[k] == val for k,val in entry.items() if k in info), path)
    counts = {}
    for slot in (11, 40):
        obj = read(file(slot))
        for name, entry in obj['files'].items():
            verify_entry(file(slot).with_name(name),entry)
        counts[file(slot).parent.name] = len(obj['files'])
        extra = obj['baseline' if slot == 11 else 'related_method']
        if slot == 11:
            verify_entry(tree/extra['path'], extra)
        else:
            fresh = identity(tree/extra['path'])
            check(extra['sha256'] != fresh['sha256'] and extra['bytes'] != fresh['bytes'], 'stale cross-reference')
            mismatch = dict(declared=extra, observed=fresh)
    delivery = read(file(68))
    for entry in delivery['artifact_files']:
        verify_entry(tree/entry['path'], entry)
    counts['rollover'] = len(delivery['artifact_files'])
    for group in ('PRESERVED','SUPERVISED','TEMPORAL'):
        result = read(file(68).parent/(group+'_EDITOR_QUALIFICATION_ADMISSION_V2.json'))
        check(result['passed'], group)
    saved = read(file(76))
    for i in [125,126]:
        name = file(i).name
        check(saved['source_hashes']['sequential_preserved_edit_20261227/'+name]
              == identity(file(i))['sha256'], 'editor source')
    for key, value in read(file(31))['source_sha256'].items():
        check(identity(file(31).with_name(key))['sha256'] == value, 'E2')
    seen = read(file(97))['remote_heads']
    check(sha256(gzip.decompress(file(100).read_bytes())).hexdigest() == seen['source_sha256'], 'heads')
    pages = read(file(9))['documents']
    doc = next(x for x in pages if x['id'] == 'ALG-NDU-FBSDE')
    check(doc['blobSha'] == identity(file(10))['git_blob'] and doc['implementationState']=='not_implied',
          'specification binding')
    def core(path):
        return {k:v for k,v in read(path).items() if k not in ('runtime', 'elapsed_seconds')}
    official = core(file(26))
    check(official == core(file(25)) == core(rerun), 'C2c replay')
    return dict(inventory=counts, extra_link_matches=1, mismatched_method=mismatch, spec_blob=doc['blobSha'],
                rollover_blob_count=read(file(97))['counts']['tracked_blobs'],
                remote_reference_count=seen['head_count'], historical_editor_tests=saved['tests'],
                C2c=dict(rerun_matches_local_and_colab=True, conditions=len(official['comparisons']),
                         coverage=official['adaptive_coverage']),
                unavailable=read(file(11))['independent_review'])


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('evidence', type=Path)
    p.add_argument('research', type=Path)
    p.add_argument('--old-tree', type=Path)
    p.add_argument('--new-tree', type=Path)
    p.add_argument('--replay', type=Path)
    args = p.parse_args()
    check(bool(args.old_tree) == bool(args.new_tree), 'supply both trees together')
    source = read(args.evidence)
    report = dict(comparison=verify(source, args.research, args.old_tree, args.new_tree))
    if args.replay:
        report.update(verify_material(source, args.new_tree, args.replay))
    print(json.dumps(report, indent=2, sort_keys=True))

