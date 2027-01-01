"""One fixed grid qualification against saved R397 bytes; no old candidate replay."""
from dataclasses import asdict, is_dataclass, replace
from fractions import Fraction as F
import hashlib
import json

import grid_confidence as candidate

BASELINE_BYTES = 354464
BASELINE_SHA = '7216d6da80902f62bc10317cc3adcab78ba59495917bf556e126c8b2fbcdb696'
GRID_MAXIMUM = 12


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def plain(value):
    if is_dataclass(value):
        return plain(asdict(value))
    if type(value) is dict:
        return {key: plain(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [plain(item) for item in value]
    return value


def strict_object(pairs):
    answer = {}
    for key, value in pairs:
        require(key not in answer, 'duplicate baseline JSON key')
        answer[key] = value
    return answer


def decode(value):
    if type(value) is dict:
        if set(value) == {'numerator_hex', 'denominator_hex'}:
            ntext, dtext = value['numerator_hex'], value['denominator_hex']
            require(type(ntext) is str and type(dtext) is str, 'fraction wire strings')
            numerator, denominator = int(ntext, 16), int(dtext, 16)
            require(hex(numerator) == ntext and hex(denominator) == dtext and denominator > 0,
                    'canonical fraction wire')
            result = F(numerator, denominator)
            require((result.numerator, result.denominator) == (numerator, denominator),
                    'reduced fraction wire')
            return result
        return {key: decode(item) for key, item in value.items()}
    if type(value) is list:
        return [decode(item) for item in value]
    require(value is None or type(value) in (bool, int, str), 'exact baseline JSON types')
    return value


def call(report, name, arguments, refusal=None):
    row = dict(name=name, arguments=plain(arguments), journal={}, returned_value=None,
               returned_value_recorded=False, expected_refusal=refusal, error=None)
    report['calls'].append(row)
    report['calls_entered'] += 1
    try:
        value = getattr(candidate, name)(*arguments, row['journal'])
        row['returned_value'] = plain(value)
        row['returned_value_recorded'] = True
        report['calls_returned'] += 1
    except ValueError as error:
        row['error'] = dict(type=type(error).__name__, message=str(error))
        if refusal is None or str(error) != refusal:
            raise
        require(row['journal'].get('status') == 'REFUSED', 'refusal journal terminal')
        report['expected_refusals'] += 1
        return None
    require(refusal is None, 'expected refusal instead returned')
    require(row['journal']['status'] == 'COMPLETE', 'candidate completion')
    return value


def verify_grid(arguments, answer):
    alpha, epoch, keys, coordinates, count, maximum = arguments
    require((answer.alpha, answer.epoch, answer.key_count, answer.positive_coordinates,
             answer.count, answer.maximum_index) == arguments, 'grid input identity')
    require(len(answer.points) == maximum + 1, 'complete finite grid')
    common = alpha / (epoch * (epoch + 1) * keys * coordinates)
    total_budget = F(0)
    for index, point in enumerate(answer.points):
        allocation = common / ((index + 1) * (index + 2))
        q = point.exponent
        require(type(q) is int and 1 <= q <= 48, 'positive integer exponential witness')
        require(2 * 24 ** q * allocation.denominator <= 65 ** q * allocation.numerator,
                'whole integer exponential upper witness')
        require(2 * 24 ** (q - 1) * allocation.denominator > 65 ** (q - 1) * allocation.numerator,
                'minimal integer exponential witness')
        expected = (index, F(1, 1 << index), allocation, F(q * (1 << index), count) + F(1, 8 << index))
        require((point.index, point.tilt, point.allocation, point.normalized_bound) == expected,
                'complete grid coordinate')
        total_budget += allocation
    chosen = min(answer.points, key=lambda point: (point.normalized_bound, point.index))
    require(answer.selected_index == chosen.index, 'deterministic minimum grid index')
    require(answer.normalized_radius == min(F(1), chosen.normalized_bound), 'grid support clamp')
    require(answer.allocated_grid_budget == total_budget == common * F(maximum + 1, maximum + 2),
            'finite grid budget without prefix spending')


def comparison(old, new, label):
    return dict(label=label, baseline=old, grid=new, difference=old-new,
                grid_over_baseline=new/old if old else None,
                strictly_smaller=new < old, joint_minimum_used=False)


def direct_bound(errors):
    """Declared profile BV=2, beta=1/4, mH=2, gamma=cost=1, d=2."""
    em, ea, eb = [sum(errors[2*i:2*i+2], F(0)) for i in range(3)]
    ec, ed = errors[-2:]
    mean = 2 * em + ec
    centered_second = 4 * ea + 4 * eb + 6 * em + ed + 3 * ec
    variance = centered_second + 3 * mean
    risk = mean + variance / 8
    return dict(mean_error=mean, centered_second_error=centered_second,
                variance_error=variance, risk_function_error=risk, backup_error=risk/2,
                common_payoff_lower=F(-3), common_payoff_upper=F(0),
                continuation_lipschitz=F(1, 2), monotone_profile=True)


def qualify(report, baseline_bytes):
    require(type(report) is dict and not report, 'fresh report')
    report.update(schema='hepta.grid-confidence.fixed-qualification.v1', status='RUNNING',
                  calls=[], calls_entered=0, calls_returned=0, expected_refusals=0,
                  current_case=None, first_error=None, h_calls=0, model_calls=0,
                  provider_calls=0, hia_calls=0, old_qualification_replays=0,
                  radius_comparisons=[], direct_bound_comparisons=[])
    try:
        report['current_case'] = 'saved_baseline_identity'
        require(type(baseline_bytes) is bytes and len(baseline_bytes) == BASELINE_BYTES,
                'whole baseline byte count')
        require(hashlib.sha256(baseline_bytes).hexdigest() == BASELINE_SHA, 'whole baseline digest')
        baseline = decode(json.loads(baseline_bytes, object_pairs_hook=strict_object))
        require(baseline['status'] == 'PASS' and baseline['first_error'] is None
                and baseline['secondary_errors'] == [], 'original baseline terminal')
        old = baseline['qualification']
        require((old['calls_entered'], old['calls_returned'], old['expected_refusals']) == (154, 142, 12),
                'saved baseline fixed counts')
        report['baseline'] = dict(bytes=BASELINE_BYTES, sha256=BASELINE_SHA,
                                  source='SAVED_ORIGINAL_RESULT_ONLY', old_candidate_calls=0)

        report['current_case'] = 'fixed_radius_edges'
        radius_one = None
        for ordinal, saved in enumerate(old['calls'][:6]):
            require(saved['name'] == 'outward_radius', 'fixed original edge function')
            arguments = (*saved['arguments'][:5], GRID_MAXIMUM)
            answer = call(report, 'grid_radius', arguments)
            verify_grid(arguments, answer)
            if ordinal == 0:
                radius_one = answer
            report['radius_comparisons'].append(comparison(saved['returned_value'][2],
                answer.normalized_radius, 'edge_' + str(ordinal)))

        report['current_case'] = 'fair_bernoulli_all_paths'
        alive, rows, budget = [1], [], None
        report['finite_paths'] = dict(horizon=128, law='iid_Bernoulli_1/2', rows=rows,
                                      completed_prefix=0, inference_scope='THIS_FINITE_LAW_ONLY')
        for count in range(1, 129):
            row = dict(n=count, radius=None, status='RADIUS_PENDING', surviving_counts={},
                       first_crossing_paths=0, ever_crossed_paths=None)
            rows.append(row)
            arguments = (F(1, 10), 1, 1, 1, count, GRID_MAXIMUM)
            answer = call(report, 'grid_radius', arguments)
            radius = answer.normalized_radius
            row.update(radius=radius, status='COUNTING_PATHS')
            verify_grid(arguments, answer)
            if budget is None:
                budget = answer.allocated_grid_budget
            require(answer.allocated_grid_budget == budget, 'same all-time grid budget at every prefix')
            next_alive = [0] * (count + 1)
            row.update(dense_surviving_counts=next_alive, current_successes=None, completed_positions=0)
            for successes in range(count + 1):
                row['current_successes'] = successes
                paths = (alive[successes - 1] if successes else 0)
                paths += alive[successes] if successes < len(alive) else 0
                if abs(F(2 * successes - count, 2 * count)) <= radius:
                    next_alive[successes] = paths
                else:
                    row['first_crossing_paths'] += paths
                row['completed_positions'] = successes + 1
            alive = next_alive
            row['surviving_counts'] = {str(j): n for j, n in enumerate(alive) if n}
            row['ever_crossed_paths'] = (1 << count) - sum(alive)
            require(row['ever_crossed_paths'] == (2 * rows[-2]['ever_crossed_paths'] if count > 1 else 0)
                    + row['first_crossing_paths'], 'absorbed binary paths conserved')
            row.update(status='COMPLETE', current_successes=None)
            report['finite_paths']['completed_prefix'] = count
            report['radius_comparisons'].append(comparison(old['finite_paths']['rows'][count-1]['radius'],
                radius, 'prefix_' + str(count)))
        probability = F(rows[-1]['ever_crossed_paths'], 1 << 128)
        report['finite_paths'].update(crossing_probability=probability, allocated_grid_budget=budget,
            original_crossing_probability=old['finite_paths']['crossing_probability'],
            original_finite_prefix_budget=old['finite_paths']['finite_allocated_budget'],
            two_families_joint_coverage_claimed=False)
        require(0 < probability <= budget == F(13, 280), 'positive exact crossing within grid allocation')

        report['current_case'] = 'same_saved_submission_prefix_and_pending_width'
        arguments = (F(1, 20), 1, 4, 8, 8192, GRID_MAXIMUM)
        radius = call(report, 'grid_radius', arguments)
        verify_grid(arguments, radius)
        boxes = []
        for index, name in ((134, 'pending'), (135, 'resolved')):
            saved = old['calls'][index]
            calibrated, inputs = saved['returned_value'], saved['arguments']
            require(calibrated['submitted_count'] == 8192, 'same saved submitted count')
            sample, deploy = tuple(inputs[-2]), tuple(inputs[-1])
            width = tuple(calibrated['unresolved_width'])
            answer = call(report, 'apply_radius', (2, F(1), F(1), width, sample, deploy, radius))
            require(answer.errors == tuple(min(F(1), radius.normalized_radius+w+b+d)
                    for w, b, d in zip(width, sample, deploy)), 'joint error sum with unchanged pending width')
            boxes.append(answer)
            comparison_row = dict(name=name, physical_prefix=8192, status='BOUND_PENDING',
                pending_count=calibrated['unsettled_count'], unchanged_width=width,
                sampling_bias=sample, deployment_bias=deploy, original_errors=calibrated['errors'],
                grid_errors=answer.errors, original_bound=None, grid_bound=None,
                backup_comparison=None, policy_bound_admitted=False,
                actual_h_slope_verified=False, unknown_costs_settled=False)
            report['direct_bound_comparisons'].append(comparison_row)
            old_bound = direct_bound(calibrated['errors'])
            comparison_row.update(original_bound=old_bound, status='OLD_BOUND_COMPLETE')
            new_bound = direct_bound(answer.errors)
            comparison_row.update(grid_bound=new_bound, status='BOTH_BOUNDS_COMPLETE')
            require(old_bound == old['delay']['pending_bound' if name == 'pending' else 'completed_bound'],
                    'direct baseline NDU formula agrees with saved result')
            comparison_row.update(status='COMPLETE',
                backup_comparison=comparison(old_bound['backup_error'], new_bound['backup_error'], name))
        require(all(a >= b for a, b in zip(boxes[0].errors, boxes[1].errors)),
                'same-prefix settlement only removes uncertainty width')

        report['current_case'] = 'fixed_refusals'
        for slot, value, message in (
                (0, F(0), 'alpha outside (0,1)'),
                (4, 0, 'positive submitted count required'), (1, True, 'epoch bound'),
                (3, 0, 'coordinate count bound'), (5, 21, 'fixed grid index bound'),
                (0, F(1, 1 << 65), 'exponential integer loop bound')):
            invalid = [F(1, 20), 1, 1, 1, 1, GRID_MAXIMUM]
            invalid[slot] = value
            if message == 'exponential integer loop bound':
                invalid[-1] = 1
            call(report, 'grid_radius', tuple(invalid), message)
            if message == 'exponential integer loop bound':
                journal = report['calls'][-1]['journal']
                require(len(journal['completed_grid_points']) == journal['grid_members_completed'] == 1,
                        'complete earlier point survives later refusal')
                prefix = journal['current_integer_prefix']
                require((prefix['index'], prefix['exponent'], prefix['phase']) == (1, 48, 'INTEGER_LOOP')
                        and prefix['left'] > prefix['right'], 'refused integer prefix retained')
        zero = (F(0),) * 8
        for slot, value, message in (
                (3, (F(2),) + zero[1:], 'pending width outside support'),
                (4, (F(-1),) + zero[1:], 'negative sampling conditional-mean bias'),
                (5, (F(-1),) + zero[1:], 'negative deployment conditional-mean bias'),
                (6, replace(radius, normalized_radius=F(0)),
                 'grid object does not match its exact declared construction')):
            invalid = [2, F(1), F(1), zero, zero, zero, radius]
            invalid[slot] = value
            call(report, 'apply_radius', tuple(invalid), message)
        call(report, 'apply_radius', (2, F(0), F(0), zero, zero, zero, radius),
             'positive coordinate family mismatch')
        call(report, 'apply_radius', (2, F(1), F(1), zero,
             zero[:-1] + (F((1 << 256) - 1),), zero, radius_one), 'fraction bit bound')
        journal = report['calls'][-1]['journal']
        require(len(journal['completed_radii']) == len(journal['completed_errors']) == 7,
                'earlier coordinates survive later arithmetic refusal')
        require(journal['current_coordinate']['index'] == 7
                and journal['current_coordinate']['radius'] == 1
                and journal['current_coordinate']['stage'] == 'ERROR_SUM',
                'refused coordinate prefix retained')
        require((report['calls_entered'], report['calls_returned'], report['expected_refusals']) == (149, 137, 12),
                'complete fixed public menu')
        require(len(report['radius_comparisons']) == 134 and len(report['direct_bound_comparisons']) == 2,
                'complete saved-baseline comparison set')
        report.update(status='PASS', current_case=None, encoder_calibrated=False,
                      real_receipts_admitted=False, production_policy_activated=False,
                      real_model_gain_measured=False, all_prefix_general_coverage_empirically_established=False,
                      conclusion='FINITE_FIXED_GRID_ALGEBRA_AND_SAVED_BASELINE_COMPARISON_ONLY')
        return report
    except BaseException as error:
        report['status'] = 'FAILED'
        report['first_error'] = dict(type=type(error).__name__, message=str(error), case=report['current_case'])
        raise
