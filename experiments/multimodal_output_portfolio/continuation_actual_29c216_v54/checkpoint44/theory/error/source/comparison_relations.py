"""Source-only saved comparison kernel; never solves either differential model.

Caller must first admit both complete original archives and their actual independent
readers. This module checks the new cross-experiment rational relations, not that
external lifecycle. No producer, project, root finder, or existing reader import.
"""
from fractions import Fraction as F
import hashlib
import json

OLD_MF = '7bdc52bc007118f79d38555af80ac7a0b29df27077f011db22672ed250a6f19d'
IMPLICIT_MF = '7afe3f2ea1ef4c14ec57c34a0d151e988e07d57e2a620c0c3d824fa87abdac49'
OLD_ARCHIVE = {'bytes': 2744071, 'sha256': 'd4002f69387534a9aa6f45084a28cac444092f07133e3db3dbdc7df0c03ee3cb'}
OLD_ADMISSION = {'bytes': 1760, 'sha256': 'd8b611b84e225a9097b40dd4380731b9b4b10c52388be26b53a8b67b21591d17'}
NEW_SPEC_PIN = {'bytes': 1483, 'sha256': '8cc7f43fff6572c6cc5850b0fbb23c0b619143fdb3e2bebc8f2c1e181a0d6d0d'}
OLD_PINS = {
    'CASE_SPEC.json': (7588, 'f3ac57dd531ad599af07161304d71f0ea37ed412f2eff0600d6b4c24417525a6'),
    'RESULT.json': (21416, '0f6669f2412ee77bdd98495f744e476b1db8e3ab101e38cbc66e99bea557239b'),
    'ALGEBRA.jsonl': (32736, 'b33efb02eae1f18de889e6abef462e15e736149c59436c173c95ad04790d1995'),
    'case03.jsonl': (313968, '2970fa34222e453984593d4a2730aebb51f8626c960814c59fd09f89aafb5afa'),
    'case04.jsonl': (323676, '77a37036f240c0a3e1eef971a0e358252a3a1b831725c2a51f0d15c955bb4f84'),
    'case05.jsonl': (323822, '1749af0558c81d41766039ba9442cc38053a8b3f13d829bc301bbc48b304ffe4'),
    'case06.jsonl': (381528, 'cc8c039834200a245843752ea36012495c93f8b0989b85e3708399f42d1c5bf9'),
}
MATH_NAMES = ('INITIAL_ROOTS.json', 'EXP_TERMS.json', 'INVERSE_TRANSCRIPTS.jsonl',
              'VALUE_ENDPOINTS.json', 'PROOF_CHECKS.json', 'RESULT.json')
NEW_NAMES = frozenset(MATH_NAMES + ('CASE_SPEC.json', 'SAVED_CHECKS.json', 'NEGATIVE_CHECKS.json'))
TIMES = (F(0), F(1, 8), F(1, 4), F(1, 2), F(1))
GRIDS = (8, 16, 32, 64)
Q = 1 << 96
EPS = F(1, 1000)


class Rejected(ValueError):
    pass


