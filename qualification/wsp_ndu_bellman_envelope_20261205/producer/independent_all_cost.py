"""Independent Fraction/simplex-vertex proof check over previously frozen graphs.

No forward, optimizer or new law is invoked. Recursive fixed-policy path terms
are memoized independently of Rust's reverse-DAG construction. Every exact
endpoint, coverage digest and acceptance flag must match native output.
"""
from functools import lru_cache
import hashlib
import struct
import time

import independent_finite_primitives as f

S, Q, TERMINAL = f.S, f.Q, f.TERMINAL


def parse_graph(audit, native, deadline):
    rows = audit['rows']
    n = len(rows)
    assert 0 < n <= 20000 and native['native_states'] == n
    endpoints, edges, actions = [], [], []
    graph = hashlib.sha256(b'hepta.fit53.reference-law-full-state-graph.v1\0')
    fees = hashlib.sha256(b'hepta.ndu-cost-only.actual-fee-words.v1\0')
    scores = hashlib.sha256(b'hepta.ndu-cost-only.policy-score-action-words.v1\0')
    maximum_error = Q(0)
    for i, row in enumerate(rows):
        assert time.monotonic() < deadline and row['native_state_index'] == i
        assert 0 <= row['state']['tick'] <= 6
        key = bytes.fromhex(row['state_key_hex'])
        assert f.sha(key) == row['state_sha256']
        graph.update(struct.pack('<QQ', i, len(key))); graph.update(key)
        graph.update(bytes.fromhex(row['reference_endpoint_f64_le_hex']))
        scores.update(struct.pack('<Q', i))
        legal = row['legal']
        assert len(legal) == 6 and all(type(v) is bool for v in legal)
        old, new = row['baseline_action'], row['candidate_action']
        assert all(type(a) is int and 0 <= a < 6 and legal[a] for a in (old, new))
        for action, name in [(old, 'baseline_scores_f64_le_hex'), (new, 'candidate_scores_f64_le_hex')]:
            decoded = f.words(row[name], 6)
            assert action == max((a for a in range(6) if legal[a]), key=lambda a: (decoded[a], -a))
            scores.update(bytes.fromhex(row[name]))
        scores.update(struct.pack('<QQ', old, new)); actions.append((old, new))
        endpoints.append(f.probability(row['reference_endpoint_f64_le_hex']))
        groups = {}
        for action in (1, 2, 3):
            group = [e for e in row['branches'] if e['action'] == action]
            assert len(group) <= 3
            graph.update(struct.pack('<QQ', action, len(group)))
            converted = []
            for edge in group:
                target = edge['next_native_state_index']
                assert legal[action] and 0 <= target < n
                assert row['state']['tick'] < rows[target]['state']['tick'] <= 6
                mass = f.probability(edge['normalized_probability_f64_le_hex'])
                fee_word, = f.words(edge['fee_f64_le_hex'], 1)
                fee = f.round_fee(fee_word)
                maximum_error = max(maximum_error, abs(fee_word - Q(fee, S)))
                graph.update(struct.pack('<Q', target))
                graph.update(bytes.fromhex(edge['normalized_probability_f64_le_hex']))
                graph.update(bytes.fromhex(edge['fee_f64_le_hex']))
                fees.update(struct.pack('<QQQ', i, action, target))
                fees.update(bytes.fromhex(edge['fee_f64_le_hex'])); fees.update(struct.pack('<Q', fee))
                converted.append((target, fee, mass))
            if group:
                f.vertices(tuple(e[2] for e in converted))
            groups[action] = converted
        edges.append(groups)
    assert maximum_error <= Q(1, 2 * S)
    assert graph.hexdigest() == audit['environment_graph_sha256'] == native['environment_graph_sha256']
    assert fees.hexdigest() == native['fee_conversion_sha256']
    assert scores.hexdigest() == native['policy_score_action_words_sha256']
    assert f.decode_exact(native['maximum_individual_fee_conversion_error']) == maximum_error
    return rows, endpoints, edges, actions


