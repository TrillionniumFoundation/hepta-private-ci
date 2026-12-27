"""Byte-exact hidden/mask aliases, with no head or policy-value execution."""
import hashlib
import numpy as np


def need(value, label):
    if not value:
        raise ValueError(label)


def exact_rows(matrix, target):
    need(matrix.dtype == np.dtype('<f8') and target.dtype == matrix.dtype,
         'stored little-endian binary64 hidden words')
    need(matrix.ndim == 2 and target.shape == (matrix.shape[1],)
         and np.isfinite(matrix).all() and np.isfinite(target).all(), 'complete finite hidden rows')
    words = np.ascontiguousarray(matrix).view(np.uint64)
    query = np.ascontiguousarray(target).view(np.uint64)
    return np.flatnonzero(np.all(words == query, axis=1)).astype(int).tolist()


def mask_words(mask):
    need(len(mask) == 6 and all(type(v) is bool for v in mask) and any(mask), 'six boolean legal actions')
    return np.asarray(mask, dtype=bool).tobytes()


def key(hidden, mask):
    return hashlib.sha256(hidden.tobytes() + mask_words(mask)).hexdigest()


def constraints(payload, hidden, target_key, aliases):
    ids = payload['ids']
    need(ids == sorted(set(ids)) and len(ids) == 272, 'fixed272 selected states')
    states = {s['global_state']: s for s in payload['states']}
    need(set(states) == set(ids), 'complete selected metadata')
    seen, count, matching = [], 0, []
    need(len(payload['choices']) == 272, 'fixed272 groups')
    for index, group in enumerate(payload['choices']):
        members = group['members']
        need(group['group'] == index and members and group['global_members'] == [ids[j] for j in members],
             'canonical alias index identity')
        gs = group['global_members']
        seen.extend(gs)
        legal = [int(a['action']) for a in states[gs[0]]['advantages']]
        need(legal == sorted(set(legal)) and set(legal) <= set(range(6)), 'stored selected legal actions')
        mask = [a in legal for a in range(6)]
        safe = set(legal)
        for g in gs:
            need(hidden[g].tobytes() == hidden[gs[0]].tobytes()
                 and [int(a['action']) for a in states[g]['advantages']] == legal,
                 'exact selected hidden/metadata-mask alias')
            safe &= set(states[g]['safe'])
        need(safe and safe == set(group['safe']) and group['witness'] in safe,
             'original fixed common safe witness')
        group_key = key(hidden[gs[0]], mask)
        need(group_key == group['key_sha256'], 'original group hash')
        comparisons = [[group['witness'], a] for a in legal if a not in safe]
        count += len(comparisons)
        if group_key == target_key:
            need(set(gs) <= set(aliases), 'original selected alias belongs to audited full alias set')
            matching.append({'group': index, 'global_members': gs,
                             'states': [states[g] for g in gs], 'witness': group['witness'],
                             'safe': sorted(safe), 'legal': legal, 'comparison_pairs': comparisons,
                             'WAIT_in_safe': 1 in safe, 'READ_in_safe': 2 in safe,
                             'positive_margin_forbids_WAIT_winner': 1 not in safe})
    need(sorted(seen) == ids and count == payload['comparison_constraints'] == 981
         and count + 2 * len(payload['choices']) + 1 == payload['total_constraints'] == 1526,
         'all original981 comparisons and1526 constraints')
    return {'original_selected_states': 272, 'original_groups': 272,
            'original_score_comparisons': 981, 'original_total_constraints': 1526,
            'matching_groups': matching,
            'alias_WAIT_forbidden_by_fixed_comparisons': any(g['positive_margin_forbids_WAIT_winner'] for g in matching),
            'scope': 'Existing fixed-source-H49 witness constraints only, not root-floor feasibility'}
