"""Independent metadata/word join component, not an executable native reader.

Call only after the separate artifact/normal/source/proof/custody verifier and
an actual-schema-specific decoder have succeeded. This source evaluates no
Core and computes no expected value. The adjacent official_measurements decoder reads candidate_native values from
the complete official measurements.observations bytes; never from expected.
The full normal/proof/custody gate remains a separate required verifier.
"""
import re

ROLES = {'sum': ('q13_sum', '94550d78d835ca51fdbbb6bcb3d4931c0003ae0282d561ebb5e41b9dd583436c'),
         'affine': ('q13_affine', 'b6df8eb53acf63c6a80343ede335e61f321df308cf6e9c26f6d1b8c9f25550f7')}
SLOTS = 24 * 188


def require(test, reason):
    if not test:
        raise ValueError(reason)


def u64_decimal(value):
    require(type(value) is str and re.fullmatch(r'0|[1-9][0-9]{0,19}', value) is not None,
            'canonical decimal string required; no JS numeric projection')
    require(int(value) < (1 << 64), 'uint64 range')
    return value


def args(words, mode):
    require(type(words) is list and len(words) == 5 and type(mode) is bool,
            'five string words and bool mode')
    return [u64_decimal(w) for w in words] + [mode]


def route(global_case):
    require(type(global_case) is int and 0 <= global_case < SLOTS, 'logical original case')
    ci, step = divmod(global_case, 6)
    if step < 5:
        n = 5 * ci + step
        return 'sum', n // 188, n % 188
    return 'affine', 20 + ci // 188, ci % 188


def mapping_index(mapping):
    require(type(mapping) is list and len(mapping) == SLOTS, 'all4512 MAP rows required')
    positions, globals_ = {}, {}
    for m in mapping:
        require(type(m) is dict, 'MAP row object')
        g = m['global_case']
        role, batch, local = route(g)
        ci, step = divmod(g, 6)
        require(type(m['batch']) is int and type(m['case_in_batch']) is int and
                m['batch'] == batch and m['case_in_batch'] == local, 'exact role permutation')
        require(m['role'] == role and m['function'] == ROLES[role][0] and
                m['core']['sha256'] == ROLES[role][1], 'exact role/source Core')
        require(m['class_index'] == ci and m['step'] == step, 'class and step identity')
        require(type(m['mode_boolean']) is bool and m['mode_boolean'] is (step == 5),
                'exact mode for role')
        actual_args = args(m['arguments_decimal_strings'], m['mode_boolean'])
        if step == 5:
            require(actual_args[1] in ('21203', '32768'), 'closed affine alpha domain')
        # For steps0..4, f1 is arbitrary uint64 and has no alpha restriction.
        u64_decimal(m['expected_u64_decimal_string'])
        expected_edges = ([{'from_global_case': 6 * ci + j, 'argument_index': j} for j in range(4)]
                          if step == 4 else [{'from_global_case': 6 * ci + 4, 'argument_index': 0}]
                          if step == 5 else [])
        require(m['incoming_edges'] == expected_edges, 'original five edges exactly')
        position = (batch, local)
        require(g not in globals_ and position not in positions, 'no duplicate logical or physical case')
        globals_[g] = m
        positions[position] = g
    require(set(globals_) == set(range(SLOTS)), 'complete original global coverage')
    require(set(positions) == {(b, j) for b in range(24) for j in range(188)}, 'complete role batch coverage')
    return positions, globals_


def join_verified_native_records(audit, mapping, records, verified_batch_chains):
    """Join only already-decoded official-native records and complete chains.

    This function does NOT validate service responses or make an independent
    end-to-end PASS decision. Its return describes only this join component.
    verified_batch_chains are products of the future full verifier, not user
    authorization/summary flags. Do not wire this until that verifier exists.
    """
    positions, globals_ = mapping_index(mapping)
    require(type(verified_batch_chains) is list and len(verified_batch_chains) == 24,
            '24 complete actual chain products required')
    contexts = set()
    chain_by_batch = {}
    for c in verified_batch_chains:
        b = c['batch']
        require(type(b) is int and 0 <= b < 24 and b not in chain_by_batch, 'unique actual batch chain')
        role = 'sum' if b < 20 else 'affine'
        require(c['source_core_sha256'] == ROLES[role][1] and c['core_role'] == role,
                'proof/workload chain role and source')
        require(c['lowering_refinement_status'] == 'proved' and c['evaluate_completed'] is True,
                'unknown proof or missing evaluation cannot yield joined actuals')
        require(c['context_id'] not in contexts, '24 independent contexts')
        contexts.add(c['context_id'])
        chain_by_batch[b] = c
    require(type(records) is list and len(records) == SLOTS, 'all4512 official records required')
    returned = {}
    for r in records:
        require(type(r) is dict, 'actual decoded record object')
        b, local = r['batch'], r['case_in_batch']
        require(type(b) is int and type(local) is int and (b, local) in positions,
                'actual batch/local must have an explicit MAP row')
        g = positions[(b, local)]  # Deliberately NOT b*188+local.
        require(g not in returned, 'no duplicate actual word')
        m = globals_[g]
        require(r['role'] == 'candidate_native' and r['core_role'] == m['role'] and
                r['function'] == m['function'] and r['status'] == 'returned',
                'genuine candidate-native return for the role')
        require(r['official_artifact_sha256'] in audit.artifact_paths and
                type(r['official_json_pointer']) is str and r['official_json_pointer'].startswith('/'),
                'complete official raw artifact provenance')
        require(r['official_artifact_sha256'] in chain_by_batch[b]['candidate_observation_artifact_sha256s'],
                'case observation belongs to its proved/evaluated batch chain')
        require(type(r['arguments']) is list and len(r['arguments']) == 6 and
                type(r['arguments'][5]) is bool, 'exact official six argument projection')
        actual_args = args(r['arguments'][:5], r['arguments'][5])
        require(actual_args == args(m['arguments_decimal_strings'], m['mode_boolean']),
                'actual native invocation words/mode unchanged')
        require(type(r['values']) is list and len(r['values']) == 1, 'one actual returned word')
        actual = u64_decimal(r['values'][0])
        audit.check('actual:copied-expected:%d' % g, actual == m['expected_u64_decimal_string'])
        returned[g] = {'record': r, 'value': actual, 'arguments': actual_args}
    require(set(returned) == set(range(SLOTS)), 'complete actual global coverage')
    edges = cross_batch = 0
    for g, m in globals_.items():
        for edge in m['incoming_edges']:
            src, k = edge['from_global_case'], edge['argument_index']
            audit.check('actual:composition-edge:%d:%d' % (src, g),
                        returned[src]['value'] == returned[g]['arguments'][k])
            edges += 1
            cross_batch += int(globals_[src]['batch'] != m['batch'])
    require(edges == 3760, 'all752x5 actual edges required')
    audit.save('ROLE_JOIN_ACTUAL_WORDS.json', {'records': [returned[g]['record'] for g in range(SLOTS)],
                'logical_original_global_ids': list(range(SLOTS)), 'native_words': SLOTS,
                'edges': edges, 'cross_batch_edges': cross_batch,
                'source_Core_execution_here': False, 'native_execution_here': False})
    return {'component': 'explicit-role-global-join', 'native_words_joined': SLOTS,
            'edge_equalities': edges, 'cross_batch_edges': cross_batch,
            'whole_reader_admission_granted': False, 'performance_claim': False}
