"""Rational final stored-field validation on two explicit anchored real graphs.

No fitting, native replay, or revision of the earlier floating trace audit.
"""
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time
import numpy as np


HERE = Path(__file__).resolve().parent
HELPERS = {'rational_gelu_intervals.py': '68b6d5e3aabb6a446dfbd5adad132055331586df2c176f4e53cde4563f6a7dd6',
           'audit_gelu_results.py': '756b5f93dc0aedba6690df799e90e30bfab52aef235114e2e5de1994d4655c86'}
for filename, expected in HELPERS.items():
    if hashlib.sha256((HERE/filename).read_bytes()).hexdigest() != expected:
        raise ValueError('unchanged reviewed helper identity mismatch')
import rational_gelu_intervals as ri
import audit_gelu_results as previous


def exact(value):
    return ri.exact(value)


def fraction_record(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def interval_record(bounds):
    return {'lower': fraction_record(bounds[0]), 'upper': fraction_record(bounds[1])}


def sum_bounds(bounds):
    return sum((x[0] for x in bounds), Fraction(0)), sum((x[1] for x in bounds), Fraction(0))


def subtract_bounds(a, b):
    return a[0]-b[1], a[1]-b[0]


def decimal_outward(value, *, upper, digits=18):
    scale = 10**digits
    integer = -((-value.numerator*scale)//value.denominator) if upper else (value.numerator*scale)//value.denominator
    magnitude = str(abs(integer)).rjust(digits+1, '0')
    result = ('-' if integer < 0 else '')+magnitude[:-digits]+'.'+magnitude[-digits:]
    if not (Fraction(result) >= value if upper else Fraction(result) <= value):
        raise ArithmeticError('decimal conversion is not outward')
    return result


def float_outward(value, *, upper):
    number = float(value)
    if not math.isfinite(number):
        raise ArithmeticError('public binary64 conversion exceeded finite range')
    if (exact(number) < value) if upper else (exact(number) > value):
        number = math.nextafter(number, math.inf if upper else -math.inf)
    if not (exact(number) >= value if upper else exact(number) <= value):
        raise ArithmeticError('binary64 conversion is not outward')
    return number


def public_interval(bounds):
    lo, hi = bounds
    if lo > hi:
        raise ValueError('reversed public interval')
    return {'lower_decimal': decimal_outward(lo, upper=False), 'upper_decimal': decimal_outward(hi, upper=True),
        'decimal_places': 18, 'lower_binary64': float_outward(lo, upper=False),
        'upper_binary64': float_outward(hi, upper=True), 'outward_conversions_verified_exactly': True}


def dyadic_rows(rows):
    """Represent a finite dyadic matrix by integer rows and one power-of-two divisor."""
    values = [[exact(x) for x in row] for row in rows]
    exponent = max(x.denominator.bit_length()-1 for row in values for x in row)
    if any(x.denominator != 1 << (x.denominator.bit_length()-1) for row in values for x in row):
        raise ValueError('integer dot product requires dyadic inputs')
    integers = [[x.numerator << (exponent-(x.denominator.bit_length()-1)) for x in row] for row in values]
    return integers, exponent


def dyadic_dot_rows(matrix, vector):
    rows, left_exponent = matrix
    encoded, right_exponent = dyadic_rows([vector])
    if any(len(row) != len(encoded[0]) for row in rows):
        raise ValueError('exact dot dimensions disagree')
    divisor = 1 << (left_exponent+right_exponent)
    return [Fraction(sum(a*b for a, b in zip(row, encoded[0], strict=True)), divisor) for row in rows]


def data_loss(logits, targets, masses, candidates):
    total, grouped = (Fraction(0), Fraction(0)), []
    if len(logits) != len(masses)*candidates or len(targets) != len(logits):
        raise ValueError('loss group dimensions disagree')
    for group, mass in enumerate(masses):
        begin = group*candidates
        errors = [ri.add_bounds(logits[i], (-targets[i], -targets[i])) for i in range(begin, begin+candidates)]
        mean = ri.scale_bounds(Fraction(1, candidates), sum_bounds(errors))
        centered = [subtract_bounds(error, mean) for error in errors]
        squared = sum_bounds([ri.square_bounds(value) for value in centered])
        term = ri.scale_bounds(mass/Fraction(2*candidates), squared)
        grouped.append(term); total = ri.add_bounds(total, term)
    return total, grouped


def controls():
    if not __debug__:
        raise ValueError('independent controls require enabled Python assertions')
    cases = [(Fraction(-3), Fraction(-1)), (Fraction(-2), Fraction(2)),
             (Fraction(1, 7), Fraction(3, 5)), (Fraction(0), Fraction(0))]
    for left in cases:
        for right in cases:
            products = [x*y for x in left for y in right]
            assert ri.multiply_bounds(left, right) == (min(products), max(products))
            assert ri.add_bounds(left, right) == (left[0]+right[0], left[1]+right[1])
        rounded = ri.outward_bounds(left, bits=9)
        assert rounded[0] <= left[0] <= left[1] <= rounded[1]
    cross = (Fraction(-1), Fraction(2))
    assert ri.square_bounds(cross) == (0, 4)
    wrong_square_lower = min(x*x for x in cross)
    assert wrong_square_lower > 0  # This deliberately wrong endpoint rule excludes the interior zero.
    scaled = ri.scale_bounds(-3, (Fraction(1, 2), Fraction(2, 3)))
    assert scaled == (-2, Fraction(-3, 2))
    wrong_order = (-3*Fraction(1, 2), -3*Fraction(2, 3))
    assert wrong_order[0] > wrong_order[1]
    value = Fraction(1, 7); rounded = ri.outward_bounds((value, value), bits=5)
    wrong_upper = Fraction((value.numerator*32)//value.denominator, 32)
    assert rounded[0] <= value <= rounded[1] and wrong_upper < value
    for value in [Fraction(2), Fraction(9, 4), Fraction(1, 19), Fraction(0)]:
        lo, hi = ri.sqrt_bounds(value, bits=40)
        assert lo*lo <= value <= hi*hi
    assert ri.gelu_bounds(0) == (0, 0) and ri.gelu_derivative_bounds(0) == (Fraction(1, 2),)*2
    for x in [Fraction(1, 2), Fraction(1)]:
        # Independent coarse bound: 1/3 < 1/sqrt(2*pi) < 1/2 and 1-t^2/2 <= exp(-t^2/2) <= 1.
        coarse = x*(Fraction(1, 2)+(x-x**3/6)/3), x*(Fraction(1, 2)+x/2)
        lo, hi = ri.gelu_bounds(x)
        assert coarse[0] <= lo <= hi <= coarse[1]
        difference = subtract_bounds(ri.gelu_bounds(x), ri.gelu_bounds(-x))
        assert difference[0] <= x <= difference[1]
    exact_loss, _ = data_loss([(Fraction(i), Fraction(i)) for i in [0, 1, 2]], [Fraction(0)]*3, [Fraction(1)], 3)
    shifted, _ = data_loss([(Fraction(i+17), Fraction(i+17)) for i in [0, 1, 2]], [Fraction(0)]*3, [Fraction(1)], 3)
    assert exact_loss == shifted == (Fraction(1, 3), Fraction(1, 3))
    wrong_uncentered = Fraction(5, 6)
    assert wrong_uncentered != exact_loss[0]
    matrix = [[Fraction(1, 2), Fraction(-3, 4)], [Fraction(5, 8), Fraction(3, 2)]]
    vector = [Fraction(7, 16), Fraction(-1, 4)]
    assert dyadic_dot_rows(dyadic_rows(matrix), vector) == [sum(x*y for x, y in zip(row, vector)) for row in matrix]
    for value in [Fraction(1, 10), Fraction(-1, 10), Fraction(1, 7), Fraction(-1, 7)]:
        bounds = public_interval((value, value))
        assert Fraction(bounds['lower_decimal']) <= value <= Fraction(bounds['upper_decimal'])
        assert exact(bounds['lower_binary64']) <= value <= exact(bounds['upper_binary64'])
    return {'passed': True, 'endpoint_products_and_additions': True, 'negative_scale_order_control': True,
        'cross_zero_square_negative_control': True, 'inward_upper_rounding_negative_control': True,
        'square_root_squared_checks': True, 'gelu_zero_symmetry_and_independent_coarse_bounds': True,
        'group_centering_shift_invariance_and_wrong_uncentered_negative_control': True,
        'integer_dyadic_dot_matches_fraction_oracle': True, 'signed_decimal_and_binary64_outward_conversions': True}


class AnchoredGraphs:
    def __init__(self, inputs, protocol, *, deadline):
        self.inputs, self.protocol, self.deadline = inputs, protocol, deadline
        self.groups, self.candidates, self.width = inputs['h1'].shape
        self.h1 = dyadic_rows(inputs['h1'].reshape(-1, self.width))
        self.h3 = dyadic_rows(inputs['h3'].reshape(-1, self.width))
        self.z4 = [[exact(x) for x in row] for row in inputs['z4'].reshape(-1, 4)]
        self.b1 = [[exact(x) for x in row] for row in inputs['b1']]
        self.b3 = exact(inputs['b3'][0, 0]); self.bias = exact(inputs['bias'])
        self.targets = [exact(x) for x in inputs['targets'].ravel()]
        self.masses = [exact(x) for x in protocol['group_masses']]
        self.old_a3 = [exact(x) for x in inputs['a3'][0]]
        stored = [exact(w)+self.b3*a for w, a in zip(inputs['base_w3'], self.old_a3, strict=True)]
        self.heads = {'original_stored_real_head': stored, 'f64_head_anchor': [exact(x) for x in inputs['head']]}
        self.baseline, self.body_cache, self.loss_cache, self.base_gelu = {}, {}, {}, {}
        for name, head in self.heads.items():
            scores = [value+self.bias for value in dyadic_dot_rows(self.h3, head)]
            loss, grouped = data_loss([(x, x) for x in scores], self.targets, self.masses, self.candidates)
            if loss[0] != loss[1]:
                raise ArithmeticError('zero-update baseline must be an exact rational point')
            self.baseline[name] = {'loss': loss, 'grouped': grouped, 'scores': [(x, x) for x in scores]}

    def check_time(self):
        if time.perf_counter() > self.deadline:
            raise TimeoutError('fixed rational-validation time budget exceeded')

    def body_bounds(self, a1):
        key = previous.array_sha(a1)
        if key in self.body_cache:
            return self.body_cache[key]
        delta = [[exact(a1[k, j])-exact(self.inputs['a1'][k, j]) for j in range(self.width)] for k in range(2)]
        projected = [dyadic_dot_rows(self.h1, row) for row in delta]
        changed, dz_values = [], []
        for row, z in enumerate(self.z4):
            intervals, dz_row = [], []
            for channel in range(4):
                self.check_time()
                dz = sum(self.b1[channel][k]*projected[k][row] for k in range(2))
                dz_row.append(dz)
                if dz == 0:
                    intervals.append((Fraction(0), Fraction(0))); continue
                identity = (row, channel)
                if identity not in self.base_gelu:
                    self.base_gelu[identity] = ri.outward_bounds(ri.gelu_bounds(z[channel]))
                new = ri.outward_bounds(ri.gelu_bounds(z[channel]+dz))
                intervals.append(ri.outward_bounds(subtract_bounds(new, self.base_gelu[identity])))
            changed.append(intervals); dz_values.append(dz_row)
        self.body_cache[key] = changed, dz_values
        return changed, dz_values

    def candidate_losses(self, a1, a3):
        key = previous.array_sha(a1), previous.array_sha(a3)
        if key in self.loss_cache:
            return self.loss_cache[key]
        delta_hidden, delta_z = self.body_bounds(a1)
        delta_head = [self.b3*(exact(value)-old) for value, old in zip(a3[0], self.old_a3, strict=True)]
        result = {}
        for name, old in self.heads.items():
            head = [x+dx for x, dx in zip(old, delta_head, strict=True)]
            if name == 'original_stored_real_head':
                expected = [exact(w)+self.b3*exact(a) for w, a in zip(self.inputs['base_w3'], a3[0], strict=True)]
                if head != expected:
                    raise ArithmeticError('stored-head algebraic reconstruction mismatch')
            affine = [x+self.bias for x in dyadic_dot_rows(self.h3, head)]
            scores = []
            for value, changes in zip(affine, delta_hidden, strict=True):
                interval = ri.add_bounds((value, value), sum_bounds([ri.scale_bounds(head[j], changes[j]) for j in range(4)]))
                scores.append(interval if interval[0] == interval[1] else ri.outward_bounds(interval))
            loss, grouped = data_loss(scores, self.targets, self.masses, self.candidates)
            result[name] = {'loss': loss, 'grouped': grouped, 'scores': scores}
        result['exact_delta_z_sha256'] = hashlib.sha256(previous.canonical([
            [fraction_record(x) for x in row] for row in delta_z])).hexdigest()
        result['body_anchor_unchanged'] = all(x == 0 for row in delta_z for x in row)
        self.loss_cache[key] = result
        return result


def write_private(path, value):
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, 'w') as stream:
        json.dump(value, stream, indent=2, allow_nan=False); stream.write('\n')


def main():
    p = previous.parser()
    p.add_argument('--previous-audit', type=Path, required=True)
    p.add_argument('--previous-audit-sha256', required=True)
    p.add_argument('--validation-protocol', type=Path, required=True)
    p.add_argument('--validation-protocol-sha256', required=True)
    args = p.parse_args(); started = time.perf_counter()
    public_path, private_path = args.out/'GELU_ENDPOINT_INTERVALS.json', args.out/'GELU_ENDPOINT_WITNESSES.private.json'
    if public_path.exists() or private_path.exists():
        raise ValueError('preserve existing endpoint evidence')
    for path, digest in [(args.previous_audit, args.previous_audit_sha256),
                         (args.validation_protocol, args.validation_protocol_sha256)]:
        if previous.sha(path) != digest:
            raise ValueError('prior audit or endpoint protocol identity mismatch')
    plan = json.loads(args.validation_protocol.read_text())
    initial_source_sha = previous.sha(Path(__file__))
    if (plan['helper_sha256'] != HELPERS or plan['old_protocol_sha256'] != args.protocol_sha256
            or plan['validation_source_sha256'] != initial_source_sha
            or plan['intermediate_outward_dyadic_bits'] != 160 or plan['public_decimal_places'] != 18):
        raise ValueError('endpoint helper or original protocol binding mismatch')
    checks = controls()
    protocol, seal, fit, native, inputs, candidates = previous.read_bound(args)
    if (plan['input_sha256'] != protocol['input_sha256'] or plan['candidate_archive_sha256'] != seal['candidate_archive_sha256']
            or plan['fit_seal_sha256'] != args.fit_seal_sha256 or plan['previous_audit_sha256'] != args.previous_audit_sha256):
        raise ValueError('endpoint protocol binds different frozen observations or candidates')
    prior = json.loads(args.previous_audit.read_text())
    if (prior['fit_seal_sha256'] != args.fit_seal_sha256 or prior['candidate_archive_sha256'] != seal['candidate_archive_sha256']
            or prior['input_sha256'] != protocol['input_sha256'] or prior['all_requested_audit_checks_passed'] is not False):
        raise ValueError('earlier negative audit is not the bound immutable record')
    grid = [(f'{family}_r{radius:g}_eta{eta:g}', radius, eta) for family in protocol['families']
            for radius in protocol['radii'] for eta in protocol['etas']]
    if [row['id'] for row in fit['records']] != [x[0] for x in grid] or len(grid) != 12:
        raise ValueError('frozen twelve-candidate identity mismatch')
    graphs = AnchoredGraphs(inputs, protocol, deadline=started+plan['maximum_wall_seconds'])
    expected_profiles = ['original_stored_real_head', 'f64_head_anchor']
    if plan['profiles_in_order'] != expected_profiles or list(graphs.heads) != expected_profiles:
        raise ValueError('anchored profile contract mismatch')
    private_baselines = {name: {'data_loss_interval': interval_record(value['loss']),
        'grouped_data_loss_intervals': [interval_record(x) for x in value['grouped']],
        'logit_intervals': [interval_record(x) for x in value['scores']]} for name, value in graphs.baseline.items()}
    records, witnesses = [], []
    for row, (cid, radius, eta) in zip(fit['records'], grid, strict=True):
        public = {'id': cid, 'status': 'unresolved', 'profiles': {}}
        records.append(public)
        try:
            graphs.check_time()
            if row['status'] != 'exported' or not previous.same_float(row['ridge'], eta*fit['initial_joint_ridge_scale']):
                raise ValueError('candidate missing or fixed regularizer identity mismatch')
            a1, a3, u = [candidates[cid+'__'+key] for key in ['a1', 'a3', 'u']]
            for key, value in [('a1', a1), ('a3', a3), ('u', u)]:
                if previous.array_sha(value) != row['candidate_array_sha256'][key]:
                    raise ValueError('candidate bytes changed')
            budget, limit = previous.exact_budget(inputs, a1, a3, protocol, radius)
            r = budget['normalized_physical_norm_squared']
            norm2 = Fraction(int(r['numerator']), int(r['denominator']))
            lam = exact(row['ridge']); penalty = lam*norm2/2
            coordinate2 = sum((exact(x)**2 for x in u), Fraction(0))
            losses = graphs.candidate_losses(a1, a3)
            witness = {'id': cid, 'status': 'evaluated', 'candidate_array_sha256': row['candidate_array_sha256'],
                'normalized_physical_squared_norm': fraction_record(norm2), 'lambda_dyadic': fraction_record(lam),
                'normalized_physical_radius_interval': interval_record(ri.sqrt_bounds(norm2)),
                'physical_ridge_penalty': fraction_record(penalty), 'exact_qr_coordinate_squared_norm': fraction_record(coordinate2),
                'physical_norm_minus_qr_coordinate_norm_squared': fraction_record(norm2-coordinate2),
                'physical_budget_passed': budget['comparison_passed'], 'profiles': {},
                'exact_delta_z_sha256': losses['exact_delta_z_sha256']}
            for name in expected_profiles:
                baseline, candidate = graphs.baseline[name]['loss'], losses[name]['loss']
                decrease = subtract_bounds(baseline, candidate)
                objective = ri.add_bounds(candidate, (penalty, penalty))
                gain = subtract_bounds(baseline, objective)
                witness['profiles'][name] = {'baseline_data_loss_interval': interval_record(baseline),
                    'candidate_data_loss_interval': interval_record(candidate), 'candidate_objective_interval': interval_record(objective),
                    'data_loss_decrease_interval': interval_record(decrease), 'regularized_gain_interval': interval_record(gain),
                    'grouped_candidate_data_loss_intervals': [interval_record(x) for x in losses[name]['grouped']],
                    'candidate_logit_intervals': [interval_record(x) for x in losses[name]['scores']],
                    'strict_regularized_decrease': gain[0] > 0}
                public['profiles'][name] = {'baseline_data_loss': public_interval(baseline), 'candidate_data_loss': public_interval(candidate),
                    'data_loss_decrease': public_interval(decrease), 'candidate_regularized_objective': public_interval(objective),
                    'regularized_gain': public_interval(gain), 'strict_regularized_decrease': gain[0] > 0,
                    'status': 'strict_decrease' if gain[0] > 0 else ('strict_increase' if gain[1] < 0 else 'unresolved')}
            public.update(status='evaluated', normalized_physical_squared_norm=public_interval((norm2, norm2)),
                normalized_physical_radius=public_interval(ri.sqrt_bounds(norm2)), lambda_dyadic_value=public_interval((lam, lam)),
                physical_ridge_penalty=public_interval((penalty, penalty)), actual_stored_budget_passed=budget['comparison_passed'],
                physical_squared_norm_equals_exact_qr_coordinate_norm=norm2 == coordinate2,
                body_anchor_unchanged=losses['body_anchor_unchanged'],
                private_witness_sha256=hashlib.sha256(previous.canonical(witness)).hexdigest())
            witnesses.append(witness)
        except Exception as error:
            public.update(status='unresolved', error_type=type(error).__name__)
            witnesses.append({'id': cid, 'status': 'unresolved', 'error_type': type(error).__name__, 'error': str(error)})
        print(json.dumps({'completed_candidate': cid, 'status': public['status'],
            'strict_decrease_profiles': [name for name, x in public['profiles'].items() if x['strict_regularized_decrease']]}), flush=True)
    immutable = [(args.previous_audit, args.previous_audit_sha256), (args.validation_protocol, args.validation_protocol_sha256),
        (args.inputs, protocol['input_sha256']), (args.input_manifest, protocol['input_manifest_sha256']),
        (args.protocol, args.protocol_sha256), (args.source_manifest, args.source_manifest_sha256),
        (args.fit_dir/'GELU_FIT_SEAL.json', args.fit_seal_sha256),
        (args.fit_dir/'GELU_F64_RESULTS.json', seal['results_sha256']),
        (args.fit_dir/'GELU_CANDIDATES.private.npz', seal['candidate_archive_sha256']),
        (args.native_result, args.native_result_sha256)]
    unchanged = all(previous.sha(path) == digest for path, digest in immutable)
    unchanged &= all(previous.sha(HERE/name) == digest for name, digest in HELPERS.items())
    unchanged &= previous.sha(Path(__file__)) == initial_source_sha
    for item in json.loads(args.source_manifest.read_text())['files']:
        unchanged &= previous.sha(args.source_root/item['path']) == item['sha256']
    if not unchanged:
        raise ValueError('bound original evidence changed during endpoint validation')
    source_sha = initial_source_sha
    private = {'schema': 'hepta.gelu.anchored_endpoint_intervals.private.v1',
        'validation_source_sha256': source_sha, 'validation_protocol_sha256': args.validation_protocol_sha256,
        'input_sha256': protocol['input_sha256'], 'candidate_archive_sha256': seal['candidate_archive_sha256'],
        'previous_audit_sha256': args.previous_audit_sha256, 'baselines': private_baselines, 'records': witnesses}
    args.out.mkdir(parents=True, exist_ok=True); write_private(private_path, private)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    evaluated = [row for row in records if row['status'] == 'evaluated']
    counts = {name: sum(row['profiles'].get(name, {}).get('strict_regularized_decrease', False) for row in records)
              for name in expected_profiles}
    result = {'schema': 'hepta.gelu.anchored_endpoint_intervals.v1', 'complete': True,
        'validation_source_sha256': source_sha, 'helper_sha256': HELPERS,
        'validation_protocol_sha256': args.validation_protocol_sha256, 'original_protocol_sha256': args.protocol_sha256,
        'source_manifest_sha256': args.source_manifest_sha256, 'input_sha256': protocol['input_sha256'],
        'fit_seal_sha256': args.fit_seal_sha256, 'candidate_archive_sha256': seal['candidate_archive_sha256'],
        'native_result_sha256': args.native_result_sha256, 'previous_audit_sha256': args.previous_audit_sha256,
        'previous_audit_overall_passed': False, 'previous_step_lower_pass_count': 68, 'previous_step_accept_count': 70,
        'old_step_failures_repaired_or_overwritten': False, 'profiles': plan['profile_definitions'],
        'anchor_input_keys': plan['anchor_input_keys'], 'weight_rule': plan['weight_rule'],
        'ridge_rule': plan['ridge_rule'], 'heads_identical_before_edit': graphs.heads[expected_profiles[0]] == graphs.heads[expected_profiles[1]],
        'baseline_data_loss': {name: public_interval(value['loss']) for name, value in graphs.baseline.items()},
        'rational_interval_controls': checks, 'records': records,
        'prescribed_candidates': 12, 'evaluated_candidates': len(evaluated), 'unresolved_candidates': 12-len(evaluated),
        'strict_regularized_decrease_counts': counts,
        'all_24_profile_endpoints_strictly_decrease': len(evaluated) == 12 and all(value == 12 for value in counts.values()),
        'all_12_actual_stored_budgets_passed': len(evaluated) == 12 and all(row['actual_stored_budget_passed'] for row in evaluated),
        'private_witness_filename': private_path.name, 'private_witness_sha256': previous.sha(private_path),
        'rational_numerators_and_denominators_in_public_report': False,
        'helper_series_tail_bits': ri.TAIL_BITS, 'intermediate_outward_dyadic_bits': 160, 'public_decimal_places': 18,
        'native_model_forwards': 0, 'optimizer_steps': 0, 'new_candidates_generated': 0, 'winner_selected': False,
        'distinct_factor_pairs_evaluated': len(graphs.loss_cache), 'distinct_body_factors_evaluated': len(graphs.body_cache),
        'numpy_for_npz_decoding': np.__version__,
        'scope': 'Two explicit anchored real scorer graphs on historical TRAIN inputs; not a complete native-real model proof, not unseen-quality admission, and not validation of the original 70 floating-point step bounds.',
        'frozen_evidence_unchanged': bool(unchanged),
        'cost': {'wall_seconds_after_import': time.perf_counter()-started,
                 'process_cpu_seconds': usage.ru_utime+usage.ru_stime, 'process_peak_rss_kib': usage.ru_maxrss}}
    public_path.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'complete': True, 'evaluated': len(evaluated), 'strict_decrease_counts': counts,
        'public_result_sha256': previous.sha(public_path), 'private_witness_sha256': previous.sha(private_path), 'cost': result['cost']}))


if __name__ == '__main__':
    main()
