"""Independently recompute saved fixed32 arithmetic; never import the candidate."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
EXPECTED = (1367172, '1c078c6c734865ef0d6bd73ce256f3055cba4d9949217efc8e5be2b967df5c75')
CHECKS = []


def check(name, ok):
    CHECKS.append(dict(name=name, passed=bool(ok)))
    if not ok:
        raise AssertionError(name)


def exact(value):
    if isinstance(value, list):
        return [exact(x) for x in value]
    if isinstance(value, dict):
        if set(value) == {'numerator_hex', 'denominator_hex'}:
            return F(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))
        return {k: exact(v) for k, v in value.items()}
    return value


def data(name, **fields):
    return dict(dataclass=name, fields=fields)


def grid(values):
    alpha, epoch, keys, positive, count, last = values
    points = []
    for j in range(last + 1):
        mass = alpha / (epoch * (epoch + 1) * keys * positive * (j + 1) * (j + 2))
        q = next(q for q in range(1, 49) if 2 * (F(24, 65) ** q) <= mass)
        points.append(data('GridPoint', index=j, tilt=F(1, 2**j), allocation=mass,
            exponent=q, normalized_bound=F(q * 2**j, count) + F(1, 8 * 2**j)))
    radius, chosen = min((p['fields']['normalized_bound'], j) for j, p in enumerate(points))
    budget = alpha * F(last + 1, epoch * (epoch + 1) * keys * positive * (last + 2))
    child = data('GridRadius', alpha=alpha / positive, epoch=epoch, key_count=keys,
        positive_coordinates=1, count=count, maximum_index=last, normalized_radius=min(F(1), radius),
        selected_index=chosen, allocated_grid_budget=budget, points=points)
    return data('FullGridRadius', alpha=alpha, epoch=epoch, key_count=keys,
        positive_coordinates=positive, count=count, maximum_index=last, one_coordinate_grid=child)


def caps(component, fee):
    return (list(component) + [a * b for i, a in enumerate(component) for b in component[i:]]
            + [a * fee for a in component] + [fee, fee**2])


def applied(values):
    component, total, fee, unresolved, sampling, deployment, radius = values
    upper = caps(component, fee)
    normalized = radius['fields']['one_coordinate_grid']['fields']['normalized_radius']
    radii = [c * normalized for c in upper]
    errors = [min(c, r + w + s + d) for c, r, w, s, d in
              zip(upper, radii, unresolved, sampling, deployment)]
    return data('FullErrorBox', component_gamma=component, total_gamma=total, fee_max=fee,
        upper=upper, errors=errors, radius=radii, unresolved_width=unresolved,
        sampling_bias=sampling, deployment_bias=deployment, confidence_grid=radius)


def bound(values):
    component, total, fee, errors, value_box, beta = values
    n = len(component)
    lower, upper = value_box
    left, right = total * min(lower, F(0)) - fee, total * max(upper, F(0))
    diameter, center = right - left, (left + right) / 2
    magnitude = max(abs(lower), abs(upper))
    # Expand E[(sum a_i z_i - fee - center)^2] in independent symmetric coordinates.
    coefficient = [2 * magnitude * abs(center)] * n
    coefficient += [(1 if i == j else 2) * magnitude**2
                    for i in range(n) for j in range(i, n)]
    coefficient += [2 * magnitude] * n + [2 * abs(center), F(1)]
    second = sum((c * e for c, e in zip(coefficient, errors)), F(0))
    mean = magnitude * sum(errors[:n], F(0)) + errors[-2]
    variance = second + diameter * mean
    return data('DifferenceBound', payoff_lower=left, payoff_upper=right, mean_error=mean,
        centered_second_error=second, variance_error=variance,
        risk_function_error=mean + beta * variance / 2)


raw = Path(sys.argv[1]).read_bytes()
check('whole original RESULT', (len(raw), hashlib.sha256(raw).hexdigest()) == EXPECTED)
result = exact(json.loads(raw))
q = result['qualification']
check('complete scientific result', result['status'] == q['status'] == 'PASS'
      and result['first_error'] is None and not result['secondary_errors']
      and q['first_error'] is None and not q['secondary_errors'])
check('32/13/19', (len(q['calls']), q['calls_entered'], q['calls_returned'], q['expected_refusals'])
      == (32, 32, 13, 19))
check('21/9/89/1/2 references', (len(q['references']), q['reference_entered'], q['reference_returned'],
      q['complete_grid_references'], q['complete_grid_points_checked'],
      q['partial_grid_references'], q['partial_grid_points_checked']) == (21, 21, 21, 9, 89, 1, 2))
check('5 modules and one qualifier', (result['module_imports_entered'], result['module_imports_returned'],
      result['qualifier_entered'], result['qualifier_returned']) == (5, 5, 1, 1))
check('all source before/use/after', result['sources_before'] == result['sources_used'] == result['sources_after']
      and len(result['sources_before']) == 10)
check('original interpreter binding', result['interpreter_before'] == result['interpreter_after']
      == dict(bytes=7477160, sha256='52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'))
by_id = {r['id']: r for r in q['calls']}
for row in q['calls']:
    label = row['id']
    check(label + ' entered', row['invocation_entered'] is True)
    if row['returned']:
        function = {'grid': grid, 'apply': applied, 'bound': bound}[row['kind']]
        check(label + ' independently recomputed whole return',
              row['returned_value'] == function(row['inputs']))
        check(label + ' complete journal', row['expected_error'] is None and row['exception'] is None
              and row['journal']['status'] == 'COMPLETE' and row['journal']['first_error'] is None)
    else:
        check(label + ' exact refusal', row['status'] == 'EXPECTED_REFUSAL'
              and row['returned_value'] is None and row['exception'] ==
              dict(type='ValueError', message=row['expected_error']) == row['journal']['first_error']
              and row['journal']['status'] == 'REFUSED')
for row in q['references']:
    mode, label, values = row['mode'], row['label'], row['inputs']
    check(label + ' complete reference', row['status'] == 'COMPLETE')
    if mode == 'independent_integer_power_grid':
        check(label + ' grid from geometric inequality', row['observed'] == grid(values))
        for point in row['points']:
            j, mass, exponent = point['index'], point['allocation'], point['exponent']
            check(label + ' exact minimum q ' + str(j),
                  2 * F(24, 65)**exponent <= mass < 2 * F(24, 65)**(exponent - 1))
    elif mode == 'coordinate_caps_and_two_biases':
        check(label + ' clipping and both biases', row['observed'] == applied(values))
    elif mode == 'full_symmetric_error_coefficients':
        check(label + ' centered polynomial bound', row['observed'] == bound(values))
    elif mode == 'deterministic_two_action_identity':
        error = values[0]
        check(label + ' exact two-error selection', row['true_values'] == [-1-error, -1+error]
              and row['anchor_values'] == [-1, -1] and row['selected'] == 0
              and row['gap'] == 2 * error and error == F(351, 2048))
    elif mode == 'q48_completed_and_refused_integer_powers':
        alpha = values[0]
        m0, m1 = alpha / 216, alpha / 648
        check(label + ' separate completed and refused points',
              2 * F(24, 65)**48 <= m0 < 2 * F(24, 65)**47
              and 2 * F(24, 65)**48 > m1)
    else:
        raise AssertionError('unknown independent reference mode: ' + mode)
equality_count = condition_count = 0
for assertion in q['checks']:
    label, evidence = assertion['label'], assertion['evidence']
    check('recorded passed ' + label, assertion['passed'] is True)
    if isinstance(evidence, dict) and set(evidence) == {'actual', 'expected'}:
        ok = evidence['actual'] == evidence['expected']
        equality_count += 1
    elif label.endswith('.return_expected'):
        ok = by_id[label.split('.')[0]]['expected_error'] is None
        condition_count += 1
    elif '.q_type.' in label:
        exponent = evidence['observed']['fields']['exponent']
        ok = type(exponent) is int and 1 <= exponent <= 48
        condition_count += 1
    elif '.witness.' in label:
        ok = evidence['left'] <= evidence['right']
        condition_count += 1
    elif '.minimal.' in label:
        ok = evidence['previous_left'] > evidence['previous_right']
        condition_count += 1
    elif label == 'N04.reference.first_minimal':
        ok = evidence['left'] <= evidence['right'] and evidence['previous_left'] > evidence['previous_right']
        condition_count += 1
    elif label == 'N04.reference.second_unfinished':
        ok = evidence['left'] > evidence['right']
        condition_count += 1
    elif label == 'selection.common_box':
        ok = all(F(-5) <= v <= 0 for v in evidence['true_values'])
        condition_count += 1
    elif label == 'selection.one_error_insufficient':
        ok = evidence['gap'] > evidence['valid_uniform_error']
        condition_count += 1
    else:
        raise AssertionError('unrecognized recorded assertion: ' + label)
    check('independent predicate ' + label, ok)
work = []
def visit(value, path):
    if isinstance(value, dict):
        if 'checked_operations' in value and 'mode' in value:
            work.append(dict(path=path, status=value['status'], mode=value['mode'],
                             checked_operations=value['checked_operations']))
        for key, item in value.items():
            visit(item, path + '.' + key)
    elif isinstance(value, list):
        for i, item in enumerate(value):
            visit(item, path + '.' + str(i))
for row in q['calls']:
    visit(row['journal'], row['id'] + '.journal')
check('all48 original work journals', sorted(work, key=lambda r: r['path']) ==
      sorted(q['recorded_work_journals'], key=lambda r: r['path']) and len(work) == 48)
check('2846 operations and28/20 statuses', sum(r['checked_operations'] for r in work) == 2846
      and sum(r['status'] == 'COMPLETE' for r in work) == 28
      and sum(r['status'] == 'REFUSED' for r in work) == 20)
for key in ('h_calls', 'model_calls', 'provider_calls', 'hia_calls', 'old_qualification_replays',
            'candidate_isqrt_calls', 'reference_isqrt_calls'):
    check('zero ' + key, q[key] == 0)
for key in ('actual_statistical_event_admitted', 'physical_generator_admitted', 'real_costs_settled', 'policy_activation'):
    check('scope ' + key, q[key] is False)
summary = dict(schema='hepta.full54.root-independent-math.v1', status='PASS',
    original_result_pin=dict(bytes=EXPECTED[0], sha256=EXPECTED[1]), check_count=len(CHECKS), checks=CHECKS,
    recomputed_public_returns=13, original_exact_refusals=19, original_assertions=len(q['checks']),
    equality_assertions=equality_count, condition_assertions=condition_count, independent_references=21,
    P01_radius='5/512', P03_NDU_error='351/2048', selection_two_error_gap='351/1024',
    candidate_imports=0, candidate_calls=0, native_calls=0,
    scope='Recomputed saved conditional arithmetic and prefixes only; no actual statistical event or model-quality admission.')
output = (json.dumps(summary, sort_keys=True, separators=(',', ':')) + '\n').encode()
if len(output) > 2 << 20:
    raise ValueError('complete root report exceeds 2 MiB')
destination = Path(sys.argv[2])
with destination.open('xb') as stream:
    if stream.write(output) != len(output):
        raise OSError('short root report write')
    stream.flush()
    os.fsync(stream.fileno())
if destination.read_bytes() != output:
    raise ValueError('complete root report readback differs')
print(json.dumps(dict(status=summary['status'], checks=summary['check_count'],
    original_assertions=summary['original_assertions'], equality_assertions=equality_count,
    condition_assertions=condition_count, recomputed_public_returns=13, references=21,
    complete_report=dict(bytes=len(output), sha256=hashlib.sha256(output).hexdigest()),
    path=str(destination), candidate_calls=0, native_calls=0), sort_keys=True))
