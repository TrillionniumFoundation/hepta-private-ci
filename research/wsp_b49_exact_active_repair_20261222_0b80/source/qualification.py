"""Fixed synthetic source only until ROOT approves one bounded qualification.

No files, arrays, model, QP, randomness, or real teacher data are opened here.
Closed forms below are independent of the target LDL implementation.
"""
from fractions import Fraction as F
import math
import struct

import body_geometry as body
import exact_active_repair as target


class QualificationFailure(RuntimeError):
    def __init__(self, partial_report):
        self.partial_report = partial_report
        super().__init__('fixed exact-active synthetic qualification failed')


def run(work, budget):
    counts = dict(assertions=0, repair_intended=0, repair_returned=0,
                  direct_check_rows_intended=0, direct_check_rows_returned=0,
                  serialization_intended=0, serialization_returned=0,
                  exact_beta_intended=0, exact_beta_returned=0,
                  body_check_intended=0, body_check_returned=0,
                  RN_conversions_intended=0, RN_conversions_returned=0,
                  rejection_intended=0, rejection_observed=0)
    report = dict(schema='hepta.b49.exact-active.synthetic.v1',
                  complete=False, passed=False, counts=counts, cases=[],
                  real_payload_reads=0, actual_payload_reads=0, model_calls=0,
                  head_calls=0, synthetic_head_calls=0, QP_calls=0,
                  BFS_calls=0, DP_calls=0, PMF_calls=0, random_draws=0,
                  reference='fixed one-face and 2x2 determinant closed forms',
                  reference_arithmetic='small fixed Fraction formulas; not counted as target ExactBudget method calls',
                  self_authored_qualification_not_independent_peer_review=True)

    def require(condition, message):
        budget()
        counts['assertions'] += 1
        if not condition:
            raise AssertionError(message)

    def call(kind, function, *args):
        budget()
        counts[kind + '_intended'] += 1
        result = function(*args)
        counts[kind + '_returned'] += 1
        return result

    def rejected(name, fragment, function):
        counts['rejection_intended'] += 1
        try:
            function()
        except ValueError as exc:
            counts['rejection_observed'] += 1
            require(fragment in str(exc), 'specific rejection: ' + name)
            report['cases'].append(dict(name=name, expected_rejection=True,
                                        exception_class=type(exc).__name__, reason=str(exc)))
        else:
            raise AssertionError('expected rejection missing: ' + name)

    def feature(position, magnitude=F(1)):
        values = [F(0)] * 49
        values[position] = magnitude
        values[48] = F(1)
        return tuple(values)

    def system(features, definitions):
        return dict(features=list(features), inequalities=[
            dict(feature=i, sign=s, bound=b) for i, s, b in definitions])

    def one_face_reference(bound, guard):
        values = [F(0)] * 49
        values[0] = values[48] = (bound + guard) / 2
        return tuple(values)

    try:
        parent = tuple(F(0) for _ in range(49))
        rho = F(7473634191514381335401, 18889465931478580854784)
        expected_error = F(1, 1 << 53) + F(1, 1 << 1075)
        expected_total = 49 * expected_error
        expected_guard = 2 * expected_total
        require(target.DIMENSION == 49 and target.RHO_SQUARED == rho and body.RHO_SQUARED == rho,
                'original fixed dimension and radius')
        require(rho < F(1, 2), 'synthetic sphere rejection has a strict bound')
        f0, f1 = feature(0), feature(1)

        one = system([f0], [(0, 1, F(1, 4))])
        a = call('repair', target.repair, one, parent, [0], work, budget)
        expected = one_face_reference(F(1, 4), expected_guard)
        require(a['exact_point'] == expected, 'independent one-face complete49 solution')
        require(a['exact_multipliers'] == ((F(1, 4) + expected_guard) / 2,), 'one-face multiplier')
        require(a['exact_LDL_pivots'] == (F(2),), 'one-face pivot')
        require(a['rounding']['coordinate_error_bounds'] == (expected_error,) * 49 and
                a['rounding']['total_error'] == expected_total and
                a['rounding']['uniform_generation_guard'] == expected_guard, 'fixed guard including subnormal term')
        require(a['one_serialization_eligible'] and a['exact_rows']['all_original_rows_pass'] and
                a['exact_rows']['all_guarded_rows_pass'], 'single face eligible')
        require(a['QP_calls'] == 0 and a['fallback_candidates'] == 0 and
                not a['original_QP_optimality_claimed'], 'no optimizer or optimality claim')
        report['cases'].append(dict(name='single_face', full49_closed_form_equal=True,
                                    guard=str(expected_guard), eligible=True))

        two = system([f0, f1], [(0, 1, F(1, 4)), (1, 1, F(0))])
        b = call('repair', target.repair, two, parent, [0, 1], work, budget)
        # G=[[2,1],[1,2]], determinant3: independent formula, no LDL call.
        r0, r1 = F(1, 4) + expected_guard, expected_guard
        lam0, lam1 = (2 * r0 - r1) / 3, (2 * r1 - r0) / 3
        expected_two = [F(0)] * 49
        expected_two[0], expected_two[1], expected_two[48] = lam0, lam1, lam0 + lam1
        require(b['exact_point'] == tuple(expected_two) and b['exact_multipliers'] == (lam0, lam1),
                'independent 2x2 determinant complete49 solution')
        require(b['exact_LDL_pivots'] == (F(2), F(3, 2)), 'two-face pivots')
        require(lam1 < 0 and b['multipliers_nonnegative'] is False and b['one_serialization_eligible'],
                'negative multiplier is allowed for this fixed affine face')
        require(b['original_QP_optimality_claimed'] is False, 'negative multiplier not miscalled QP optimum')
        report['cases'].append(dict(name='two_faces_negative_multiplier', full49_closed_form_equal=True,
                                    multipliers=[str(lam0), str(lam1)], eligible=True))

        nonactive = system([f0, f1], [(0, 1, F(1, 4)), (1, 1, F(1, 2))])
        c = call('repair', target.repair, nonactive, parent, [0], work, budget)
        require(c['exact_point'] == expected, 'nonactive row cannot alter the selected face')
        require([x['row'] for x in c['exact_rows']['original_failures']] == [1] and
                [x['row'] for x in c['exact_rows']['guarded_failures']] == [1], 'complete nonactive row rejection')
        require(not c['one_serialization_eligible'] and c['exact_original_sphere_pass'], 'no serialization after row rejection')
        report['cases'].append(dict(name='nonactive_row_rejected', rejected_rows=[1], eligible=False))

        far = system([f0], [(0, 1, F(1))])
        d = call('repair', target.repair, far, parent, [0], work, budget)
        require(d['exact_point'] == one_face_reference(F(1), expected_guard), 'sphere fixture has the same closed form')
        require(d['exact_rows']['all_guarded_rows_pass'] and d['coordinate_domain_pass'] and
                not d['exact_original_sphere_pass'] and not d['one_serialization_eligible'], 'original sphere independent rejection')
        report['cases'].append(dict(name='sphere_rejected', rows_pass=True, domain_pass=True, eligible=False))

        zero = system([f0], [(0, 1, F(0)), (0, -1, F(0))])
        e = call('repair', target.repair, zero, parent, [0], work, budget)
        require([x['row'] for x in e['exact_rows']['original_failures']] == [1] and
                not e['one_serialization_eligible'], 'shifted opposite zero rows rejected')
        require(e['original_infeasibility_claimed'] is False, 'guard conflict is not original zero-system impossibility')
        report['cases'].append(dict(name='opposite_zero_rows_guard_conflict', eligible=False,
                                    original_system_infeasibility_claimed=False))

        dependent = system([f0], [(0, 1, F(1, 4)), (0, 1, F(1, 4))])
        rejected('dependent_active_rows', 'nonpositive exact LDL pivot',
                 lambda: call('repair', target.repair, dependent, parent, [0, 1], work, budget))
        rejected('bool_active_index', 'unique original saved active row indices',
                 lambda: call('repair', target.repair, one, parent, [True], work, budget))
        illegal = system([feature(0, F(2))], [(0, 1, F(1, 4))])
        rejected('coefficient_above_one', 'tanh/bias coefficient bound',
                 lambda: call('repair', target.repair, illegal, parent, [0], work, budget))

        # Exactly one conversion of each coordinate of one eligible synthetic point.
        words = []
        for exact in a['exact_point']:
            budget()
            counts['RN_conversions_intended'] += 1
            value = float(exact)
            counts['RN_conversions_returned'] += 1
            require(math.isfinite(value), 'finite once-rounded synthetic coordinate')
            words.append(value.hex())
        parent_bytes = b'\0' * 1568
        candidate = call('serialization', body.serialize, parent_bytes, words)
        stored = call('exact_beta', body.exact_beta, candidate, work)
        expected_mutable = tuple(range(144, 192)) + (195,)
        require(body.MUTABLE == expected_mutable and len(candidate) == 1568, 'independent original mutable49 axis')
        for j, (exact, rounded) in enumerate(zip(a['exact_point'], stored)):
            require(abs(rounded - exact) <= expected_error, 'actual RN storage bound coordinate ' + str(j))
        require(all(parent_bytes[i*8:i*8+8] == candidate[i*8:i*8+8]
                    for i in range(196) if i not in expected_mutable), 'independent complete147 byte protection')
        rows = call('direct_check_rows', target.check_all, one['inequalities'], one['features'], stored, F(0), work, budget)
        require(rows['all_original_rows_pass'], 'actual stored point passes original rows')
        good = call('body_check', body.check, parent_bytes, candidate, work)
        require(good['actual_word_gate'] and good['protected147_exact'] and good['exact_radius_pass'], 'stored original body gate')
        broken = bytearray(candidate)
        broken[0:8] = struct.pack('<d', 1.0)
        bad_protection = call('body_check', body.check, parent_bytes, bytes(broken), work)
        require(not bad_protection['protected147_exact'] and not bad_protection['actual_word_gate'], 'protected-word mutation rejected')
        outside = bytearray(candidate)
        outside[144*8:145*8] = struct.pack('<d', 1.0)
        bad_radius = call('body_check', body.check, parent_bytes, bytes(outside), work)
        require(bad_radius['protected147_exact'] and not bad_radius['exact_radius_pass'] and
                not bad_radius['actual_word_gate'], 'actual stored radius rejection')
        report['storage'] = dict(once_rounded_coordinates=49, original_rows_pass=True,
                                protected147=True, original_radius=True,
                                protected_word_negative_control_rejected=True,
                                radius_negative_control_rejected=True)
        expected_counts = dict(repair_intended=8, repair_returned=5,
                               direct_check_rows_intended=1, direct_check_rows_returned=1,
                               serialization_intended=1, serialization_returned=1,
                               exact_beta_intended=1, exact_beta_returned=1,
                               body_check_intended=3, body_check_returned=3,
                               RN_conversions_intended=49, RN_conversions_returned=49,
                               rejection_intended=3, rejection_observed=3)
        require(counts['assertions'] == 126 and all(counts[k] == v for k, v in expected_counts.items()),
                'complete fixed synthetic call axes')
        report['expected_call_counts'] = expected_counts
        report['expected_assertions'] = 127
        report['complete'] = report['passed'] = True
        budget()
        return report
    except BaseException as exc:
        report['failure'] = dict(exception_class=type(exc).__name__, reason=str(exc)[:240])
        raise QualificationFailure(report) from exc
