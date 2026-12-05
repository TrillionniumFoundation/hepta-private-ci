"""Independent exact Fraction / simplex-vertex check of frozen native audit words.

This checker performs no model forward, policy optimization or probability fit.
The previously qualified reader supplies source-bound F64 graph/score words;
all new native digests must match them. Probability/BFS qualification is checked
separately against the pinned independent Decimal implementation.
"""
from fractions import Fraction as Q
from functools import lru_cache
from itertools import product
import hashlib
import math
import struct
import time

S = 1 << 32
ZERO = (Q(0), Q(0))
TERMINAL = (0, 4, 5)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def words(raw, count):
    decoded = bytes.fromhex(raw)
    assert len(decoded) == 8 * count
    values = struct.unpack('<' + 'd' * count, decoded)
    assert all(math.isfinite(v) for v in values)
    return tuple(Q.from_float(v) for v in values)


def probability(raw):
    lo, hi = words(raw, 2)
    lo, hi = max(Q(0), lo), min(Q(1), hi)
    assert lo <= hi
    return lo, hi


def round_fee(word):
    assert 0 <= word <= 1
    exact = word * S
    quotient, remainder = divmod(exact.numerator, exact.denominator)
    return quotient + int(2 * remainder > exact.denominator or
                          (2 * remainder == exact.denominator and quotient % 2))


@lru_cache(maxsize=8192)
def vertices(masses):
    """Enumerate vertices, independently of the Rust greedy allocation."""
    n = len(masses)
    assert 1 <= n <= 3
    assert all(0 <= lo <= hi <= 1 for lo, hi in masses)
    assert sum(p[0] for p in masses) <= 1 <= sum(p[1] for p in masses)
    points = set()
    for free in range(n):
        fixed = [i for i in range(n) if i != free]
        for sides in product((0, 1), repeat=n - 1):
            p = [Q(0)] * n
            for i, side in zip(fixed, sides):
                p[i] = masses[i][side]
            p[free] = 1 - sum(p)
            if masses[free][0] <= p[free] <= masses[free][1]:
                points.add(tuple(p))
    assert points
    return tuple(sorted(points))


def expectation(masses, values):
    points = vertices(tuple(masses))
    assert len(masses) == len(values)
    return (min(sum(p * v[0] for p, v in zip(point, values)) for point in points),
            max(sum(p * v[1] for p, v in zip(point, values)) for point in points))


def realized(action, cost, bit):
    assert action in TERMINAL and bit in (0, 1) and 0 <= cost <= 6 * S
    terminal = 0 if action == 0 else S if (action == 5) == bool(bit) else -S
    return Q(max(-S, terminal - cost), S)


def terminal_value(endpoint, action, cost):
    a, b = (realized(action, cost, bit) for bit in (0, 1))
    values = [a * (1 - p) + b * p for p in endpoint]
    return min(values), max(values)


def terminal_delta(endpoint, old, new, cost):
    per_bit = [realized(new, cost, bit) - realized(old, cost, bit) for bit in (0, 1)]
    values = [per_bit[0] * (1 - p) + per_bit[1] * p for p in endpoint]
    return min(values), max(values)


def sub(a, b):
    return a[0] - b[1], a[1] - b[0]


def intersect(a, b):
    out = max(a[0], b[0]), min(a[1], b[1])
    assert out[0] <= out[1]
    return out


def canonical(value):
    n, d = value.numerator, value.denominator
    assert d & (d - 1) == 0
    if not n:
        return '0', 0
    e = -(d.bit_length() - 1)
    while n % 2 == 0:
        n //= 2
        e += 1
    return format(n, 'x'), e


def hash_value(digest, value):
    n, e = canonical(value)
    encoded = n.encode()
    digest.update(struct.pack('<Q', len(encoded)))
    digest.update(encoded)
    digest.update(struct.pack('<i', e))


