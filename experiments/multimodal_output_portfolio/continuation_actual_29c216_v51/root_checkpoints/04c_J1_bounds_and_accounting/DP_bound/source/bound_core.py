"""A new finite text-language upper bound for the unchanged af26 objective.

New proof calculations on root-admitted saved inputs; no candidate generation,
original codec/native/model execution, or independent provenance admission.
All non-integer arithmetic below is exact Fraction arithmetic.
"""
from fractions import Fraction as F
import hashlib
from ieee64_exact import need, bounded, word, exact, rne, hexword, Words, compensated_two

PROFILE = 'ndu.j1.text-bottleneck-bound.v1'
PRODUCER_SOURCE = 'af26cc3ef88c7435841120f484868056ae1c7f7add606a7c2d2a0e091da61d34'
PRODUCER_JOB = '1a2bfd3a530-49c7-10923'
PACKET = 'd5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90'
PREFERENCE = 'ea3c77cb68c4c605bb89aab8706fd4f4c942feb6b33e83108534110d5abe40c6'
HARD_DEFINITION = '2ea189cb90acd3669e6b8310950ad51c63cb952a8db18787738741c74cc71b44'
PARENT = 'cd8277b8932de522a5c56b94deebb3a186f05f8eb391df8707dea811373150b0'
LAW = 'f05a10f2c08b09f628dc062bbf6d03029eecbd5f5b336f8d17734028e2efc38a'
NATIVE_COMMIT = 'b066437990dae3b4950ac2711bcf3f7ac8f54d08'
NATIVE_BUILD = '74d0d69f23584a41098737b72d9ef5e67fe4a6ec6f0969bdb474c31615bd4dd9'
NATIVE_BINARY = '9f2eaa5454f73f8e833703f341d7b01151bfbf0e801f8f9594c3562e76e9b291'
READER_SOURCE = '935cbe5935dc8323e2a820343144448ac1d01a525c92c84699f9e0ff8c1d4753'
ARCHIVE = {'bytes': 61538327, 'members': 5277,
    'sha256': 'e00c4f3b39f62a04e041a2fc567ec57e6e862c82c0656f1d44da763c59960381'}
ARCHIVE_REPORT = {'bytes': 963616,
    'sha256': '5d37b99f728dc4c0ca049726b489eb9261dbbbc9e3c577a8ca930427cf2ba789'}
RECORDS = {
    'observed_public': ('encoder_gc.actual_observed_public', None),
    'fixed_preference': ('j1.fixed_exogenous_preference', None),
    'hard_definition': ('j1.actual_hard_definition', None),
    'fixed_fees': ('j1.fixed_fee_contract', None),
    'stop_bundle': ('j1.complete_bundle', 'before_emit'),
    'stop_hard': ('j1.bound_hard_return', 'before_score'),
    'target_release': ('j1.target_cache.return', 'before_closed'),
    'hard_objective': ('j1.hard_objective.complete_return', 'before_hard_objective'),
}
ASCII = tuple(range(33, 127))
A, KAPPA, P = F(17, 16), F(1, 32), F(1, 2000)
MEAN_ERROR = F(1, 1 << 49)


def rational(value):
    need(type(value) is dict and set(value) == {'numerator', 'denominator'}, 'Exact rational schema')
    n, d = value['numerator'], value['denominator']
    need(type(n) is str and type(d) is str and len(n) <= 1300 and len(d) <= 1300, 'Bounded rational strings')
    numerator, denominator = int(n), int(d)
    need(str(numerator) == n and str(denominator) == d and denominator > 0, 'Canonical integer strings')
    result = bounded(F(numerator, denominator))
    need(result.numerator == numerator and result.denominator == denominator, 'Reduced rational')
    return result


def ratio(value):
    value = bounded(value)
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def digest(value):
    need(type(value) is str and len(value) == 64 and value != '0' * 64
        and all(c in '0123456789abcdef' for c in value), 'Original complete digest')
    return value