class Checks:
    def __init__(self, guard):
        self.guard = guard
        self.relations = 0

    def need(self, ok, code):
        self.guard()
        self.relations += 1
        if self.relations > 100000 or not ok:
            raise Rejected(code)

    def integer(self, x, low, high, code):
        self.need(type(x) is int and low <= x <= high, code)
        return x

    def decimal(self, x, code):
        self.need(type(x) is str and 0 < len(x) <= 1240 and x.isascii(), code)
        body = x[1:] if x.startswith('-') else x
        self.need(bool(body) and body.isdigit() and (body == '0' or not body.startswith('0'))
                  and x != '-0', code)
        z = int(x)
        self.need(abs(z).bit_length() <= 4096, code)
        return z

    def rat(self, x):
        self.need(type(x) is list and len(x) == 2, 'RATIONAL_PAIR')
        n, d = self.decimal(x[0], 'RATIONAL_NUMERATOR'), self.decimal(x[1], 'RATIONAL_DENOMINATOR')
        self.need(d > 0, 'POSITIVE_DENOMINATOR')
        v = F(n, d)
        self.need(v.numerator == n and v.denominator == d, 'REDUCED_RATIONAL')
        return v

    def box(self, x):
        self.need(type(x) is list and len(x) == 2, 'INTERVAL_PAIR')
        a, b = self.rat(x[0]), self.rat(x[1])
        self.need(a <= b, 'INTERVAL_ORDER')
        return a, b

    def words(self, x):
        self.need(type(x) is list and len(x) == 2, 'Q96_PAIR')
        a, b = self.decimal(x[0], 'Q96_LOW'), self.decimal(x[1], 'Q96_HIGH')
        self.need(-8 * Q <= a <= b <= 8 * Q, 'Q96_FINITE_ORDER')
        return F(a, Q), F(b, Q)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        value = {}
        for k, v in items:
            if k in value:
                raise Rejected('DUPLICATE_JSON_KEY')
            value[k] = v
        return value

    def integer(x):
        if len(x) > 32:
            raise Rejected('JSON_INTEGER_CAP')
        return int(x)

    def forbidden(_):
        raise Rejected('NONINTEGER_JSON_NUMBER')

    return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs,
                      parse_int=integer, parse_float=forbidden, parse_constant=forbidden)


def wire(x):
    x = F(x)
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 4096:
        raise Rejected('OUTPUT_RATIONAL_CAP')
    return [str(x.numerator), str(x.denominator)]


def pair(x):
    return [wire(x[0]), wire(x[1])]


