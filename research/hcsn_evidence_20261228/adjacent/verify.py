"""Offline checks of the scoped branch tables and four numerical case studies.

Pass --blobs DIR to verify the source summaries from GitHub blobs. Each raw
file in DIR must be named by its complete Git blob ID, or by src-<blob ID>.
No source module is imported or executed.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import statistics
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check(cond, message):
    if not cond:
        raise ValueError(message)


def table(name):
    with (ROOT / name).open(encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def expand(value):
    result = set()
    for part in value.split(','):
        start, _, stop = part.partition('-')
        run = set(range(int(start), int(stop or start) + 1))
        check(run and not (run & result), 'overlapping commit ranges')
        result.update(run)
    return result


def validate_tables():
    scope = json.loads((ROOT / 'scope.json').read_bytes())
    for name, digest in scope['tbl_sha256'].items():
        check(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name)
    names = table('heads.tsv')
    dirs = table('directories.tsv')
    evidence = table('evidence.tsv')
    check(len(names) == len({r['branch'] for r in names}) == scope['selected_refs'], 'refs')
    check(scope['combined_refs'] + scope['refs_without_this_or_prior_root_scan'] == scope['all_refs'], 'partition')
    check(scope['prior_commits'] + scope['remaining_commits'] == scope['all_commits'], 'commit partition')
    check(scope['prior_roots'] + scope['new_root_count'] - scope['roots_in_prior_271'] == scope['combined_root_count'], 'root partition')
    check(all('hcsn' not in r['branch'].lower() for r in names), 'named branch in extension')
    refs = {int(r['id']): r for r in names}
    check(set(refs) == set(range(scope['selected_commits'])), 'id gap')
    check(len({r['root'] for r in names}) == scope['new_root_count'], 'tree count')
    commits = {r['commit']: idx for idx, r in refs.items()}
    check(len(commits) == len(refs), 'duplicate commit ids')
    for row in names:
        for key in ('commit', 'root', 'hcsn_state', 'hcsn_folders', 'hcsn_additional_blobs'):
            check(refs[int(row['id'])][key] == row[key], 'inconsistent aliases')
    counts = collections.Counter(r['hcsn_state'] for r in refs.values())
    check(counts == scope['hcsn_directory_state_by_commit'], 'inconsistent split')
    check(len(dirs) == scope['direct_path_object_rows'], 'row count')
    trees = {r['object'] for r in dirs if r['kind'] == 'tree'}
    check(len(trees) == scope['recursive_new'] + scope['recursive_reused'], 'recursive counts')
    check(len({r['object'] for r in dirs if r['kind'] == 'blob'}) == scope['direct_file_objects'], 'file count')
    mapping = collections.defaultdict(dict)
    hits = collections.defaultdict(list)
    for row in dirs:
        ids = expand(row['commits'])
        check(ids <= refs.keys(), 'invalid id')
        check(0 <= int(row['additional_blobs']) <= int(row['blobs']) <= int(row['files']), 'bad counts')
        for idx in ids:
            check(row['path'] not in mapping[idx], 'duplicate per-head path')
            mapping[idx][row['path']] = row['object']
            if row['family'] == 'hcsn':
                hits[idx].append(row)
    by_tree = {}
    for idx, row in refs.items():
        check(len(hits[idx]) == int(row['hcsn_folders']), 'directory count')
        check((not hits[idx]) == (row['hcsn_state'] == 'empty'), 'empty state')
        check(any(int(x['additional_blobs']) for x in hits[idx]) == (row['hcsn_state'] == 'new_blob'), 'new-blob state')
        check(by_tree.setdefault(row['root'], mapping[idx]) == mapping[idx], 'tree alias')
    check(len(evidence) == len({r['blob'] for r in evidence}) == scope['selected_text_blobs'], 'evidence set')
    check(sum(int(r['bytes']) for r in evidence) == scope['selected_text_bytes'], 'byte count')
    for row in evidence:
        check('/'.join(row['path'].split('/')[:2]) in mapping[commits[row['commit']]], 'off-scope evidence')
    return evidence


def recompute(evidence, directory):
    def get(suffix):
        rows = [r for r in evidence if r['path'].endswith(suffix)]
        check(len(rows) == 1, suffix)
        entry = rows[0]
        key = entry['blob']
        f = directory / key
        if not f.exists():
            f = directory / ('src-' + key)
        data = f.read_bytes()
        check(hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest() == key, 'Git identity')
        check(hashlib.sha256(data).hexdigest() == entry['sha256'], 'byte digest')
        return json.loads(data)
    quality = get('cell_utility/neuron_write/results.json')
    cost = get('cell_utility/neuron_write/timing.json')
    records = quality['rows']
    check(len(records) == len(cost['tasks']) == 6, 'case count')
    methods = {}
    for method, reference in quality['summary'].items():
        rows = [row['methods'][method] for row in records]
        item = {'accepted': sum(int(x['accepted']) for x in rows)}
        check(item['accepted'] == reference['accepted'], 'accepted')
        for stage in ('test', 'deployed'):
            group = {k: sum(x[stage][k] for x in rows) for k in ('hit', 'kept', 'prefixes')}
            group['kl'] = statistics.fmean(x[stage]['kl'] for x in rows)
            for k, v in group.items():
                check(math.isclose(v, reference[stage][k], rel_tol=1e-12, abs_tol=1e-15), method)
            item[stage] = group
        if method in ('cached_bp', 'direct'):
            for unit in ('cpu_ms', 'wall_ms'):
                totals = [sum(t['pairs'][i][method][unit] + t['pairs'][i][method + '_capture'][unit]
                              for t in cost['tasks']) for i in range(3)]
                item[unit] = statistics.median(totals)
                check(math.isclose(item[unit], cost['summary'][unit][method]['median']), 'timing')
        methods[method] = item
    edit = {'model': quality['model'], 'actual_adoptions': quality['adoptions'], 'methods': methods}
    joint = get('cell_utility/neuro_joint/results.json')
    train = list(joint['shards'].values())
    panels = [v['audit'] for v in joint['panels'].values()]
    trace = {'train': sum(x['n'] for x in train), 'eval': sum(x['n'] for x in panels),
             'changed_from_ema': sum(x['changed_from_ema'] for x in train + panels),
             'passed': joint['passes']}
    for case in joint['panels'].values():
        check(all(v['trace_minus'] == 0 for v in case['comparison']['variants']['ema'].values()), 'EMA')
    source = get('hcsn_scaling/evidence/native-v1/SUMMARY.json')
    rows = source['cases']
    check(len(rows) == source['native_cases'] == source['reference_cases'] == 8, 'scale cases')
    fields = ['case', 'cells', 'batch_size', 'transitions', 'accepted', 'rejected', 'native_calls',
              'worker_overlap_pairs', 'peer_witness_min', 'peer_witness_max', 'final_generation']
    scale = {'cases': [{k: r[k] for k in fields} for r in rows]}
    for row in rows:
        check(row['accepted'] + row['rejected'] == row['transitions'], 'proposal counts')
        check(row['transitions'] * row['batch_size'] * 2 == row['native_calls'], 'arity')
    for metric in ['native_calls', 'transitions', 'accepted', 'rejected', 'worker_overlap_pairs']:
        scale[metric] = sum(r[metric] for r in rows)
    scale['updates'] = sum(r['batch_size'] * r['transitions'] for r in rows)
    check(scale['updates'] == source['main_cell_updates'], 'updates')
    check(scale['transitions'] == source['main_global_transitions'], 'transitions')
    check(scale['native_calls'] == source['actual_native_scalar_calls'], 'native calls')
    frozen = get('clock_sensitivity/feedback_confirmation/QUALIFICATION.json')
    hcsn = [r for r in frozen['groups'] if r['arm'] == 'hcsn']
    check(len(hcsn) == 4, 'two regimes by two tasks')
    improvement = [100.0 * (1.0 - r['mean_ratio']) for r in hcsn]
    check(all(not r['self_utility_gate'] for r in hcsn) and max(improvement) < 10, 'utility gate')
    feedback = {'groups': hcsn, 'minimum_percent': min(improvement), 'maximum_percent': max(improvement),
                'original_seed_unknown': frozen['old_six_seed_unknown']}
    return {'neuron_write': edit, 'neuro_joint': trace, 'scaling': scale, 'feedback': feedback}


def check_names(folder):
    scope = json.loads((ROOT / 'scope.json').read_bytes())
    for name in ('heads.json', 'branch_inventory.tsv'):
        check(hashlib.sha256((folder / name).read_bytes()).hexdigest() == scope['inputs'][name], name)
    heads = json.loads((folder / 'heads.json').read_bytes())
    with (folder / 'branch_inventory.tsv').open(encoding='utf8') as stream:
        previous = list(csv.DictReader(stream, delimiter='\t'))
    check(all(heads[r['branch']] == r['head'] for r in previous), 'previous snapshot')
    known = {r['head'] for r in previous}
    prior_roots = {r['tree'] for r in previous}
    rows = table('heads.tsv')
    check(len({r['root'] for r in rows} & prior_roots) == scope['roots_in_prior_271'], 'root overlap')
    spec = json.loads((ROOT / 'rules.json').read_bytes())
    filters = {k: re.compile(rx, re.I) for k, rx in spec['roles'].items()}
    omit = re.compile(spec['exclude'], re.I)
    remaining = {b: c for b, c in heads.items() if c not in known}
    names = {b: {k for k, rx in filters.items() if rx.search(b)} for b in remaining}
    check(len(heads) == scope['all_refs'] and len(set(heads.values())) == scope['all_commits'], 'snapshot')
    check(len(remaining) == scope['remaining_refs'], 'denominator')
    check(sum(bool(v) for v in names.values()) == scope['name_matches'], 'role matches')
    selected = {b: remaining[b] for b, v in names.items() if v and not omit.search(b)}
    check(selected == {r['branch']: r['commit'] for r in rows}, 'selected names')
    check(all(names[r['branch']] == set(r['labels'].split(',')) for r in rows), 'label overlap')



if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--blobs', type=Path, help='optional local GitHub source summaries')
    ap.add_argument('--snapshot', type=Path, help='older heads.json and branch_inventory.tsv directory')
    args = ap.parse_args()
    if args.snapshot:
        check_names(args.snapshot)
        print('Snapshot identity, name filtering and old-root overlap checked.')
    sources = validate_tables()
    print('Scope, branch aliases, object tables and evidence index checked.')
    if args.blobs:
        result = recompute(sources, args.blobs)
        check(result == json.loads((ROOT / 'cases.json').read_bytes()), 'case metrics')
        print('Five source summaries verified and four sets of case metrics reproduced.')
