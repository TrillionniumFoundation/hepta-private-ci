"""Restore already frozen Actor gate metadata; no witness choice or linear compilation."""


def need(ok, why):
    if not ok:
        raise ValueError(why)


def restore_membership(witnesses, rows, sizes, forced_expected, cost):
    groups, membership, tuples = {}, {}, []
    for w in witnesses:
        gid = w['group_index']
        need(type(gid) is int and gid >= 0 and gid not in groups, 'distinct saved group id')
        legal, safe = w['legal'], w['safe_intersection']
        need(legal == sorted(set(legal)) and safe == sorted(set(safe)) and safe
             and set(safe).issubset(legal) and w['witness'] in safe, 'valid saved witness metadata')
        forced = w['witness'] if w['forced_target_or_path'] else None
        need(forced == forced_expected.get(gid), 'same five saved forced witnesses')
        groups[gid] = {'safe': safe, 'forced': forced, 'legal': legal}
        for wi, i in w['members']:
            need(type(wi) is int and type(i) is int and 0 <= wi < len(sizes)
                 and 0 <= i < sizes[wi] and (wi, i) not in membership, 'saved member domain/partition')
            membership[(wi, i)] = gid
            cost['restored_membership_states'] += 1
        for competitor in w['competitors']:
            need(competitor in legal and competitor != w['witness'], 'saved comparison indices')
            tuples.append((gid, w['witness'], competitor))
        cost['restored_witness_records'] += 1
    need(set(membership) == {(wi, i) for wi, n in enumerate(sizes) for i in range(n)},
         'all fixed states restored once')
    need(set(forced_expected).issubset(groups), 'all preselected forced keys present')
    need(len(rows) == len(tuples), 'complete saved comparison list')
    for i, (row, expected) in enumerate(zip(rows, tuples)):
        need(row['row_index'] == i and (row['group_index'], row['witness'], row['competitor']) == expected,
             'saved row order and declared comparator tuple; no new comparison coefficients')
        cost['saved_comparison_metadata_records_checked'] += 1
    return {'groups': groups, 'membership': membership}


def restore_for_frozen_worlds(saved, witnesses, rows, cost):
    choice = saved['selected']['selected']
    need((choice['rank'], choice['world'], choice['state'], choice['target_action']) == (2, 1, 86, 2),
         'same selected target')
    forced = {}
    for row in choice['required_groups']:
        need(len(row['required_actions']) == 1, 'same original alias requirement')
        forced[row['group_index']] = row['required_actions'][0]
    need(len(forced) == 5 and len(witnesses) == 4448 and len(rows) == 10322,
         'exact observed first-construction metadata extent')
    result = restore_membership(witnesses, rows, [w['n'] for w in saved['fresh']], forced, cost)
    for w in witnesses:
        expected = bytes.fromhex(w['saved_R3_scores_F64_hex'])
        need(len(expected) == 48, 'six saved F64 score words')
        for wi, i in w['members']:
            rec = saved['fresh'][wi]
            need(rec['baseline']['q'][i].tobytes() == expected, 'original saved score words unchanged')
            need([a for a, legal in enumerate(rec['masks'][i]) if legal] == w['legal'],
                 'same saved legal mask')
            cost['saved_R3_score_word_equalities'] += 6
    need(cost['restored_membership_states'] == 7140 and cost['saved_R3_score_word_equalities'] == 42840,
         'complete fixed metadata restoration')
    return result