def pin_record(value):
    need(type(value) is dict and set(value) == {'bytes', 'sha256'}
        and type(value['bytes']) is int and 0 < value['bytes'] <= 4 << 20,
        'Bounded original small-file pin')
    digest(value['sha256'])
    return value


def reader_admission(value):
    need(type(value) is dict and set(value) == {'reader_source_sha256', 'job_id',
        'result', 'process', 'receipt', 'root_admitted_full_saved_semantics'},
        'Actual independent reader admission, no null template')
    need(value['reader_source_sha256'] == READER_SOURCE
        and type(value['job_id']) is str and 1 <= len(value['job_id']) <= 128
        and all(c in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in value['job_id'])
        and value['root_admitted_full_saved_semantics'] is True,
        'Root-admitted actual frozen reader PASS required before extraction')
    for key in ('result', 'process', 'receipt'):
        pin_record(value[key])
    return value


def extraction(value, bodies):
    need(type(value) is dict and set(value) == {'schema', 'producer_archive',
        'producer_archive_report', 'reader_admission', 'source_records', 'body_pins'},
        'Complete minimal extraction mapping')
    need(value['schema'] == PROFILE + '.extraction'
        and value['producer_archive'] == ARCHIVE
        and value['producer_archive_report'] == ARCHIVE_REPORT,
        'Exact original archive and report, never uploaded as private minimal input')
    reader_admission(value['reader_admission'])
    rows = value['source_records']
    need(type(rows) is dict and set(rows) == set(RECORDS), 'All eight original source records')
    sequences = set()
    for name, (label, phase) in RECORDS.items():
        row = rows[name]
        need(type(row) is dict and set(row) == {'name', 'sequence', 'label', 'phase', 'bytes', 'sha256'}
            and type(row['sequence']) is int and 1 <= row['sequence'] <= 100000
            and row['name'] == '%06d.json' % row['sequence'] and row['label'] == label
            and type(row['phase']) is str and 0 < len(row['phase']) <= 128
            and (phase is None or row['phase'] == phase), 'Original complete source entry descriptor')
        pin_record({k: row[k] for k in ('bytes', 'sha256')})
        sequences.add(row['sequence'])
    need(len(sequences) == len(RECORDS), 'Eight distinct source records')
    need(rows['stop_bundle']['sequence'] < rows['target_release']['sequence']
        < rows['stop_hard']['sequence'] < rows['hard_objective']['sequence'],
        'Original generation precedes target release and hard scoring')
    need(type(value['body_pins']) is dict and set(value['body_pins']) == set(bodies),
        'Every minimal original text body has a source pin')
    for name, raw in bodies.items():
        need(value['body_pins'][name] == {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
            'Exact extracted original text bytes')


def text_bytes(value):
    need(type(value) is str and len(value) <= 126 and len(value) % 2 == 0
        and all(c in '0123456789abcdef' for c in value), 'Canonical at-most63 text bytes')
    raw = bytes.fromhex(value)
    raw.decode('utf8', 'strict')
    return raw


def observed_support(observed):
    offset, missing = 0, []
    for index, character in enumerate(observed.decode('utf8')):
        if index % 2 and not character.isspace():
            need(character == '_', 'Original observed damage contract')
            missing.append(offset)
        offset += len(character.encode('utf8'))
    need(offset == len(observed) and len(missing) >= 4, 'Original fixed four text slots')
    return tuple(missing), tuple(missing[:4])


def distance_table(domains, target, check):
    """Exact min edit distance over the Cartesian product of byte sets."""
    need(len(domains) <= 63 and len(target) <= 63, 'Finite original text extents')
    need(all(type(s) is tuple and 1 <= len(s) <= 94 and tuple(sorted(set(s))) == s
        and all(type(x) is int and 0 <= x <= 255 for x in s) for s in domains), 'Finite allowed byte sets')
    table = [list(range(len(target) + 1))]
    cells = 0
    for i, allowed in enumerate(domains, 1):
        check()
        previous, row = table[-1], [i]
        for j, expected in enumerate(target, 1):
            row.append(min(row[-1] + 1, previous[j] + 1,
                previous[j - 1] + int(expected not in allowed)))
            cells += 1
        table.append(row)
    need(cells <= 3969, 'At most63 by63 non-boundary recurrence cells')
    i, j, witness = len(domains), len(target), [None] * len(domains)
    while i or j:
        if i and j and table[i][j] == table[i-1][j-1] + int(target[j-1] not in domains[i-1]):
            witness[i-1] = target[j-1] if target[j-1] in domains[i-1] else domains[i-1][0]
            i -= 1; j -= 1
        elif i and table[i][j] == table[i-1][j] + 1:
            witness[i-1] = domains[i-1][0]
            i -= 1
        else:
            need(j and table[i][j] == table[i][j-1] + 1, 'Exact DP traceback relation')
            j -= 1
    need(all(x is not None for x in witness), 'Every relaxed output byte assigned')
    return {'distance': table[-1][-1], 'table': table, 'recurrence_cells': cells,
        'relaxed_language_witness_hex': bytes(witness).hex(), 'allocation_witness': False}


def polynomial(value):
    return bounded(A * value + KAPPA * value ** 3)


def ideal_root_interval(rhs, check):
    lo, hi = min(F(0), rhs / A), max(F(0), rhs / A)
    for _ in range(128):
        check()
        middle = (lo + hi) / 2
        if polynomial(middle) >= rhs:
            hi = middle
        else:
            lo = middle
    need(polynomial(lo) <= rhs <= polynomial(hi), 'Exact increasing cubic enclosure')
    return lo, hi


def native_mean_envelope(law, child_upper, operations):
    need(type(law) is dict and set(law) == {'q_word', 'p_word', 'maximum_weight_word',
        'scaled_total_weight_word', 'normalized_weight_minus_word', 'normalized_weight_plus_word'}, 'Minimal actual native law words')
    q, p = word(law['q_word']), word(law['p_word'])
    need(F(1, 16) <= exact(p) <= F(15, 16)
        and operations.op('q=RN(1-p)', 'sub', rne(F(1)), p) == q, 'Original fixed interior two-atom law')
    maximum = q if exact(q) >= exact(p) else p
    need(hexword(maximum) == law['maximum_weight_word'], 'Original source maximum-weight word')
    minus = operations.op('scaled.minus', 'div', q, maximum)
    plus = operations.op('scaled.plus', 'div', p, maximum)
    total = compensated_two(minus, plus, operations)
    need(hexword(total) == law['scaled_total_weight_word'], 'Exact original two-atom compensated total')
    for name, value in (('minus', minus), ('plus', plus)):
        actual = operations.op('normalized.' + name, 'div', value, total)
        need(hexword(actual) == law['normalized_weight_' + name + '_word'], 'Original diagnostic normalization word')
    need(F(0) < exact(minus) <= 1 and F(0) < exact(plus) <= 1
        and exact(total) >= 1 and exact(plus) <= exact(total), 'Source-specific mean-contraction premises')
    u, eta, width, magnitude = F(1, 1 << 53), F(1, 1 << 1075), F(3, 2), F(1)
    e1 = u * width + eta
    e2 = u * (width + e1) + eta
    e3 = u * (width + e1 + e2) + eta
    e4 = u * (magnitude + width + e1 + e2 + e3) + eta
    need(e1 + e2 + e3 + e4 <= MEAN_ERROR, 'Exact uniform roundoff proof below2^-49')
    upper_word = rne(child_upper)
    need(F(-1, 2) <= exact(upper_word) <= 1, 'Original successful child box upper bound')
    mean_upper_word = rne(exact(upper_word) + MEAN_ERROR)
    return mean_upper_word, {'child_upper_word': hexword(upper_word),
        'mean_upper_word': hexword(mean_upper_word), 'uniform_absolute_error': ratio(MEAN_ERROR),
        'error_terms': tuple(ratio(e) for e in (e1, e2, e3, e4)),
        'actual_convex_coefficient': ratio(exact(plus) / exact(total)),
        'normalized_diagnostic_words_not_substituted_for_centered_mean': True,
        'bound_applies_to_every_successful_original_child_pair': True}


def calculate(data, check):
    need(type(data) is dict and set(data) == {'schema', 'producer_source', 'producer_job',
        'fixed_identities', 'texts', 'stop_qualities', 'stop_exact', 'stop_word', 'fees',
        'native_law_words', 'native_binding', 'original_extraction'}, 'Exact finite-bound input schema')
    need(data['schema'] == PROFILE + '.input' and data['producer_source'] == PRODUCER_SOURCE
        and data['producer_job'] == PRODUCER_JOB, 'Frozen af26 actual source and run')
    need(data['fixed_identities'] == {'packet': PACKET, 'preference': PREFERENCE,
        'hard_definition': HARD_DEFINITION, 'parent': PARENT, 'law': LAW}, 'Original fixed objective, parent, law and packet')
    native = data['native_binding']
    need(type(native) is dict and native.get('profile') == 'ndu.native-c0.numeric.v1'
        and native.get('base_native_commit') == NATIVE_COMMIT
        and native.get('build_source_manifest_sha256') == NATIVE_BUILD
        and native.get('binary_sha256') == NATIVE_BINARY, 'Original native source/build binding, never a Colab execution claim')
    texts = data['texts']
    need(type(texts) is dict and set(texts) == {'observed_utf8_hex', 'stop_utf8_hex', 'target_utf8_hex'}, 'Three already-saved text bodies')
    observed, stop, target = (text_bytes(texts[k]) for k in ('observed_utf8_hex', 'stop_utf8_hex', 'target_utf8_hex'))
    extraction(data['original_extraction'], {'observed': observed, 'stop': stop, 'target': target})
    missing, selected = observed_support(observed)
    need(len(stop) == len(observed)
        and all(stop[i] == observed[i] for i in range(len(stop)) if i not in missing)
        and all(stop[i] in ASCII for i in missing), 'Actual Stop preserves observed bytes and ASCII support')
    damaged = ''.join(c if c.isspace() or i % 2 == 0 else '_' for i, c in enumerate(target.decode('utf8'))).encode('utf8')
    need(damaged == observed, 'Original post-generation text corruption contract')
    need(type(data['stop_qualities']) is list and len(data['stop_qualities']) == 4, 'Four original exact Stop qualities')
    qs = tuple(rational(x) for x in data['stop_qualities'])
    need(all(F(0) <= x <= 1 for x in qs), 'Original quality domain')
    fees = data['fees']
    need(type(fees) is dict and set(fees) == {'identity', 'common_sunk', 'terminal_emit',
        'one_joint_physical_refine', 'terminal_paid', 'outside_paid', 'stop_total', 'paid_total'}, 'Original fixed whole-block fees')
    digest(fees['identity'])
    f = {k: rational(v) for k, v in fees.items() if k != 'identity'}
    need(all(F(0) <= v <= F(1, 16) for v in f.values())
        and f['terminal_paid'] == f['terminal_emit'] + 4 * P
        and f['outside_paid'] == f['common_sunk'] + 2 * P + f['one_joint_physical_refine']
        and f['stop_total'] == f['common_sunk'] + P + f['terminal_emit']
        and f['paid_total'] == f['terminal_paid'] + f['outside_paid'], 'Unchanged source fee identities')
    stop_exact = sum(qs, F()) / 8 + min(qs) / 2 - f['stop_total']
    need(stop_exact == rational(data['stop_exact']) and rne(stop_exact) == word(data['stop_word']), 'Original exact Stop and actual RN64 word')
    denominator = max(1, len(stop), len(target))
    baseline = distance_table(tuple((x,) for x in stop), target, check)
    need(F(1) - F(baseline['distance'], denominator) == qs[0], 'Original text quality agrees with supplied saved bodies')
    domains = tuple(ASCII if i in selected else (value,) for i, value in enumerate(stop))
    relaxed = distance_table(domains, target, check)
    text_upper = F(1) - F(relaxed['distance'], denominator)
    triangle_upper = min(F(1), qs[0] + F(len(selected), denominator))
    need(F(0) <= text_upper <= triangle_upper <= 1, 'Set-distance bound strengthens the four-edit triangle bound')
    gross_upper = (5 * text_upper + 3) / 8
    child_upper = gross_upper - f['terminal_paid']
    threshold = polynomial(stop_exact + f['outside_paid'])
    margin = threshold - child_upper
    lower_y, upper_y = ideal_root_interval(child_upper, check)
    ideal = {'text_quality_upper': ratio(text_upper), 'four_edit_triangle_upper': ratio(triangle_upper),
        'joint_gross_payoff_upper': ratio(gross_upper), 'child_net_upper': ratio(child_upper),
        'real_C0_root_interval': [ratio(lower_y), ratio(upper_y)],
        'real_active_upper': ratio(upper_y - f['outside_paid']),
        'real_exercise_threshold_rhs': ratio(threshold), 'threshold_minus_mean_upper': ratio(margin),
        'real_source_expression_no_improving_continuation': margin >= 0,
        'real_mean_uses_positive_normalized_source_masses': True,
        'real_cube_and_risk_preference_preserved': True}
    operations = Words()
    mean_word, mean_report = native_mean_envelope(data['native_law_words'], child_upper, operations)
    endpoint = operations.op('solver.initial_endpoint_upper', 'div', mean_word, rne(A))
    y_upper_word = endpoint if exact(endpoint) >= 0 else 0
    outside_word = rne(f['outside_paid'])
    active_upper_word = operations.op('final_active_upper', 'sub', y_upper_word, outside_word)
    machine_stop = exact(active_upper_word) <= exact(word(data['stop_word']))
    machine = {'mean_envelope': mean_report, 'solver_bracket_upper_word': hexword(y_upper_word),
        'outside_fee_word': hexword(outside_word), 'active_upper_word': hexword(active_upper_word),
        'active_upper_exact_value': ratio(exact(active_upper_word)), 'stop_word': data['stop_word'],
        'stop_minus_active_upper_exact': ratio(exact(word(data['stop_word'])) - exact(active_upper_word)),
        'no_successful_original_F64_continuation_can_beat_Stop': machine_stop,
        'tie_rule_selects_Stop': True, 'uses_solver_initial_bracket_not_pow_accuracy': True,
        'uses_nonnegative_risk_subtraction_not_tanh_accuracy': True,
        'original_operations_assumed_binary64_RNE_without_fast_math': True,
        'binary_digest_alone_is_not_an_arithmetic_proof': True,
        'all_gain_points_have_successful_generations_proved': False,
        'word_operation_trace': operations.trace}
    return {'schema': PROFILE + '.result', 'calculation_complete': True,
        'scope': 'all successfully evaluable af26 allocations in the unchanged original box and fixed parent',
        'origin_admission': 'conditional on root-admitted original extraction; not revalidated by this calculator',
        'producer_source': PRODUCER_SOURCE, 'producer_job': PRODUCER_JOB,
        'fixed_box': {'lower': ratio(F(15, 64)), 'upper': ratio(F(17, 64)), 'sum_upper': ratio(F(1))},
        'selected_text_positions': selected, 'text_extents': {'output': len(stop), 'target': len(target), 'normalization': denominator},
        'ideal': ideal, 'machine': machine, 'baseline_DP': baseline, 'relaxed_DP': relaxed,
        'decision': 'CERTIFIED_NO_SUCCESSFUL_CONTINUATION_BEATS_STOP' if machine_stop else 'BOUND_INCONCLUSIVE',
        'inconclusive_is_not_an_improving_candidate': True,
        'relaxed_language_witness_is_not_a_feasible_allocation': True,
        'feasible_box_objective_fees_preference_or_Stop_changed': False,
        'new_math_counts': {'edit_distance_tables': 2, 'DP_recurrence_cells': baseline['recurrence_cells'] + relaxed['recurrence_cells'],
            'real_root_bisections': 128, 'finite_word_operations': len(operations.trace)},
        'new_model_native_codec_target_loader_calls': 0, 'old_desktop_numeric_environment_reused_on_Colab': False}
