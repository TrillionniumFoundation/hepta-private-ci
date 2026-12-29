"""Offline audit of the recorded branch heads. This program makes no network requests."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import re

HERE = Path(__file__).resolve().parent
RECRUIT = HERE.parent / 'causal_hia_recruit_20261229'
OID = re.compile('[0-9a-f]{40}')


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(name):
    return json.loads((HERE / name).read_bytes())


def old_data(roots):
    ledger = (RECRUIT / 'SHA256SUMS').read_bytes()
    need(hashlib.sha256(ledger).hexdigest() == roots['basis'], 'earlier scan ledger')
    prior = (RECRUIT / 'TREES.json').read_bytes()
    need(hashlib.sha256(prior).hexdigest() + '  TREES.json' in ledger.decode().splitlines(), 'earlier scan')
    return json.loads(prior)['public']


def audit(roots, scans):
    old = old_data(roots)
    prior = {v[1]: v for repo in old for v in repo['verified']}
    need(len(prior) == 209, 'old heads')
    catalog = roots['catalog']
    need(catalog == sorted(set(catalog)) and all(OID.fullmatch(t) for t in catalog), 'catalog')
    direct = {t: i for i, t in enumerate(catalog)}
    observed, roots_used = set(), set()
    mapping = {}
    for repo, ref in zip(roots['repositories'], old, strict=True):
        name = repo['name']
        need(name == ref['repo'] and repo['labels'] == ref['branches'], 'repository')
        orders = set()
        for index, head, count, root in repo['commits']:
            need(index not in orders and 0 <= index < repo['labels'], 'head position')
            orders.add(index)
            need(OID.fullmatch(head) and head not in mapping and count >= 1 and OID.fullmatch(root), 'commit')
            mapping[head] = root
            roots_used.add(root)
            if head in prior:
                a = prior[head]
                need((a[0], a[2], a[4], a[6]) == (index, root, 0, count), 'earlier proof')
                observed.update(roots['roots'][root][1])
    pending = roots['pending']
    need(len(prior.keys() - mapping.keys()) == 0, 'missing previous heads')
    need(len(observed) == 711, 'earlier directories')
    need(roots_used == set(roots['roots']), 'unused root')
    used = set()
    direct_hits = 0
    for root, (n, dirs, links, files) in roots['roots'].items():
        need(n >= len(dirs) + links + len(files) and links >= 0 and dirs == sorted(dirs), 'root listing')
        direct_hits += len(files)
        used.update(dirs)
    need(used == set(range(len(catalog))), 'directory ranges')
    checked = set(observed)
    scanned = set()
    counts = Counter()
    hits = []
    for row in scans['proof']:
        s, n, covered, links, extra, found, *split = row
        need(s not in scanned and OID.fullmatch(s) and 0 <= links <= n and n >= len(found), 'scan')
        scanned.add(s)
        if s in mapping:
            need(set(covered) <= set(roots['roots'][mapping[s]][1]), 'commit scan')
            counts['whole'] += 1
        else:
            need(covered == [direct[s]], 'subtree scan')
            counts['sub'] += 1
        if split:
            error, pieces = split[0]
            need(error and sum(c for _, c in pieces) + len(pieces) <= n, 'split')
            need(all(OID.fullmatch(t) and c >= 0 for t, c in pieces), 'pieces')
            counts['split'] += 1
        need(covered and len(covered) == len(set(covered)) and not checked.intersection(covered),
             'duplicate coverage credit')
        checked.update(covered)
        hits.extend(found)
        counts['recursive_entries_with_repetition'] += n
        counts['nonstandard_case_with_repetition'] += extra
        counts['gitlinks_with_repetition'] += links
    missing = set(range(len(catalog))) - checked
    need({catalog[k] for k in missing} == {s for s, _ in scans['miss']}, 'residual')
    need(all(t in direct or t in mapping for t, _, _ in scans['fail']), 'failed requests')
    need(all(s in mapping or s in {v[2] for v in pending} for _, _, s, _ in scans['root_errors']), 'root errors')
    result = {}
    known = set()
    coverage = set()
    labels = 0
    for repo, ref in zip(roots['repositories'], old, strict=True):
        name = repo['name']
        absent = [v for v in pending if v[0] == name]
        rows = repo['commits']
        done = [row for row in rows if not missing.intersection(roots['roots'][row[3]][1])]
        need(len(rows) + len(absent) == ref['distinct'], 'project heads')
        need(sum(t[2] for t in rows) + sum(v[3] for v in absent) == ref['branches'], 'project aliases')
        n = sum(v[2] for v in done)
        labels += n
        known.update(v[1] for v in done)
        coverage.update(v[3] for v in done)
        result[name] = dict(labels=ref['branches'], checked_labels=n, heads=ref['distinct'],
            verified_heads=len(done), added=sum(v[1] not in prior for v in done), roots=len({v[3] for v in done}))
    need(len(mapping)+len(pending) == 1354, 'head cohort')
    return dict(previous_heads=209, remaining_heads=1145, checked_heads=len(known), checked_labels=labels,
                total_heads=1354, total_labels=1517, completed_additional=len(known)-209,
                unchecked_heads=1354-len(known), unchecked_fraction=(1354-len(known))/1354,
                checked_roots=len(coverage), duplicated_roots=len(known)-len(coverage),
                directory_objects=len(catalog), reused_from_old=len(observed),
                additional_directories=len(checked)-len(observed), unverified_directories=len(missing),
                first_attempt_head_errors=len(scans['root_errors']), initial_recursive_failures=len(scans['fail']),
                receipt_counts=counts, direct_matches=direct_hits, recursive_matches_with_repetition=len(hits),
                candidate_program_reads=0, new_model_scores=0, projects=result)


if __name__ == '__main__':
    print(json.dumps(audit(read('ROOTS.json'), read('SCANS.json')), indent=2, sort_keys=True))
