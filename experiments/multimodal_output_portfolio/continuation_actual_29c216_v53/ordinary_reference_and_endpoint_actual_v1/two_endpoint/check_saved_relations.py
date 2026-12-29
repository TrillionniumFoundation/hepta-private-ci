"""Exact saved-word relationships only; no project imports or J evaluation.

This checker does not implement, call, or approximate a C0, CE, codec, model,
new head or candidate. It verifies the finite rational premises in THEORY_ZH.md.
An existing output is never replaced. Root retains every original actual gate.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import math
import struct

ROOT = Path(__file__).resolve().parent
PINS = {
    'CONTROL.original.json': (37188, 'd25268f86f2efaae10ad34674962b841e4c9913432ebcfa117c1632c066276b4'),
    'BEFORE.original.json': (22143, '2f71388b73f5705b2bd9c851a42c01499158b78288323803bcdb7940290c5ede'),
    'GROUPED_PARTITION_RESULT.original.json': (8029, '7e3e2aabf009a2ef3aa62c99b2af8c678e24f1456a8d31cd34c43629dcc6af11'),
    'CURRENT_FIXED_ROWS_COMMON_BOX.original.json': (8160, 'e9efb88029a9ee50122f7b93d759e6df3595fcf090114cadbefdbbcfe116dd64'),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(name):
    raw = (ROOT / 'originals' / name).read_bytes()
    require((len(raw), hashlib.sha256(raw).hexdigest()) == PINS[name], name)
    return json.loads(raw)


def ratio(pair):
    require(type(pair) is list and len(pair) == 2
            and all(type(s) is str for s in pair), 'exact saved rational pair')
    n, d = (int(s) for s in pair)
    require(d > 0, 'positive saved denominator')
    return F(n, d)


def encoded(q):
    return [str(q.numerator), str(q.denominator)]


def word(s):
    require(type(s) is str and len(s) == 16
            and all(c in '0123456789abcdef' for c in s), 'binary64 little-endian word')
    x = struct.unpack('<d', bytes.fromhex(s))[0]
    require(math.isfinite(x), 'finite original word')
    return F(*x.as_integer_ratio())


def run():
    control = load('CONTROL.original.json')
    before = load('BEFORE.original.json')
    partition = load('GROUPED_PARTITION_RESULT.original.json')
    common = load('CURRENT_FIXED_ROWS_COMMON_BOX.original.json')
    require(before['a_definition'] == 'exact_one_plus_rho'
            and before['payoff_semantics'] == 'original_hard_fractions', 'explicit word-real lift')
    require(len(control['public_rows']) == len(before['rows']) == 2, 'two original rows')
    keys = ['stop'] + ['paid:' + str(m) + ':' + s for m in range(4) for s in ('-', '+')]
    groups = partition['groups']
    require(partition['passed'] is True and len(groups) == 6
            and partition['full_94_owner_box_output_pattern_count_exact'] == 7
            and partition['uniform_RN_absolute_error'] == ['1', '70368744177664'], 'fixed Stage18 result')
    require(common['passed'] is True and common['checked_C0_rows'] == 8
            and common['original_BEFORE_sha256'] == PINS['BEFORE.original.json'][1]
            and common['word_real_semantics'] == before['a_definition'], 'same original common box')
    lookup = {}
    all_words = 0
    all_hard_scalars = 0
    for r, (c, b) in enumerate(zip(control['public_rows'], before['rows'])):
        require(c['packet_id'] == b['packet_id'], 'complete observation identity')
        cn = {n['key']: n for n in c['nodes']}
        bn = {n['key']: n for n in b['terminals']}
        require(len(cn) == len(bn) == 9 and set(cn) == set(bn) == set(keys), 'same complete terminal keys')
        require(len(b['policy_log_f64_le']) == 5, 'complete raw action log row')
        for w in b['policy_log_f64_le']:
            word(w)
        for key in keys:
            n, t = cn[key], bn[key]
            require(n['position'] == c['missing_positions'][0] == 1, 'same first missing position')
            require(len(n['logit_f64_le']) == 94 and t['support_ascii'] == [105, 97], 'full94 and ordered two-support')
            for w in n['logit_f64_le']:
                word(w)
                all_words += 1
            require([n['logit_f64_le'][x - 33] for x in (105, 97)] == t['logit_f64_le'], 'same 105/97 saved words')
            pay = [[ratio(v['fraction']) for v in row] for row in t['payoffs']]
            require(len(pay) == 2 and all(len(row) == 5 for row in pay), 'two complete five-column payoffs')
            require(all(F(0) <= q <= F(1) for row in pay for q in row), 'all original hard scalars in unit box')
            all_hard_scalars += 10
            require(pay[0][2:] == pay[1][2:], 'numeric-modality hard values unchanged')
            for row in pay:
                require(row[0] == (sum(row[1:], F(0)) / 4 + min(row[1:])) / 2,
                        'original hard mean/min joint exactly preserved')
            lookup[(r, key)] = (n, t, pay)
    require(len(before['context_log_f64_le']) == 2, 'complete fixed raw context log row')
    for w in before['context_log_f64_le']:
        word(w)
    seen = set()
    group_rows = []
    signs = []
    gammas = []
    for g, group in enumerate(groups):
        row = 0 if g < 3 else 1
        expected_size = 7 if g in (0, 3) else 1
        require(len(group['nodes']) == expected_size, 'actual group multiplicity')
        gamma = ratio(group['threshold'])
        pair = group['ascii_97_and_105_words']
        require(word(pair[0]) - word(pair[1]) == gamma, 'exact threshold from original pair')
        gammas.append(gamma)
        for r, key in group['nodes']:
            require(r == row and (r, key) not in seen, 'strict row-block order and unique grouping')
            seen.add((r, key))
            n, t, pay = lookup[(r, key)]
            require([n['logit_f64_le'][x - 33] for x in (97, 105)] == pair, 'same pair throughout group')
            gap = pay[0][0] - pay[1][0]
            require(gap < 0 if r == 0 else gap > 0, 'strict actual hard sign by row')
            signs.append({'group': g, 'row': r, 'key': key,
                          'joint_105': encoded(pay[0][0]), 'joint_97': encoded(pay[1][0]),
                          'joint_105_minus_97': encoded(gap),
                          'terminal_source_sha256': t['source_sha256'],
                          'outcome_source_sha256': t['outcome_source_sha256'],
                          'full94_source_receipt_sha256': n['source_receipt_sha256']})
        group_rows.append({'group': g, 'row': row, 'node_count': expected_size,
                           'threshold': encoded(gamma)})
    require(seen == set(lookup), 'all eighteen terminals covered exactly once')
    error = F(1, 2**46)
    require(all(gammas[i + 1] - gammas[i] > 4 * error for i in range(5)), 'six strictly separated rounding bands')
    row_gap = gammas[3] - gammas[2]
    row_gap_after_bands = row_gap - 4 * error
    require(row_gap_after_bands > 0, 'row0 entirely before row1 including rounding bands')
    box = (F(-7, 20), F(1))
    diameter = box[1] - box[0]
    common_entries = {(e['row'], e['mode']): e for e in common['entries']}
    require(len(common_entries) == 8, 'eight distinct C0 common-box entries')
    boxes = []
    for r, b in enumerate(before['rows']):
        require(len(b['events']) == 4 and len(b['fees']['terminal']) == 4, 'four events and terminal fees')
        for m, e in enumerate(b['events']):
            require(e['mode'] == m, 'original event order')
            raw_weights = [word(s) for s in e['raw_weight_f64_le']]
            require(len(raw_weights) == 2 and min(raw_weights) > 0, 'strictly positive original raw weights')
            weights = [w / sum(raw_weights, F(0)) for w in raw_weights]
            increments = [word(s) for s in e['increment_f64_le']]
            require(len(increments) == 2, 'two complete saved increments')
            d = increments[1] - increments[0]
            a = 1 + word(e['rho_f64_le'])
            kappa = word(e['kappa_f64_le'])
            amplitude = word(e['amplitude_f64_le'])
            require(d > 0 and a > 0 and kappa >= 0 and amplitude >= 0, 'C0 positive inverse and ordered support')
            margin = min(weights) * d * d - 2 * amplitude * diameter
            saved = common_entries[(r, m)]
            require(margin > 0 and margin == ratio(saved['strict_monotonicity_margin']), 'same positive exact common-box margin')
            require(a == ratio(saved['a_exact_one_plus_rho'])
                    and kappa == ratio(saved['kappa']) and amplitude == ratio(saved['amplitude']), 'same C0 coefficients')
            fee = ratio(b['fees']['terminal'][m]['fraction'])
            corners = [lookup[(r, 'paid:' + str(m) + ':' + s)][2][j][0] - fee
                       for s in ('-', '+') for j in (0, 1)]
            require(all(box[0] <= x <= box[1] for x in corners), 'all four 105/97 child corners lie in the common box')
            boxes.append({'row': r, 'mode': m, 'span': encoded(d),
                          'normalized_weights': [encoded(w) for w in weights],
                          'a_exact_one_plus_rho': encoded(a), 'kappa': encoded(kappa),
                          'amplitude': encoded(amplitude), 'strict_monotonicity_margin': encoded(margin),
                          'input_partial_rhs_lower_bound': encoded(margin / (d * d)),
                          'child_corners_minus_i_a_then_plus_i_a': [encoded(x) for x in corners],
                          'fixed_terminal_fee': encoded(fee)})
    require(all_words == 1692 and all_hard_scalars == 180, 'complete finite read counts')
    report = {
        'schema': 'ndu.ordinary-B.two-endpoint.word-real.v1.saved-relations',
        'saved_relations_checked': True,
        'input_pins': {k: {'bytes': v[0], 'sha256': v[1]} for k, v in PINS.items()},
        'full94_words': all_words, 'hard_scalars': all_hard_scalars,
        'hard_mean_min_joint_identities': 36, 'original_log_words_checked_finite': 12,
        'groups': group_rows, 'all_18_hard_signs': signs,
        'row0_to_row1_threshold_gap': encoded(row_gap),
        'row0_to_row1_gap_after_four_RN_errors': encoded(row_gap_after_bands),
        'common_box': [encoded(v) for v in box], 'C0_common_box_relations': boxes,
        'word_real_conditional_pattern_order': 'J0 > J1 > J2 > J3 < J4 < J5 < J6',
        'word_real_conditional_maximum_candidates': [0, 6],
        'selected_winning_endpoint': None,
        'ordinary_B_full_payload_target_payoff_join_admitted_here': False,
        'IEEE_machine_monotonicity_or_endpoint_optimality_claimed': False,
        'ordinary_B_actual': None,
        'new_model_codec_native_CE_J_or_solver_calls': 0,
        'new_head_or_policy_execution': False,
        'original_project_modules_imported': False,
        'new_Git_refs': 0,
    }
    raw = json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False).encode() + b'\n'
    with (ROOT / 'SAVED_RELATIONS.json').open('xb') as out:
        out.write(raw)
    print(json.dumps({'saved_relations_checked': True, 'bytes': len(raw),
                      'sha256': hashlib.sha256(raw).hexdigest(), 'groups': 6,
                      'row0_negative': 9, 'row1_positive': 9, 'C0_boxes': len(boxes),
                      'new_J_evaluations': 0, 'ordinary_B_actual': None}, sort_keys=True))


if __name__ == '__main__':
    run()
