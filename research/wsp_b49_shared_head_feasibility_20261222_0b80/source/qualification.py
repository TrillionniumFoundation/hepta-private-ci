"""Fixed synthetic qualification; no files, actual states, heads, or model calls.

Source preparation until the enclosing protocol is approved. The independent
Decimal reference is a fixed-fixture cross-check. One generic 49-variable
projection is included; its feature is not an observed hidden state.
"""
from decimal import (Context, Decimal, DivisionByZero, InvalidOperation,
                     Overflow, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN)
from fractions import Fraction as F
import hashlib
import json
import math
import struct


class QualificationFailure(RuntimeError):
    """Caller must save partial_report and reject later actual-data phases."""

    def __init__(self, message, partial_report):
        super().__init__(message)
        self.partial_report = partial_report


def _interval(lower, upper, lower_open=False, upper_open=False):
    # Analytic fixture values, not output of the target interval implementation.
    return dict(lower=str(lower), upper=str(upper), lower_open=lower_open,
                upper_open=upper_open, empty=False, reason=None)


def _record(name, c, target, *, tie=False):
    phi = (F(0),) * 48 + (F(1),)
    q = (F(0), c, c if tie else F(-1), F(-1))
    if target < 4:
        edge = min(c, F(1))
        interval = _interval(-edge, edge)
    elif target == 4:
        interval = _interval(F(-1), -c, False, True)
    else:
        interval = _interval(c, F(1), True, False)
    return dict(feature49=phi, fixed_scores=q, mask=[True] * 6,
                teacher=target, saved_interval=interval,
                source=dict(synthetic_fixture=name, actual_world=False))


def _decimal_reference(c, budget, counts):
    """Directed ratio, monotone ln, then one Decimal neighbour on each side.

    Decimal.ln is specified as correctly rounded HALF_EVEN:
    https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.ln
    No binary floating log, target series, or target range reduction is used.
    """
    budget()
    counts['decimal_reference_intended'] += 1
    if c == 0:
        counts['decimal_reference_returned'] += 1
        return F(0), F(0)
    ratio = (F(1) + c) / (F(1) - c)
    if max(abs(ratio.numerator).bit_length(), ratio.denominator.bit_length()) > 2200:
        raise ValueError('fixed synthetic Decimal ratio extent')
    ctx = Context(prec=384, rounding=ROUND_HALF_EVEN, Emin=-2048, Emax=2048,
                  capitals=1, clamp=0, flags=[],
                  traps=[InvalidOperation, DivisionByZero, Overflow])
    n, d = Decimal(ratio.numerator), Decimal(ratio.denominator)
    ctx.rounding = ROUND_FLOOR
    left = ctx.divide(n, d)
    ctx.rounding = ROUND_CEILING
    right = ctx.divide(n, d)
    ctx.rounding = ROUND_HALF_EVEN
    values = []
    for value in (left, right):
        budget(); counts['decimal_ln_intended'] += 1
        values.append(value.ln(context=ctx))
        counts['decimal_ln_returned'] += 1
    # ln(ratio) is nonnegative. Avoid next_minus(0)'s remote subnormal exponent.
    low = Decimal(0) if values[0] == 0 else values[0].next_minus(context=ctx)
    high = values[1].next_plus(context=ctx)
    for value in (low, high):
        t = value.as_tuple()
        if not value.is_finite() or len(t.digits) > 384 or not -1024 <= t.exponent <= 1024:
            raise ValueError('bounded finite independent Decimal enclosure')
    answer = F(low), F(high)
    if not F(0) <= answer[0] <= answer[1]:
        raise ValueError('ordered nonnegative independent Decimal enclosure')
    budget(); counts['decimal_reference_returned'] += 1
    return answer