def decode_exact(value):
    assert set(value) == {'numerator_hex', 'binary_exponent', 'denominator_u64'}
    n, e, d = int(value['numerator_hex'], 16), value['binary_exponent'], value['denominator_u64']
    assert isinstance(e, int) and isinstance(d, int) and 0 < d <= 128
    assert format(n, 'x') == value['numerator_hex'] and (n % 2 or (n == 0 and e == 0))
    assert -8192 <= e <= 8192 and abs(n).bit_length() <= 8192
    return Q(n, d) * (Q(2) ** e)


def exact_band(value):
    lo, hi = decode_exact(value['lo']), decode_exact(value['hi'])
    assert lo <= hi
    return lo, hi


def counts(bands):
    out = dict(total=0, nonnegative=0, strict_positive=0, exact_zero=0,
               strict_negative=0, unresolved=0, nonnegative_boundary=0)
    for lo, hi in bands:
        out['total'] += 1
        out['nonnegative'] += int(lo >= 0)
        if lo > 0:
            out['strict_positive'] += 1
        elif lo == hi == 0:
            out['exact_zero'] += 1
        elif hi < 0:
            out['strict_negative'] += 1
        elif lo < 0:
            out['unresolved'] += 1
        else:
            out['nonnegative_boundary'] += 1
    out['all_nonnegative'] = out['nonnegative'] == out['total']
    return out