def same(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def error_status(interval):
    if interval[1] <= EPS:
        return 'ERROR_BOUND_CERTIFIED'
    if interval[0] > EPS:
        return 'ERROR_EXCEEDS_TOLERANCE'
    return 'BUDGET_HOLD'


def theorem_box(N, n, fuel):
    """Only evaluates the proved rational error bounds, never the grid recurrence."""
    if n == 0:
        return F(0), F(0)
    h = F(1, N)
    D, a, c, b, M = ((F(1), F(5, 8), F(15, 32), F(1, 6), F(7, 16)) if fuel == 0
                     else (F(1, 2), F(3, 4), F(21, 32), F(2, 9), F(15, 64)))
    if n == N:
        return ((F(505, 4224 * N), F(7, 20 * N)) if fuel == 0 else
                (F(1769, 25344 * N), F(2583, 20480 * N)))
    r = 1 - h
    low = h * h * r ** (n - 1) * (c * D * n * (F(1, 2) - h / 6)
                                  + b * D * D * (1 - r ** n) / h)
    high = M * h / a * (1 - (1 - a * h) ** n)
    return low, high


def old_tables(files, c):
    c.need(type(files) is dict and set(files) == set(OLD_PINS), 'OLD_SEVEN_ROLES')
    for name, (size, sha) in OLD_PINS.items():
        c.need(type(files[name]) is bytes and pin(files[name]) == {'bytes': size, 'sha256': sha}, 'OLD_FIXED_BYTES')
    result = parse(files['RESULT.json'])
    c.need(result['passed'] is True and result['schema'] == 'ndu.finite-state-policy-verification.result.v1'
           and result['grids'] == list(GRIDS) and result['grid_cells'] == 3968
           and result['grid_options'] == 12628 and result['extra_inequalities'] == 58
           and result['external_task_mu'] == [['1', '2'], ['1', '2']], 'OLD_COMPLETE_RESULT')
    summaries = result['grid_summaries']
    c.need(type(summaries) is list and len(summaries) == 32, 'OLD_ALL_SUMMARIES')
    for j, s in enumerate(summaries):
        c.need(type(s['case']) is int and type(s['N']) is int and
               (s['case'], s['N']) == (j // 4, GRIDS[j % 4]), 'OLD_SUMMARY_ORDER')
    tables = {}
    for case in (3, 4, 5, 6):
        lines = files['case%02d.jsonl' % case].splitlines(keepends=True)
        c.need(len(lines) == 496 and all(x.endswith(b'\n') and len(x) <= 4096 for x in lines), 'OLD_ALL_CASE_CELLS')
        index = 0
        for N in GRIDS:
            for n in range(N + 1):
                for fuel in (0, 1):
                    for state in (0, 1):
                        row = parse(lines[index])
                        for k in ('index', 'case', 'N', 'n', 'fuel', 'state'):
                            c.integer(row[k], 0, 10000, 'OLD_CELL_INTEGER')
                        c.need(row['kind'] == 'cell' and
                               (row['index'], row['case'], row['N'], row['n'], row['fuel'], row['state']) ==
                               (496 * case + index, case, N, n, fuel, state), 'OLD_CELL_IDENTITY')
                        optimal = c.words(row['optimal'])
                        own = c.words(row['own_option'][1:3])
                        if state == 1:
                            c.need(optimal == own == (F(1), F(1)), 'ABSORBING_VALUE_ONE')
                        if n == 0 and state == 0:
                            v = F(1, 2) if fuel and case in (4, 5, 6) else F(0)
                            c.need(optimal == own == (v, v), 'ORIGINAL_TERMINAL_RESET_ONCE')
                        if case == 5:
                            c.need(optimal == own, 'CASE5_OWN_IS_GRID_OPTIMAL')
                        if case == 6:
                            c.need(optimal == tables[5, N, n, fuel, state]['optimal'], 'CASE6_OPTIMAL_EQUALS_CASE5')
                            label = 'S' if state == 1 else ('F1' if n else ('R' if fuel else 'S'))
                            c.need(row['own_option'][0] == label, 'CASE6_BIASED_OWN_NOT_REPLACED')
                        tables[case, N, n, fuel, state] = {'optimal': optimal, 'own': own, 'raw': row}
                        index += 1
    rawlines = files['ALGEBRA.jsonl'].splitlines(keepends=True)
    c.need(len(rawlines) == 58 and all(x.endswith(b'\n') and len(x) <= 8192 for x in rawlines), 'ALL_OLD_ALGEBRA')
    algebra = [parse(line) for line in rawlines]
    c.need(all(type(row['index']) is int and row['index'] == i for i, row in enumerate(algebra)), 'ALGEBRA_SEQUENCE')
    return tables, summaries, algebra


def new_values(files, c):
    c.need(type(files) is dict and set(files) == NEW_NAMES, 'NEW_NINE_ROLES')
    c.need(all(type(x) is bytes and 0 < len(x) <= 1 << 20 for x in files.values())
           and sum(map(len, files.values())) <= 2 << 20, 'NEW_COMPLETE_BYTE_CAP')
    c.need(pin(files['CASE_SPEC.json']) == NEW_SPEC_PIN, 'FROZEN_IMPLICIT_MODEL_BYTES')
    spec = parse(files['CASE_SPEC.json'])
    c.need(spec['schema'] == 'ndu.nonzero-beta-implicit.fixed-model.v1'
           and spec['parent_source_manifest'] == OLD_MF and spec['case_index'] == 5
           and spec['beta'] == ['1', '2'] and spec['rho'] == ['0', '1']
           and spec['running'] == ['0', '1'] and spec['reset_fee'] == ['1', '2']
           and spec['reset_at_terminal'] is True and spec['reset_fee_subtractions'] == 1
           and spec['external_mu'] == [['1', '2'], ['1', '2']]
           and spec['initial_mean_kind'] == 'fixed_external_expectation'
           and spec['old_Euler_HOLD_reclassification'] is False, 'SAME_CONTINUOUS_CASE5')
    saved, negative, producer = (parse(files[n]) for n in ('SAVED_CHECKS.json', 'NEGATIVE_CHECKS.json', 'RESULT.json'))
    input_pins = {n: pin(files[n]) for n in MATH_NAMES}
    c.need(saved['schema'] == 'ndu.implicit.independent-saved-check.v1' and saved['passed'] is True
           and same(saved['input_pins'], input_pins) and saved['old_HOLD_reclassified'] is False
           and type(saved['positive_expanded_A_checks']) is int and saved['positive_expanded_A_checks'] == 294
           and type(saved['total_expanded_A_checks']) is int and saved['total_expanded_A_checks'] == 295
           and saved['negative_cases'] == 8 and saved['continuous_precision_certified'] == 10,
           'FUTURE_COMPLETE_INDEPENDENT_READER_RECORD')
    c.need(negative['schema'] == 'ndu.implicit.saved-negative-relations.v1' and negative['passed'] is True
           and same(negative['base_math_pins'], input_pins) and len(negative['records']) == 8
           and all(r['rejected'] is True and r['observed_error'] == r['expected_error'] for r in negative['records'])
           and negative['old_actual_files_modified'] is False, 'FUTURE_ORIGINAL_NEGATIVES_RETAINED')
    c.need(producer['schema'] == 'ndu.implicit.producer-result.v1' and producer['passed'] is True
           and producer['case_index'] == 5 and producer['value_records'] == 10
           and producer['all_old_16_HOLD_unchanged'] is True
           and producer['old_Euler_HOLD_reclassification'] is False
           and producer['fixed_external_mu'] == [['1', '2'], ['1', '2']], 'FUTURE_PRODUCER_RECORD')
    container = parse(files['VALUE_ENDPOINTS.json'])
    c.need(container['schema'] == 'ndu.implicit.continuous-values.v1'
           and len(container['records']) == len(saved['value_records']) == 10, 'TEN_NEW_ENDPOINTS')
    values = {}
    for index, row in enumerate(container['records']):
        ti, fuel = divmod(index, 2)
        for key, expected in (('index', index), ('time_index', ti), ('fuel', fuel)):
            c.need(type(row[key]) is int and row[key] == expected, 'NEW_ENDPOINT_IDENTITY')
        c.need(c.rat(row['time']) == TIMES[ti] and c.rat(row['initial_value']) == F(fuel, 2), 'NEW_TIME_FUEL_JOIN')
        box = c.box(row['state0_value'])
        c.need(0 <= box[0] <= box[1] <= 1 and c.box(row['state1_value']) == (F(1), F(1)), 'NEW_STATE_DOMAIN')
        c.need(c.box(row['external_mean']) == ((box[0] + 1) / 2, (box[1] + 1) / 2), 'NEW_FIXED_MU_MEAN')
        c.need(c.rat(row['width']) == box[1] - box[0] < F(5, 73728)
               and row['precision_status'] == 'CONTINUOUS_VALUE_WIDTH_CERTIFIED'
               and row['old_Euler_result_rewritten'] is False, 'NEW_PRECISION_SEPARATE_FROM_BIAS')
        expected = {'index': index, 'time': wire(TIMES[ti]), 'fuel': fuel, 'state0_value': pair(box),
                    'width': wire(box[1] - box[0]), 'precision_status': 'CONTINUOUS_VALUE_WIDTH_CERTIFIED'}
        c.need(same(saved['value_records'][index], expected), 'READER_ENDPOINT_FULL_JOIN')
        if ti == 0:
            c.need(box == (F(fuel, 2), F(fuel, 2)), 'EXACT_TERMINAL_VALUE')
        values[ti, fuel] = box
    return values, input_pins


def inspect_admitted_saved(old_files, new_files, gate, guard):
    """Callable proposal. A root-owned outer must supply an actual admission gate.

    Gate assertions are NOT established by this function. Caller must bind their
    file hash in its normal and verify whole archives, process exits and releases.
    """
    c = Checks(guard)
    c.need(type(gate) is dict and gate.get('schema') == 'ndu.euler-implicit.root-admission.v1', 'ROOT_GATE_SCHEMA')
    c.need(gate.get('old_source_manifest') == OLD_MF and gate.get('implicit_source_manifest') == IMPLICIT_MF
           and same(gate.get('old_archive'), OLD_ARCHIVE)
           and same(gate.get('old_root_admission'), OLD_ADMISSION), 'ONLY_TWO_FIXED_SOURCE_IDENTITIES')
    for flag in ('old_complete_archive_and_reader_admitted', 'implicit_complete_archive_and_reader_admitted',
                 'all_supplied_roles_joined_to_actual_members', 'runtime_identity_and_release_verified'):
        c.need(gate.get(flag) is True, 'FUTURE_ACTUAL_GATE_REQUIRED_' + flag)
    for role in ('old_root_admission', 'implicit_root_admission', 'implicit_complete_archive'):
        d = gate.get(role)
        c.need(type(d) is dict and set(d) == {'bytes', 'sha256'} and type(d['bytes']) is int
               and d['bytes'] > 0 and type(d['sha256']) is str and len(d['sha256']) == 64
               and all(z in '0123456789abcdef' for z in d['sha256']), 'ACTUAL_PROOF_PIN_' + role)
    c.need(same(gate.get('old_role_pins'), {n: pin(v) for n, v in old_files.items()})
           and same(gate.get('implicit_role_pins'), {n: pin(v) for n, v in new_files.items()}), 'ACTUAL_MEMBER_PINS_EXACT')
    tables, summaries, algebra = old_tables(old_files, c)
    values, new_pins = new_values(new_files, c)
    comparisons = []
    for case in (5, 6):
        for N in GRIDS:
            for ti, t in enumerate(TIMES):
                n = t * N
                c.need(n.denominator == 1, 'EXACT_COMMON_TIME_GRID')
                n = n.numerator
                for fuel in (0, 1):
                    grid = tables[case, N, n, fuel, 0]['optimal']
                    continuous = values[ti, fuel]
                    raw = (grid[0] - continuous[1], grid[1] - continuous[0])
                    theoretical = theorem_box(N, n, fuel)
                    joined = (max(raw[0], theoretical[0]), min(raw[1], theoretical[1]))
                    c.need(joined[0] <= joined[1], 'EMPTY_ERROR_BOUND_INTERSECTION')
                    if n:
                        c.need(joined[1] > theoretical[0] and joined[0] < theoretical[1], 'STRICT_THEOREM_BOUNDARY')
                    else:
                        c.need(joined == (F(0), F(0)), 'ZERO_TIME_ERROR')
                    comparisons.append({'case': case, 'N': N, 'n': n, 'time': wire(t), 'fuel': fuel, 'state': 0,
                        'quantity': 'optimal_single_state_grid_minus_continuous', 'grid_interval': pair(grid),
                        'continuous_interval': pair(continuous), 'raw_error_interval': pair(raw),
                        'proved_error_interval': pair(theoretical), 'theorem_endpoints_strict': bool(n),
                        'intersected_error_interval': pair(joined), 'status': error_status(joined),
                        'new_case6_own_continuous_value_claimed': False})
    c.need(len(comparisons) == 80, 'ALL_TWO_CASES_FOUR_GRIDS_FIVE_TIMES_TWO_FUELS')
    by = {(r['case'], r['N'], r['n'], r['fuel']): r for r in comparisons}
    means, regrets = [], []
    for case in (5, 6):
        for j, N in enumerate(GRIDS):
            s = summaries[4 * case + j]
            opt = tables[case, N, N, 1, 0]['optimal']
            own = tables[case, N, N, 1, 0]['own']
            om, pm = ((opt[0] + 1) / 2, (opt[1] + 1) / 2), ((own[0] + 1) / 2, (own[1] + 1) / 2)
            loss = (max(F(0), om[0] - pm[1]), om[1] - pm[0])
            c.need(c.box(s['optimal_external_mean']) == om and c.box(s['own_external_mean']) == pm
                   and c.box(s['own_loss']) == loss, 'OLD_RESULT_FIXED_MU_FUEL1_EXACT')
            expected = 'EPSILON_CERTIFIED' if loss[1] <= EPS else 'BUDGET_HOLD'
            c.need(s['grid_policy_status'] == expected, 'ORIGINAL_POLICY_STATUS_UNCHANGED')
            error = c.box(by[case, N, N, 1]['intersected_error_interval'])
            merror = (error[0] / 2, error[1] / 2)
            means.append({'case': case, 'N': N, 'fuel': 1, 'external_mu': [['1', '2'], ['1', '2']],
                'quantity': 'optimal_fixed_task_mean_grid_minus_continuous', 'error_interval': pair(merror),
                'status': error_status(merror), 'old_summary_field': 'optimal_external_mean',
                'old_grid_policy_status_is_a_different_quantity': True})
            if case == 6:
                c.need(loss[1] > F(5, 256), 'CASE6_PERSISTENT_BIAS_COMPATIBLE')
            regrets.append({'case': case, 'N': N, 'own_loss': pair(loss),
                'old_grid_policy_status': s['grid_policy_status'],
                'persistent_real_mean_loss_lower': ['5', '256'] if case == 6 else ['0', '1'],
                'negative_control_preserved': case == 6, 'continuous_own_value_recomputed': False})
    old_continuous, beta_zero = [], []
    for row in algebra:
        if row['kind'] == 'analytic_beta_zero_endpoint':
            case, N, fuel = row['case'], row['N'], row['fuel']
            c.need(case in (3, 4) and N in GRIDS and fuel == 1, 'BETA_ZERO_OLD_SCOPE')
            g = tables[case, N, N, 1, 0]['optimal']; continuous = c.box(row['continuous'])
            exact_grid = c.rat(row['exact_grid'])
            c.need(g[0] <= exact_grid <= g[1], 'SAVED_BINOMIAL_VALUE_IN_GRID_INTERVAL')
            raw = (max(F(0), g[0] - continuous[1]), g[1] - continuous[0])
            c.need(c.box(row['one_sided_grid_error']) == raw, 'OLD_BETA_ZERO_ERROR_FIELD')
            D = F(1) if case == 3 else F(1, 2)
            proof = (4 * D / (11 * (2 * N + 1)), 3 * D / (16 * (N - 1)))
            join = (max(raw[0], proof[0]), min(raw[1], proof[1]))
            c.need(join[0] <= join[1] and join[1] > proof[0] and join[0] < proof[1], 'BETA_ZERO_BOUND_JOIN')
            c.need(row['status'] == ('EPSILON_CERTIFIED' if raw[1] <= EPS else 'BUDGET_HOLD'), 'OLD_BETA_ZERO_STATUS')
            beta_zero.append({'case': case, 'N': N, 'fuel': 1, 'state': 0,
                              'error_interval': pair(join), 'status': error_status(join), 'old_status': row['status']})
            old_continuous.append(row)
        elif row['kind'] == 'nonzero_beta_ode_endpoint':
            N, fuel = row['N'], row['fuel']
            c.need(row['case'] == 5 and N in GRIDS and fuel in (0, 1), 'OLD_NONZERO_SCOPE')
            g = tables[5, N, N, fuel, 0]['optimal']; e = F(3, 4 * N)
            c.need(c.rat(row['global_error']) == e
                   and c.box(row['continuous']) == (max(F(0), g[0] - e), min(F(1), g[1] + e)), 'OLD_SYMMETRIC_ENCLOSURE')
            c.need(row['status'] == ('EPSILON_CERTIFIED' if 2 * e + g[1] - g[0] <= EPS else 'BUDGET_HOLD'),
                   'OLD_CONTINUOUS_WIDTH_NOT_RAW_ERROR')
            old_continuous.append(row)
    c.need(len(beta_zero) == 8 and len(old_continuous) == 16
           and all(r['status'] == 'BUDGET_HOLD' for r in old_continuous), 'ALL_SIXTEEN_ORIGINAL_HOLDS_RETAINED')
    return {'schema': 'ndu.euler-implicit.cross-saved-relations.v1', 'relation_check_passed': True,
        'relations': c.relations, 'scope': 'admitted_originals_plus_new_paper_rational_bounds_only',
        'state_comparisons': comparisons, 'fixed_task_mean_comparisons': means, 'grid_policy_regrets': regrets,
        'beta_zero_original_endpoint_checks': beta_zero, 'original_continuous_hold_records': old_continuous,
        'implicit_math_pins': new_pins, 'actual_admission_gate_claimed_by_caller': gate,
        'whole_actual_lifecycle_verified_by_this_kernel': False,
        'old_statuses_modified': False, 'new_grid_implicit_ODE_root_or_model_calls': 0,
        'existing_reader_invocations': 0, 'actual_execution': None, 'root_final_admission': None}
