"""Audit frozen repository metadata without any candidate blob requests."""
import json
import re
from pathlib import Path
from collections import Counter, defaultdict
from legacy import HERE, ROWS, need

OID = re.compile('[0-9a-f]{40}')


def eligible(row):
    path, oid, size, mode = row
    need(path.endswith('.hepta') and OID.fullmatch(oid) and size >= 0, 'entry')
    return mode in ('100644', '100755') and 12320 <= size <= 524288


def audit(meta):
    org = meta['owner']
    names = {x[0].split('/')[1] for x in meta['org']}
    used = set(meta['excluded'])
    need(len(meta['org']) == len(names) == len({x[1] for x in meta['org']}) == 14, 'repos')
    need(used == {'Hepta', 'HeptaBao', 'HeptaKernel', 'Trillionnium-Chain',
                  'hepta-private-ci', 'hepta-runtime'}, 'excluded')
    need({r['repo'] for r in meta['public']} | {org + '/HeptaTorch'} ==
         {org + '/' + n for n in names-used}, 'scope')
    coverage = {}
    checked = set()
    unique = set()
    totals = Counter()
    for r in meta['public']:
        need(r['old'] == r['main'] and r['hia'] == 0, 'default')
        per_repo = set()
        count = 0
        for index, tip, tree, n, files, shards, aliases, why in r['verified']:
            need(0 <= index < r['branches'] and OID.fullmatch(tip) and OID.fullmatch(tree)
                 and n > 0 and files == 0 and shards >= 0 and aliases > 0 and why, 'inspected head')
            need(tip not in checked, 'duplicate commit')
            checked.add(tip)
            unique.add(tree)
            per_repo.add(tree)
            count += aliases
        need((r['main'], r['main_tree']) in [(v[1], v[2]) for v in r['verified']], 'default tree')
        report = dict(labels=r['branches'], heads=r['distinct'], checked_heads=len(r['verified']),
                      checked_labels=count, root_trees=len(per_repo), related_labels=r['related'])
        coverage[r['repo']] = report
        totals.update(report)
    need(totals['labels'] == 1517 and len(checked) == 209 and len(unique) == 204, 'coverage')
    for name, changes in meta['deltas'].items():
        a, b = changes['before'], changes['after']
        need(a['complete'] and b['complete'] and not a['files'] and not b['files'], 'roots')
        dirs_a, dirs_b = dict(a['directories']), dict(b['directories'])
        need(set(dirs_a) == set(dirs_b), 'directory set')
        need({d for d in dirs_b if dirs_b[d] != dirs_a[d]} == {v['dir'] for v in changes['changes']},
             'changed dirs')
        for v in changes['changes']:
            need((dirs_a[v['dir']], dirs_b[v['dir']]) == (v['old'], v['now']), 'subtree')
            if v['dir'] != 'hepta':
                need(v['new_files'] == v['old_files'], 'first-level match')
    hepta = meta['deltas']['Hepta']
    hepta_add = [x for v in hepta['changes'] for x in v['new_files'] if x not in v['old_files']]
    need(len(hepta_add) == 2 and all(eligible(x) for x in hepta_add), 'Hepta')
    torch = meta['deltas']['HeptaTorch']
    added = [[t['path'] + '/' + f, oid, n, m] for t in torch['ancestry']
             for f, oid, n, m in t['files'] if [f, oid, n, m] not in t['before_files']]
    passing = [r for r in added if eligible(r)]
    previous = list(torch['old_observed'])
    for t in torch['previous']:
        previous.extend([[t['path'] + '/' + f, oid, n, m] for f, oid, n, m in t['regular']])
    need(all(eligible(x) for x in previous), 'history')
    by_blob = defaultdict(list)
    for r in previous:
        by_blob[r[1]].append(r[0])
    aliases = [dict(path=r[0], historical=by_blob[r[1]], git_blob=r[1]) for r in passing if r[1] in by_blob]
    need(len(added) == 8 and len(passing) == 4 and len(aliases) == 2, 'migration')
    need(len({r[0] for r in previous}) == len(previous) == 173 and len(by_blob) == 125, 'dedup')
    old = {r['blob'] for r in ROWS}
    need(not old.intersection(r[1] for r in passing + hepta_add), 'old 51')
    others = meta['external_roots']
    need(len(others) == 7 and all(t['complete'] and t['n'] == 4 and t['files'] == 0 for t in others)
         and len({t['tree'] for t in others}) == 1, 'external')
    return dict(coverage=coverage, totals=dict(totals), external_alias_trees=1,
        unexamined_branch_heads=totals['heads']-len(checked),
        Hepta=dict(added_in_size_range=len(hepta_add), eligible_new_project=False),
        HeptaTorch=dict(added=len(added), added_in_size_range=len(passing), old_sample_paths=len(previous),
            old_sample_unique=len(by_blob), migrated=aliases, remainder_unverified=len(passing)-len(aliases),
            whole_tree_enumerated=False),
        new_candidate_body_reads=0, new_scored_targets=0, independent_project_requirement=2,
        possible_projects_at_checked_snapshots=1, gate_pass=False)


if __name__ == '__main__':
    print(json.dumps(audit(json.loads((HERE / 'TREES.json').read_bytes())), indent=2, sort_keys=True))