def construction(rows, edges, actions, limit, deadline):
    """Enumerate all fixed-policy suffix types; never use measured gains."""
    inserted_terms = 0

    @lru_cache(maxsize=None)
    def paths(policy, i):
        nonlocal inserted_terms
        assert time.monotonic() < deadline
        action = actions[i][policy]
        result = set()
        if action in TERMINAL:
            result.add((S if action == 0 else 2 * S, 0))
            assert inserted_terms < 262144
            inserted_terms += 1
        else:
            assert edges[i][action]
            for target, fee, _ in edges[i][action]:
                for threshold, future in paths(policy, target):
                    term = threshold, fee + future
                    assert term[1] <= 6 * S and time.monotonic() < deadline
                    if term not in result:
                        assert inserted_terms < 262144
                        result.add(term); inserted_terms += 1
        return frozenset(result)

    n = len(rows)
    terms = [[paths(p, i) for i in range(n)] for p in (0, 1)]
    term_hash = hashlib.sha256(b'hepta.ndu-all-cost.suffix-terms.v1\0')
    for p, table in enumerate(terms):
        term_hash.update(struct.pack('<Q', p))
        for i, suffixes in enumerate(table):
            assert time.monotonic() < deadline
            term_hash.update(struct.pack('<QQ', i, len(suffixes)))
            for pair in sorted(suffixes):
                term_hash.update(struct.pack('<QQ', *pair))
    knots, seed = [], set()
    knot_hash = hashlib.sha256(b'hepta.ndu-all-cost.comparison-knots.v1\0')
    for i in range(n):
        values = {0, 2 * S}
        for policy in terms:
            for threshold, future in policy[i]:
                assert time.monotonic() < deadline
                if threshold > future:
                    assert len(values) < limit or threshold - future in values
                    values.add(threshold - future)
        knots.append(frozenset(values))
        knot_hash.update(struct.pack('<QQ', i, len(values)))
        for c in sorted(values):
            assert time.monotonic() < deadline and len(seed) < limit
            seed.add((i, c)); knot_hash.update(struct.pack('<Q', c))
    domain, queue = set(seed), list(sorted(seed))
    for i, c in queue:
        assert time.monotonic() < deadline
        if c == 2 * S:
            continue
        for action in sorted(set(actions[i]) - set(TERMINAL)):
            for target, fee, _ in edges[i][action]:
                item = target, min(2 * S, c + fee)
                if item not in domain:
                    assert time.monotonic() < deadline and len(domain) < limit
                    domain.add(item); queue.append(item)
    query_hash = hashlib.sha256(b'hepta.ndu-all-cost.query-domain.v1\0')
    for key in sorted(domain):
        assert time.monotonic() < deadline
        query_hash.update(struct.pack('<QQ', *key))
    return knots, seed, domain, {
        'canonical_suffix_terms_sha256': term_hash.hexdigest(),
        'canonical_comparison_knots_sha256': knot_hash.hexdigest(),
        'canonical_query_domain_sha256': query_hash.hexdigest(),
        'baseline_terminal_type_fee_terms': sum(map(len, terms[0])),
        'candidate_terminal_type_fee_terms': sum(map(len, terms[1]))}