def run(np, work, budget, source_bytes=None):
    """JSON-safe report, or an exception carrying the retained partial report.

    source_bytes is unused: zero synthetic/actual heads and zero actual arrays
    or file reads. A float solver status cannot replace exact stored-word gates.
    """
    counts = dict(assertions=0, decimal_reference_intended=0,
                  decimal_reference_returned=0, decimal_ln_intended=0,
                  decimal_ln_returned=0, rejection_intended=0,
                  rejection_raised=0, rejection_matched=0)
    report = dict(schema='hepta.b49.shared49.synthetic-qualification.v1',
                  passed=False, counts=counts, log_fixtures=[], row_checks=[],
                  rank_fixtures=[], body_fixtures=[], rejections=[],
                  source_bytes_used=False, synthetic_head_calls=0,
                  actual_head_calls=0, actual_payload_reads=0,
                  model_calls=0, BFS_calls=0, DP_calls=0, PMF_calls=0,
                  fixed_fixtures_only=True, random_draws=0,
                  self_authored_qualification_not_independent_peer_review=True)

    def need(condition, message):
        counts['assertions'] += 1
        if not condition:
            raise AssertionError(message)

    def call(name, fn, *args):
        counts[name + '_intended'] = counts.get(name + '_intended', 0) + 1
        budget()
        result = fn(*args)
        # Count original return before observer validation or serialization.
        counts[name + '_returned'] = counts.get(name + '_returned', 0) + 1
        return result

    def reject(name, kind, text, fn):
        counts['rejection_intended'] += 1
        budget()
        try:
            fn()
        except BaseException as exc:
            counts['rejection_raised'] += 1
            matched = type(exc) is kind and str(exc) == text
            report['rejections'].append(dict(name=name, exception=type(exc).__name__,
                                             message=str(exc)[:2000], matched=matched))
            if not matched:
                raise  # Budget/timeout or an unexpected error is never a passing rejection.
            counts['rejection_matched'] += 1
        else:
            raise AssertionError('invalid fixture was accepted: ' + name)

    try:
        budget()
        from rational_logit_bounds import RationalLogitBounds
        from modular_zero_rank import witness
        from logit_system import make_system, check_rows, STRICT_MARGIN
        import body_geometry as body
        import convex_proposal as proposal
        need(proposal.np is np, 'same caller-qualified NumPy module')
        need(STRICT_MARGIN == F(1, 1 << 40), 'frozen sufficient strict margin')
        need(body.MUTABLE == tuple(range(144, 192)) + (195,), 'fixed49 mutable word axis')
        logs = call('log_constructor', RationalLogitBounds, work, budget)
        thresholds = (F(0), F(1, 1 << 1074), F(1, 16), F(1, 4), F(1, 3),
                      F(1, 2), F(3, 4), F((1 << 53) - 1, 1 << 53))
        enclosures = {}
        for c in thresholds:
            lo, hi = call('direct_log_bounds', logs.bounds, c)
            ref_lo, ref_hi = _decimal_reference(c, budget, counts)
            need(lo <= ref_lo <= ref_hi <= hi, 'independent logarithm enclosure ' + str(c))
            need(hi - lo <= F(1, 1 << 118), 'fixed logarithm width')
            if c == 0:
                need((lo, hi) == (F(0), F(0)), 'exact zero logarithm')
            enclosures[c] = lo, hi
            report['log_fixtures'].append(dict(c=str(c), lower=str(lo), upper=str(hi),
                decimal_lower=str(ref_lo), decimal_upper=str(ref_hi),
                decimal_precision=384, synthetic_non_dyadic=c == F(1, 3)))
        cached = logs.result().copy()
        repeated = call('direct_log_bounds', logs.bounds, F(1, 4))
        need(repeated == enclosures[F(1, 4)], 'unchanged cached logarithm endpoints')
        after = logs.result()
        need(all(after[k] == cached[k] for k in ('unique_thresholds', 'series_calls', 'total_terms')),
             'repeat performs no new logarithm series')

        records = [
            _record('zero_stop', F(0), 0),
            _record('quarter_fixed', F(1, 4), 1),
            _record('quarter_first_fixed_tie', F(1, 4), 1, tie=True),
            _record('unit_fixed', F(1), 1),
            _record('zero_minus', F(0), 4), _record('zero_plus', F(0), 5),
            _record('quarter_minus', F(1, 4), 4), _record('quarter_plus', F(1, 4), 5),
            _record('minimum_subnormal_fixed', F(1, 1 << 1074), 1)]
        system = call('system', make_system, records, logs, work, budget)
        expected_counts = dict(zero_equalities=1, fixed_slabs=3, unconstrained_fixed=1,
            submit_minus=2, submit_plus=2, interval_revalidations=9)
        need(system['counts'] == expected_counts, 'fixed nine-record structural counts')
        need(len(system['inequalities']) == 12 and len(system['zero_rows']) == 1,
             'exact zero equalities separated from tiny positive slab')
        report['system'] = dict(counts=system['counts'], descriptions=system['descriptions'],
            inequalities=12, records=9, jointly_feasible_fixture_family_claimed=False)
        for i, desc in enumerate(system['descriptions']):
            start, size = desc['first_inequality'], desc['inequalities']
            rows = system['inequalities'][start:start + size]
            c = records[i]['fixed_scores'][1]
            kind = desc['kind']
            if kind == 'ZERO_EQUALITY':
                tests = [(F(0), True), (STRICT_MARGIN, False), (-STRICT_MARGIN, False)]
                expected_rows = [(1, F(0)), (-1, F(0))]
            elif kind == 'UNCONSTRAINED_FIXED':
                tests = [(F(-4), True), (F(4), True)]; expected_rows = []
            elif kind == 'FIXED_SLAB':
                low = enclosures[c][0]
                tests = [(-low, True), (low, True), (F(0), True),
                         (-low - STRICT_MARGIN, False), (low + STRICT_MARGIN, False)]
                expected_rows = [(1, -low), (-1, -low)]
            else:
                sign = -1 if records[i]['teacher'] == 4 else 1
                high = enclosures[c][1]; bound = high + STRICT_MARGIN
                inside_strict_but_not_inner = STRICT_MARGIN / 2 if c == 0 else high
                tests = [(sign * bound, True), (F(0), False),
                         (sign * inside_strict_but_not_inner, False)]
                expected_rows = [(sign, bound)]
            need([(r['sign'], r['bound']) for r in rows] == expected_rows,
                 'exact inward row coefficients/bounds ' + str(i))
            need(all(r['feature'] == i for r in rows), 'original support-row identity')
            for z, expected in tests:
                beta = (F(0),) * 48 + (z,)
                checked = call('row_check', check_rows, rows, system['features'], beta, work, budget)
                report['row_checks'].append(dict(support_row=i, z=str(z), expected_pass=expected,
                    observed_pass=checked['all_exact_inner_rows_pass'], result=checked))
                need(checked['all_exact_inner_rows_pass'] is expected, 'exact boundary sign ' + str(i))

        identity = [(i, tuple(F(int(i == j)) for j in range(49))) for i in range(49)]
        bidiagonal = [(i, tuple(F(1) if j == i else F(1, 2) if i and j == i - 1 else F(0)
                               for j in range(49))) for i in range(49)]
        bad_prime = [(i, tuple(F(65537 if i == 0 else 1) if i == j else F(0)
                              for j in range(49))) for i in range(49)]
        for name, rows, rank in [('identity', identity, 49), ('dyadic_bidiagonal', bidiagonal, 49),
                                 ('rational_full_rank_modular_deficient', bad_prime, 48),
                                 ('empty', [], 0)]:
            result = call('rank', witness, rows, budget)
            need(result['modular_rank'] == rank and result['full_rational_rank_proved'] is (rank == 49),
                 'fixed modular rank result ' + name)
            need(result['modular_deficiency_does_not_prove_rational_deficiency'] is True,
                 'no reverse rational-rank inference')
            expected_pivots = list(range(1, 49)) if name.startswith('rational') else list(range(rank))
            need(result['pivot_columns'] == expected_pivots, 'fixed pivot columns ' + name)
            for selected in result['selected_rows']:
                pivot = selected['pivot']; unit = [int(j == pivot) for j in range(49)]
                original = unit.copy()
                if name == 'dyadic_bidiagonal' and pivot:
                    original[pivot - 1] = 32769  # Exact inverse of 2 mod 65537.
                need(selected['source_row'] == pivot and selected['normalized_pivot_row'] == unit
                     and selected['original_mod_row'] == original, 'analytic pivot witness ' + name)
            raw = json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
            report['rank_fixtures'].append(dict(name=name, rows=len(rows), rank=rank,
                rational_determinant='65537' if name.startswith('rational') else
                    '1' if rank == 49 else None,
                full_rational_rank_proved=result['full_rational_rank_proved'],
                raw_witness_sha256=hashlib.sha256(raw).hexdigest(),
                modular_operations=result['modular_operations'], selected_rows_checked=len(result['selected_rows']),
                modular_deficiency_does_not_prove_rational_deficiency=True))

        parent_words = [0.0] * 196; parent_words[0] = -0.0
        parent = struct.pack('<196d', *parent_words)
        parent_beta = call('exact_beta', body.exact_beta, parent, work)
        need(parent_beta == (F(0),) * 49, 'synthetic zero mutable parent')
        feature = (F(1), F(1)) + (F(0),) * 47
        projection_system = dict(features=[feature], inequalities=[dict(feature=0, sign=1, bound=F(1))])
        solved = call('projection', proposal.solve, projection_system, parent_beta, budget)
        report['projection'] = dict(raw_solver_result=solved, generic_fixture_not_actual_hidden_state=True,
                                    expected_point=['0x1.0000000000000p-1'] * 2 + ['0x0.0p+0'] * 47)
        need(solved['status'] == 'FLOAT_TOLERANCE_REACHED' and solved['solver_calls'] == 1,
             'one tiny projection completed without retry')
        point = tuple(float.fromhex(x) for x in solved['point'])
        need(len(point) == 49 and all(math.isfinite(x) for x in point), 'complete finite tiny point')
        exact_point = tuple(F.from_float(x) for x in point)
        need(exact_point == (F(1, 2), F(1, 2)) + (F(0),) * 47, 'analytic dyadic projection point')
        checked = call('row_check', check_rows, projection_system['inequalities'],
                       projection_system['features'], exact_point, work, budget)
        need(checked['all_exact_inner_rows_pass'], 'stored tiny proposal exact primal feasibility')
        objective = work.mul(F(1, 2), work.sum(work.mul(x, x) for x in exact_point))
        gap = work.sub(objective, F(1, 4))  # Independent multiplier lambda=1/2.
        need(gap == 0, 'analytic one-row primal/dual objective equality')
        report['projection'].update(exact_rows=checked, exact_objective=str(objective),
                                    analytic_dual_value='1/4', exact_gap=str(gap))

        point0 = ['0x0.0p+0'] * 49
        body_specs = [('noop', point0, F(0), True, []),
            ('quarter_edit', [(0.25).hex()] + point0[1:], F(1, 16), True, [144]),
            ('unit_edit_outside_radius', [(1.0).hex()] + point0[1:], F(1), False, [144]),
            ('mutable_signed_zero', [(-0.0).hex()] + point0[1:], F(0), True, [144]),
            ('tiny_projection_outside_radius', solved['point'], F(1, 2), False, [144, 145])]
        for name, words, norm, gate, changed in body_specs:
            candidate = call('serialize', body.serialize, parent, words)
            checked = call('body_check', body.check, parent, candidate, work)
            report['body_fixtures'].append(dict(name=name, result=checked))
            need(F(checked['actual_squared_edit_norm']) == norm and checked['protected147_exact']
                 and checked['actual_word_gate'] is gate and checked['changed_body_word_indices'] == changed,
                 'exact stored-word geometry ' + name)
        changed_protected = bytearray(parent); changed_protected[:8] = struct.pack('<d', 0.0)
        checked = call('body_check', body.check, parent, bytes(changed_protected), work)
        report['body_fixtures'].append(dict(name='protected_signed_zero', result=checked))
        need(not checked['protected147_exact'] and checked['exact_radius_pass']
             and not checked['actual_word_gate'] and checked['changed_body_word_indices'] == [0],
             'byte protection is stricter than numeric equality')

        reject('negative_threshold', ValueError, 'finite threshold c in [0,1)', lambda: logs.bounds(F(-1, 4)))
        reject('unit_threshold', ValueError, 'finite threshold c in [0,1)', lambda: logs.bounds(F(1)))
        reject('floating_threshold', TypeError, 'exact Fraction operands only', lambda: logs.bounds(0.5))
        nondyadic = [(0, (F(1, 3),) + (F(0),) * 48)]
        reject('nondyadic_rank', ValueError, 'bounded dyadic input row', lambda: witness(nondyadic, budget))
        reject('duplicate_rank_identity', ValueError, 'unique ordered source row identity',
               lambda: witness([identity[0], identity[0]], budget))
        bad = _record('bad_axis', F(0), 0); bad['feature49'] = (F(0),) * 48
        reject('short_feature', ValueError, 'exact original bounded hidden/fixed score axis',
               lambda: make_system([bad], logs, work, budget))
        bad = _record('bad_bias', F(0), 0); bad['feature49'] = (F(0),) * 49
        reject('missing_bias', ValueError, 'exact original bounded hidden/fixed score axis',
               lambda: make_system([bad], logs, work, budget))
        bad = _record('bad_mask', F(0), 0); bad['mask'][4] = False
        reject('missing_terminal_action', ValueError, 'original STOP and both submission actions legal',
               lambda: make_system([bad], logs, work, budget))
        bad = _record('stale_interval', F(0), 0); bad['saved_interval']['lower'] = '-1'
        reject('mismatched_saved_interval', ValueError, 'same nonempty saved scalar-action interval',
               lambda: make_system([bad], logs, work, budget))
        bad = _record('later_fixed_tie', F(1, 4), 2, tie=True)
        reject('later_fixed_tie', ValueError, 'same nonempty saved scalar-action interval',
               lambda: make_system([bad], logs, work, budget))
        reject('short_body', ValueError, 'complete original196 F64 body', lambda: body.decode(parent[:-1]))
        bad_body = bytearray(parent); bad_body[144*8:145*8] = struct.pack('<d', math.inf)
        reject('nonfinite_body', ValueError, 'all196 finite actual parameter words',
               lambda: body.decode(bytes(bad_body)))
        report['rational_log_kernel'] = logs.result()
        expected = dict(log_constructor_returned=1, direct_log_bounds_returned=9,
            decimal_reference_returned=8, decimal_ln_returned=14, system_returned=1,
            row_check_returned=33, rank_returned=4, exact_beta_returned=1,
            projection_returned=1, serialize_returned=5, body_check_returned=6,
            rejection_matched=12)
        need(all(counts.get(k) == v for k, v in expected.items()), 'complete fixed qualification axes')
        report['expected_returned_axes'] = expected
        report['scope'] = ('Fixed synthetic numerical/interface qualification only; not actual49 realizability, '
            'original open-system infeasibility, model improvement, or production admission. '
            'The one projected point intentionally fails the separately checked original radius.')
        budget(); report['passed'] = True
        return report
    except BaseException as exc:
        report['failure'] = dict(exception=type(exc).__name__, message=str(exc)[:2000])
        raise QualificationFailure('shared49 synthetic qualification failed: ' + type(exc).__name__, report) from exc