def evaluate(audit, native, deadline):
    rows = audit['rows']
    n = len(rows)
    assert 1 <= n <= 20000 and n == native['native_states']
    endpoints, edges = [], []
    graph = hashlib.sha256(b'hepta.fit53.reference-law-full-state-graph.v1\0')
    fees = hashlib.sha256(b'hepta.ndu-cost-only.actual-fee-words.v1\0')
    scores = hashlib.sha256(b'hepta.ndu-cost-only.policy-score-action-words.v1\0')
    maximum_error = Q(0)
    for i, row in enumerate(rows):
        assert time.monotonic() < deadline and row['native_state_index'] == i
        key = bytes.fromhex(row['state_key_hex'])
        assert sha(key) == row['state_sha256']
        graph.update(struct.pack('<QQ', i, len(key))); graph.update(key)
        graph.update(bytes.fromhex(row['reference_endpoint_f64_le_hex']))
        scores.update(struct.pack('<Q', i))
        decoded_scores = []
        for name in ('baseline_scores_f64_le_hex', 'candidate_scores_f64_le_hex'):
            decoded_scores.append(words(row[name], 6)); scores.update(bytes.fromhex(row[name]))
        old, new = row['baseline_action'], row['candidate_action']
        assert len(row['legal']) == 6 and all(type(v) is bool for v in row['legal'])
        assert type(old) is int and type(new) is int and 0 <= old < 6 and 0 <= new < 6
        assert row['legal'][old] and row['legal'][new]
        for action, decoded in zip((old, new), decoded_scores):
            assert action == max((i for i in range(6) if row['legal'][i]), key=lambda i: (decoded[i], -i))
        scores.update(struct.pack('<QQ', old, new))
        endpoints.append(probability(row['reference_endpoint_f64_le_hex']))
        groups = {}
        for action in (1, 2, 3):
            group = [e for e in row['branches'] if e['action'] == action]
            graph.update(struct.pack('<QQ', action, len(group)))
            converted = []
            for edge in group:
                target = edge['next_native_state_index']
                assert 0 <= target < n and row['state']['tick'] < rows[target]['state']['tick'] <= 6
                mass = probability(edge['normalized_probability_f64_le_hex'])
                fee_word, = words(edge['fee_f64_le_hex'], 1)
                fee = round_fee(fee_word)
                maximum_error = max(maximum_error, abs(fee_word - Q(fee, S)))
                graph.update(struct.pack('<Q', target))
                graph.update(bytes.fromhex(edge['normalized_probability_f64_le_hex']))
                graph.update(bytes.fromhex(edge['fee_f64_le_hex']))
                fees.update(struct.pack('<QQQ', i, action, target))
                fees.update(bytes.fromhex(edge['fee_f64_le_hex'])); fees.update(struct.pack('<Q', fee))
                converted.append((target, fee, mass))
            if group:
                vertices(tuple(e[2] for e in converted))
            groups[action] = converted
        edges.append(groups)
    assert maximum_error <= Q(1, 2 * S)
    assert graph.hexdigest() == audit['environment_graph_sha256'] == native['environment_graph_sha256']
    assert scores.hexdigest() == native['policy_score_action_words_sha256']
    assert fees.hexdigest() == native['fee_conversion_sha256']
    assert decode_exact(native['maximum_individual_fee_conversion_error']) == maximum_error
    domain = {(i, 0) for i in range(n)}
    frontier = list(sorted(domain))
    for i, cost in frontier:
        assert time.monotonic() < deadline
        for group in edges[i].values():
            for target, fee, _ in group:
                c = cost + fee
                assert c <= 6 * S
                item = target, c
                if item not in domain:
                    domain.add(item); frontier.append(item)
                    assert len(domain) <= 65536
    assert len(domain) == native['augmented_states']
    values = [{}, {}, {}]
    def selected(i, cost, action, table):
        if action in TERMINAL:
            return terminal_value(endpoints[i], action, cost)
        group = edges[i][action]
        assert group
        return expectation([e[2] for e in group], [table[e[0], cost + e[1]] for e in group])
    for i, cost in sorted(domain, key=lambda p: (rows[p[0]]['state']['tick'], p), reverse=True):
        assert time.monotonic() < deadline
        old, new = rows[i]['baseline_action'], rows[i]['candidate_action']
        if cost >= 2 * S:
            a = b = (Q(-1), Q(-1)); delta = ZERO
        else:
            a, b = selected(i, cost, old, values[0]), selected(i, cost, new, values[1])
            direct = sub(b, a)
            if old in TERMINAL and new in TERMINAL:
                coupled = terminal_delta(endpoints[i], old, new, cost)
            elif old == new:
                group = edges[i][old]
                coupled = expectation([e[2] for e in group], [values[2][e[0], cost + e[1]] for e in group])
            else:
                coupled = direct
            delta = intersect(direct, coupled)
        for table, band in zip(values, (a, b, delta)):
            table[i, cost] = band
    ordered = sorted(domain)
    all_counts = counts(values[2][key] for key in ordered)
    zero_counts = counts(values[2][i, 0] for i in range(n))
    assert all_counts == native['all_augmented_states'] and zero_counts == native['zero_cost_states']
    digest = hashlib.sha256(b'hepta.ndu-cost-only.augmented-values.v1\0')
    for key in ordered:
        digest.update(struct.pack('<QQ', *key))
        for table in values:
            for bound in table[key]:
                hash_value(digest, bound)
    assert digest.hexdigest() == native['canonical_augmented_values_sha256']
    roots = [v[0, 0] for v in values]
    for name, band in zip(('root_baseline_value', 'root_candidate_value', 'root_cost_only_ndu_gain'), roots):
        assert exact_band(native[name]) == band
    bad = next((p for p in ordered if values[2][p][0] < 0), None)
    witness = native['first_counterexample_or_unresolved']
    if bad is None:
        assert witness is None
    else:
        i, cost = bad
        assert (witness['native_state_index'], witness['cumulative_cost_raw']) == bad
        assert witness['state'] == rows[i]['state'] and witness['state_sha256'] == rows[i]['state_sha256']
        for name, table in zip(('baseline_value', 'candidate_value', 'joint_delta'), values):
            assert exact_band(witness[name]) == table[bad]
        assert witness['certified_negative'] == (values[2][bad][1] < 0)
    assert native['accepted'] == all_counts['all_nonnegative']
    assert native['maximum_cumulative_cost_raw'] == max(c for _, c in domain)
    return {'native_states': n, 'augmented_states': len(domain), 'all_augmented_states': all_counts,
            'zero_cost_states': zero_counts, 'root_gain_exact': [str(v) for v in roots[2]],
            'canonical_augmented_values_sha256': digest.hexdigest(),
            'environment_graph_sha256': graph.hexdigest(),
            'policy_score_action_words_sha256': scores.hexdigest(),
            'fee_conversion_sha256': fees.hexdigest()}, roots[2]