def evaluate(audit, native, deadline, remaining=131072):
    rows, endpoints, edges, actions = parse_graph(audit, native, deadline)
    limit = min(65536, remaining)
    knots, seed, domain, pins = construction(rows, edges, actions, limit, deadline)
    assert native['maximum_evaluation_queries'] == limit
    assert native['maximum_suffix_terms'] == 262144
    assert native['comparison_knots'] == len(seed) and native['evaluation_queries'] == len(domain)
    for key, value in pins.items():
        assert native[key] == value, key
    values = [{}, {}, {}]

    def selected(i, c, action, table):
        if action in TERMINAL:
            return f.terminal_value(endpoints[i], action, c)
        group = edges[i][action]
        assert group
        return f.expectation([e[2] for e in group], [table[e[0], min(2 * S, c + e[1])] for e in group])

    for i, c in sorted(domain, key=lambda pair: (rows[pair[0]]['state']['tick'], pair), reverse=True):
        assert time.monotonic() < deadline
        old, new = actions[i]
        if c == 2 * S:
            a = b = (Q(-1), Q(-1)); delta = f.ZERO
        else:
            a, b = selected(i, c, old, values[0]), selected(i, c, new, values[1])
            direct = f.sub(b, a)
            if old in TERMINAL and new in TERMINAL:
                coupled = f.terminal_delta(endpoints[i], old, new, c)
            elif old == new:
                group = edges[i][old]
                coupled = f.expectation([e[2] for e in group], [values[2][e[0], min(2 * S, c + e[1])] for e in group])
            else:
                coupled = direct
            delta = f.intersect(direct, coupled)
        for table, band in zip(values, (a, b, delta)):
            table[i, c] = band
    query_counts = f.counts(values[2][key] for key in sorted(domain))
    knot_counts = f.counts(values[2][key] for key in sorted(seed))
    zero_counts = f.counts(values[2][i, 0] for i in range(len(rows)))
    assert native['evaluation_query_diagnostics'] == query_counts
    assert native['all_comparison_knots'] == knot_counts and native['zero_cost_states'] == zero_counts
    for keys, prefix, field in [
            (domain, b'hepta.ndu-all-cost.query-values.v1\0', 'canonical_query_values_sha256'),
            (seed, b'hepta.ndu-all-cost.comparison-values.v1\0', 'canonical_comparison_values_sha256')]:
        digest = hashlib.sha256(prefix)
        for key in sorted(keys):
            assert time.monotonic() < deadline
            digest.update(struct.pack('<QQ', *key))
            for table in values:
                for bound in table[key]:
                    f.hash_value(digest, bound)
        assert native[field] == digest.hexdigest(), field
        pins[field] = digest.hexdigest()
    roots = [table[0, 0] for table in values]
    for key, band in zip(('root_baseline_value', 'root_candidate_value', 'root_cost_only_ndu_gain'), roots):
        assert f.exact_band(native[key]) == band
    bad = next((key for key in sorted(seed) if values[2][key][0] < 0), None)
    witness = native['first_counterexample_or_unresolved']
    if bad is None:
        assert witness is None
    else:
        i, cost = bad
        assert (witness['native_state_index'], witness['extra_cost_raw']) == bad
        assert witness['state'] == rows[i]['state'] and witness['state_sha256'] == rows[i]['state_sha256']
        assert (witness['baseline_action'], witness['candidate_action']) == actions[i]
        for field, table in zip(('baseline_value', 'candidate_value', 'joint_delta'), values):
            assert f.exact_band(witness[field]) == table[bad]
        assert witness['certified_negative'] == (values[2][bad][1] < 0)
    assert native['accepted'] == native['all_native_states_all_nonnegative_costs_proved'] == knot_counts['all_nonnegative']
    assert native['complete_fixed_policy_suffixes'] is True
    assert native['continuous_nonnegative_cost_extension'] is True
    assert native['comparison_interval_raw'] == [0, 2 * S]
    assert native['cost_at_or_above_2S_merged'] is True
    assert native['extra_cost_changes_policy_features'] is False
    assert native['extra_cost_changes_legality_or_law'] is False
    assert native['native_charges_feature_preserved'] is True
    return dict(pins, native_states=len(rows), comparison_knots=len(seed), evaluation_queries=len(domain),
                all_comparison_knots=knot_counts, zero_cost_states=zero_counts,
                root_gain_exact=[str(x) for x in roots[2]], first_counterexample_or_unresolved=witness), roots[2]
