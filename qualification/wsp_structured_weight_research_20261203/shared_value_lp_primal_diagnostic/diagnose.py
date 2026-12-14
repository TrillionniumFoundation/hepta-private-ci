"""Exact read-only diagnostic of one already returned LP primal vector.

No LP/optimizer, new point, candidate, neural/RN replay or DP solve. The admitted
B row reconstructor is reused explicitly; this is not an independent rewrite
of its mathematics. Every observed point violation is retained, never fitted.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import types

THRESHOLD = F(1, 1 << 20)
EXPECTED_B_RESULT = 'b2ff8f983a4599a45188a33768f60ed69f2f9ae8e988e03ca20fec72a33dcff0'
EXPECTED_PRIMAL = '9552f6a01a8da3e5a427590eb8b518d8d8a8454bf6876dde464a70082d807311'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def packed(value):
    return {'numerator_hex': format(value.numerator, 'x'), 'denominator_hex': format(value.denominator, 'x')}


def unpacked(value):
    need(type(value) is dict and set(value) == {'numerator_hex', 'denominator_hex'}, 'exact rational schema')
    answer = F(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))
    need(packed(answer) == value, 'canonical reduced rational')
    return answer


def read(spec):
    need(type(spec) is dict and set(spec) == {'path', 'bytes', 'sha256'}, 'whole input identity')
    raw = Path(spec['path']).read_bytes()
    need(len(raw) == spec['bytes'] and sha(raw) == spec['sha256'], 'same complete bytes: ' + spec['path'])
    return raw


def save(path, value, compressed=False):
    raw = canonical(value) + b'\n'
    if compressed:
        raw = gzip.compress(raw, mtime=0)
    with Path(path).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def module(name, spec):
    value = types.ModuleType(name)
    value.__file__ = spec['path']
    sys.modules[name] = value
    exec(compile(read(spec), value.__file__, 'exec'), value.__dict__)
    return value


class Budget:
    def __init__(self):
        self.wall = time.monotonic()
        self.cpu = time.process_time()

    def spent(self):
        usage = resource.getrusage(resource.RUSAGE_SELF)
        return {'whole_child_CPU_seconds_so_far': usage.ru_utime+usage.ru_stime,
                'phase_CPU_seconds': time.process_time()-self.cpu,
                'phase_wall_seconds': time.monotonic()-self.wall, 'maxrss_KiB': usage.ru_maxrss}

    def check(self):
        value = self.spent()
        need(value['whole_child_CPU_seconds_so_far'] < 28 and value['phase_wall_seconds'] < 43,
             'fixed diagnostic budget reserve reached; retain prefix, no continuation')
        need(value['maxrss_KiB'] < 1500000, 'fixed periodic resident-memory cap')


def expr_value(expression, point):
    return expression[0] + sum((coefficient*point[j] for j, coefficient in expression[1].items()), F())


def blank_residual_summary():
    return {'count': 0, 'negative': 0, 'zero': 0, 'positive': 0,
            'max_abs': F(), 'most_negative': F(), 'most_positive': F(), 'abs_sum': F()}


def add_residual(summary, value):
    summary['count'] += 1
    summary['negative' if value < 0 else 'positive' if value > 0 else 'zero'] += 1
    summary['max_abs'] = max(summary['max_abs'], abs(value))
    summary['most_negative'] = min(summary['most_negative'], value)
    summary['most_positive'] = max(summary['most_positive'], value)
    summary['abs_sum'] += abs(value)


def serial_summary(summary):
    return {key: packed(value) if isinstance(value, F) else value for key, value in summary.items()}


def bind_and_reconstruct(p, work, budget):
    bp = json.loads(read(p['B_protocol']))
    br = json.loads(read(p['B_result']))
    bc = json.loads(read(p['B_cost']))
    proposal = json.loads(read(p['B_proposal']))
    need(p['B_result']['sha256'] == EXPECTED_B_RESULT and
         br['status'] == 'COMPLETE_ONE_LP_EXACT_SUPPORT_ANALYSIS' and
         br['protocol_sha256'] == p['B_protocol']['sha256'] and br['source'] == p['B_source'] == bp['source'],
         'one exact completed B algorithm, not another primal or method')
    need(bp['review_status'] == 'APPROVED_FIXED_METHOD' and
         bc['status'] == 'COMPLETE_WITHIN_BUDGET' and bc['child_result'] == p['B_result'] and
         bc['protocol_sha256'] == p['B_protocol']['sha256'] and bc['source'] == p['B_source'] and
         bc['complete_evidence_files_present_and_match'] is True and bc['evidence_files_checked'] == 14,
         'complete original B owner receipt with all declared artifact bindings')
    need(br['proposal'] == p['B_proposal'] and br['system']['exact_recipe_file'] == p['B_exact_recipes'] and
         proposal['arrays']['primal'] == {'shape': [8635], 'all_finite': True, 'file': p['B_primal']} and
         p['B_primal']['sha256'] == EXPECTED_PRIMAL and br['work']['LP_calls'] == 1,
         'fixed retained solver point and recipe map')
    need(br['variables_excluding_elastic'] == 8634 and br['original_rows'] == 24891 and
         br['numerical_elastic_objective'] == proposal['objective'] == 0 and br['strict_original_ball_goal_exclusion'] is False,
         'same previously declared incomplete mathematical conclusion')
    primal_raw = read(p['B_primal'])
    need(len(primal_raw) == 8635*8, 'complete original F64 primal payload')
    numeric = struct.unpack('<8635d', primal_raw)
    need(all(math.isfinite(x) for x in numeric), 'all stored point words finite before exact interpretation')
    point = [F.from_float(x) for x in numeric]
    words = [f'{struct.unpack_from("<Q", primal_raw, 8*j)[0]:016x}' for j in range(8635)]
    stored = json.loads(gzip.decompress(read(p['B_exact_recipes'])))
    need(stored['source'] == p['B_source'] and stored['protocol_sha256'] == p['B_protocol']['sha256'] and
         stored['numeric_elastic_slack_not_an_exact_system_variable'] is True and
         stored['all_multi_action_alternatives_retained'] is True,
         'same exact original rows, no elastic slack injected into diagnosis')
    method = module('stored_primal_original_B_method', p['B_source'])
    # Reuse only exact admission and coefficient reconstruction. Never call
    # B.main, System.build/emit, persist_system, run_lp or exact_certificate.
    worlds, q0, radius, geometry, prior_rows, base = method.admit(bp, work, budget)
    system = method.System(worlds, q0, radius, geometry, work, budget)
    variables = [{**v, 'lower': packed(v['lower']), 'upper': packed(v['upper'])} for v in system.variables]
    need(stored['variables'] == variables and len(variables) == 8634 and
         unpacked(stored['original_radius_squared']) == radius and
         unpacked(stored['coordinate_cube_radius_upper']) == system.rhat and
         unpacked(stored['L1_radius_upper']) == system.l1hat and stored['sqrt_upward_power'] == 40,
         'all original variable identities, finite boxes and original sphere')
    need(len(stored['rows']) == 24891, 'all exact row recipes retained')
    work['one_saved_primal_vector_read'] = 1
    return method, system, stored, point, words, prior_rows


def boxes_and_sphere(system, point, words, work, budget):
    radius = system.radius
    norm2 = sum((value*value for value in point[:147]), F())
    gap = norm2-radius
    box_rows, kinds = [], {}
    max_violation, violations = F(), 0
    for j, v in enumerate(system.variables):
        if j % 256 == 0:
            budget.check()
        lo_slack, hi_slack = point[j]-v['lower'], v['upper']-point[j]
        violation = max(F(), -lo_slack, -hi_slack)
        summary = kinds.setdefault(v['kind'], {'count': 0, 'outside': 0, 'max_violation': F()})
        summary['count'] += 1
        summary['outside'] += violation > 0
        summary['max_violation'] = max(summary['max_violation'], violation)
        violations += violation > 0
        max_violation = max(max_violation, violation)
        box_rows.append({'variable': j, 'word': words[j], 'lower_slack': packed(lo_slack),
                         'upper_slack': packed(hi_slack), 'inside': violation == 0})
    work['all_original_variable_boxes_checked'] = 8634
    work['original_delta_norm_squared_checks'] = 1
    summary = {'delta_squared': packed(norm2), 'original_R0_squared': packed(radius),
               'delta_squared_minus_R0_squared': packed(gap), 'delta_squared_over_R0_squared': packed(norm2/radius),
               'inside_original_ball': gap <= 0, 'ball_relation': 'outside' if gap > 0 else 'boundary' if gap == 0 else 'inside',
               'box_violations': violations, 'max_box_violation': packed(max_violation),
               'boxes_by_kind': {kind: serial_summary(value) for kind, value in kinds.items()},
               'epsilon_word': words[-1], 'epsilon_exact': packed(point[-1]),
               'epsilon_is_zero': point[-1] == 0, 'epsilon_excluded_from_all_original_rows': True}
    return summary, box_rows


def selectors_and_products(system, point, words, work, budget):
    selector_rows, product_rows, nonlinear_rows = [], [], []
    choices = {'selectors': 0, 'exact_zero': 0, 'exact_one': 0, 'neither_zero_nor_one': 0,
               'outside_unit_interval': 0, 'interior_by_fixed_2powminus20': 0, 'maximum_distance_to_endpoint': F()}
    sums, products = blank_residual_summary(), blank_residual_summary()
    aggregate, nonlinear = blank_residual_summary(), blank_residual_summary()
    product_by_world = {}
    for wi, w in enumerate(system.worlds):
        for state, actions in enumerate(w['choices']):
            if state % 128 == 0:
                budget.check()
            if len(actions) == 1:
                continue
            zsum = F()
            sum_y, sum_zu, sum_product_residual = F(), F(), F()
            state_selectors = []
            for action in actions:
                key = wi, state, action
                index = system.zmap[key]
                z = point[index]
                zsum += z
                choices['selectors'] += 1
                choices['exact_zero'] += z == 0
                choices['exact_one'] += z == 1
                choices['neither_zero_nor_one'] += z not in (0, 1)
                choices['outside_unit_interval'] += not (0 <= z <= 1)
                choices['interior_by_fixed_2powminus20'] += THRESHOLD <= z <= 1-THRESHOLD
                choices['maximum_distance_to_endpoint'] = max(choices['maximum_distance_to_endpoint'], min(abs(z), abs(z-1)))
                state_selectors.append({'action': action, 'variable': index, 'word': words[index],
                                        'exact_zero_or_one': z in (0, 1),
                                        'fixed_threshold_interior': THRESHOLD <= z <= 1-THRESHOLD})
                u, lo, hi = system.umap[key]
                value = expr_value(u, point)
                y = expr_value(system.product_expression(wi, state, action), point)
                residual = y-z*value
                sum_y += y
                sum_zu += z*value
                sum_product_residual += residual
                if key in system.ymap:
                    add_residual(products, residual)
                    add_residual(product_by_world.setdefault(w['id'], blank_residual_summary()), residual)
                    product_rows.append({'world': w['id'], 'state': state, 'action': action,
                                         'selector_variable': index, 'product_variable': system.ymap[key],
                                         'u_exact_at_saved_point': packed(value), 'true_z_times_u': packed(z*value),
                                         'saved_y_minus_true_z_u': packed(residual),
                                         'u_inside_declared_box': lo <= value <= hi})
                else:
                    need(residual == 0, 'eliminated constant product must remain exactly z*u')
                    work['constant_eliminated_products_checked'] += 1
            sum_residual = zsum-1
            add_residual(sums, sum_residual)
            selector_rows.append({'world': w['id'], 'state': state, 'selectors': state_selectors,
                                  'sum_z_minus_one': packed(sum_residual)})
            v = expr_value(system.value_expression(wi, state), point)
            r_aggregate, r_nonlinear = v-sum_y, v-sum_zu
            need(r_nonlinear == r_aggregate+sum_product_residual, 'exact algebraic decomposition, no policy DP')
            add_residual(aggregate, r_aggregate)
            add_residual(nonlinear, r_nonlinear)
            nonlinear_rows.append({'world': w['id'], 'state': state,
                                   'stored_aggregate_value_residual': packed(r_aggregate),
                                   'sum_product_gaps': packed(sum_product_residual),
                                   'true_fractional_Bellman_residual': packed(r_nonlinear)})
    need(choices['selectors'] == 4882 and sums['count'] == 2130 and products['count'] == 1169 and
         work['constant_eliminated_products_checked'] == 3713, 'all fixed original selector/product rows, not a chosen sample')
    work['selector_words_diagnosed'] = 4882
    work['selector_sum_equations_checked'] = 2130
    work['true_nonconstant_product_residuals_checked'] = 1169
    work['fractional_Bellman_residual_decompositions_checked'] = 2130
    summary = {'selector_classification': serial_summary(choices), 'selector_sum_residual': serial_summary(sums),
               'product_residual_y_minus_z_u': serial_summary(products),
               'product_residual_by_world': {w: serial_summary(x) for w, x in product_by_world.items()},
               'aggregate_value_equality_residual': serial_summary(aggregate),
               'true_fractional_Bellman_residual': serial_summary(nonlinear),
               'fixed_descriptive_threshold': packed(THRESHOLD),
               'threshold_is_not_a_feasibility_tolerance_or_action_rounding_rule': True}
    return summary, selector_rows, product_rows, nonlinear_rows


def all_recipes(system):
    for wi, w in enumerate(system.worlds):
        for state, actions in enumerate(w['choices']):
            if len(actions) == 1:
                for sign in (1, -1):
                    yield {'kind': 'singleton_value', 'world': wi, 'state': state, 'action': actions[0], 'sign': sign}, True
            else:
                for sign in (1, -1):
                    yield {'kind': 'selector', 'world': wi, 'state': state, 'sign': sign}, True
                for action in actions:
                    if (wi, state, action) in system.ymap:
                        for facet in range(4):
                            yield {'kind': 'McCormick', 'world': wi, 'state': state, 'action': action, 'facet': facet}, False
                for sign in (1, -1):
                    yield {'kind': 'aggregate_value', 'world': wi, 'state': state, 'sign': sign}, True
            for action in actions:
                for competitor in w['covers'][state]:
                    if competitor != action:
                        yield {'kind': 'score', 'world': wi, 'state': state, 'action': action, 'competitor': competitor}, False
    for coordinate in range(147):
        for delta_sign in (-1, 1):
            yield {'kind': 'l1_abs', 'coordinate': coordinate, 'delta_sign': delta_sign}, False
    yield {'kind': 'l1_sum'}, False


def original_rows(method, system, stored, point, prior_rows, work, budget):
    rows, histogram, summaries = [], Counter(), {}
    normalized_summary = blank_residual_summary()
    singleton_records, singleton_indices = [], []
    matrix = hashlib.sha256()
    total = blank_residual_summary()
    beyond_threshold = 0
    skipped = 0
    for recipe, equality in all_recipes(system):
        if (len(rows)+skipped) % 128 == 0:
            budget.check()
        co, rhs = system.exact_row(recipe)
        if not co:
            need(rhs <= 0 and (not equality or rhs == 0), 'exact constant tautology only')
            skipped += 1
            continue
        index = len(rows)
        need(index < len(stored['rows']), 'no extra generated original row')
        expected = {'recipe': recipe, 'rhs': packed(rhs), 'normalization_power': method.normalization_power(co, rhs),
                    'exact_nonzero_coefficients': len(co)}
        need(expected == stored['rows'][index], 'complete original row order, exact RHS and scale mapping')
        residual = sum((value*point[j] for j, value in co.items()), F())-rhs
        normalized = residual*F(1, 1 << expected['normalization_power'])
        add_residual(total, residual)
        add_residual(normalized_summary, normalized)
        add_residual(summaries.setdefault(recipe['kind'], blank_residual_summary()), residual)
        beyond_threshold += normalized < -THRESHOLD
        histogram[recipe['kind']] += 1
        rows.append({'row': index, 'slack_Ax_minus_d': packed(residual), 'normalized_slack': packed(normalized),
                     'satisfies_exact_original_inequality': residual >= 0})
        work['original_exact_row_residuals_checked'] += 1
        work['original_row_nonzero_products_evaluated'] += len(co)
        if recipe['kind'] == 'score':
            wi, state, action, competitor = (recipe[k] for k in ('world', 'state', 'action', 'competitor'))
            w = system.worlds[wi]
            if len(w['choices'][state]) == 1:
                record = {'world_index': wi, 'world': w['id'], 'state': state, 'preferred': action,
                          'competitor': competitor, 'rhs': packed(rhs),
                          'h_row_sha256': sha(w['hraw'][392*state:392*(state+1)])}
                singleton_records.append(record)
                singleton_indices.append(index)
                matrix.update(struct.pack('<147d', *(float(co.get(j, F())) for j in range(147))))
    need(len(rows) == 24891 and skipped == 12780 and work['original_row_nonzero_products_evaluated'] == 723758,
         'every original row and constant elimination present')
    need(singleton_records == prior_rows['rows'] and singleton_indices == stored['singleton_score_row_indices'] and
         matrix.hexdigest() == prior_rows['matrix_f64le_sha256'], 'unchanged original2730 exact singleton score subsystem')
    work['constant_original_rows_verified_not_readded'] = skipped
    summary = {'all_original_rows': serial_summary(total), 'all_normalized_rows': serial_summary(normalized_summary),
               'by_kind': {kind: serial_summary(value) for kind, value in summaries.items()},
               'row_histogram': dict(histogram), 'normalized_violations_strictly_exceeding_fixed_2powminus20': beyond_threshold,
               'all_rows_exactly_satisfied_by_saved_point': total['negative'] == 0,
               'comparison_is_exact_no_numeric_feasibility_tolerance': True}
    return summary, rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, 'complete frozen diagnostic protocol')
    p = json.loads(raw)
    need(p['review_status'] == 'APPROVED_FIXED_METHOD' and p['budget'] == {'cpu_seconds': 30, 'wall_seconds': 45}, 'one reviewed bounded read-only diagnostic')
    need(read(p['source']) == Path(__file__).read_bytes() and p['descriptive_threshold'] == packed(THRESHOLD), 'exact source and fixed descriptive threshold')
    out = Path(p['output'])
    out.mkdir(parents=True, exist_ok=False)
    work, budget = Counter(), Budget()
    work.update({k: 0 for k in ('LP_calls', 'new_model_forwards', 'new_RN_replays', 'new_hidden_forwards',
                               'new_policy_DP', 'new_upper_DP', 'new_parameter_candidates', 'neural_backward',
                               'neural_optimizer_steps', 'new_worlds', 'new_branch_nodes')})
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('fixed43second diagnostic guard')))
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(TimeoutError('fixed29second diagnostic CPU guard')))
    signal.setitimer(signal.ITIMER_REAL, 43)
    resource.setrlimit(resource.RLIMIT_CPU, (29, 30))
    try:
        save(out/'CLAIM.json', {'source': p['source'], 'protocol_sha256': args.protocol_sha256,
             'fixed_original_primal': p['B_primal'], 'no_optimizer_or_parameter_edit': True,
             'no_adjusted_goal_or_fresh_worlds': True})
        method, system, stored, point, words, prior_rows = bind_and_reconstruct(p, work, budget)
        box_summary, box_rows = boxes_and_sphere(system, point, words, work, budget)
        box_pin = save(out/'BOX_RESIDUALS_PRIVATE.json.gz', {'rows': box_rows}, compressed=True)
        product_summary, selectors, products, nonlinear = selectors_and_products(system, point, words, work, budget)
        selector_pin = save(out/'SELECTORS_PRIVATE.json.gz', {'rows': selectors}, compressed=True)
        product_pin = save(out/'PRODUCT_RESIDUALS_PRIVATE.json.gz', {'rows': products}, compressed=True)
        nonlinear_pin = save(out/'FRACTIONAL_BELLMAN_PRIVATE.json.gz', {'rows': nonlinear}, compressed=True)
        row_summary, rows = original_rows(method, system, stored, point, prior_rows, work, budget)
        row_pin = save(out/'ORIGINAL_EXACT_ROW_RESIDUALS_PRIVATE.json.gz', {'rows': rows}, compressed=True)
        budget.check()
        result = {'status': 'COMPLETE_EXACT_STORED_PRIMAL_DIAGNOSTIC_NO_MODEL_CLAIM', 'source': p['source'],
                  'protocol_sha256': args.protocol_sha256, 'B_result': p['B_result'], 'point': p['B_primal'],
                  'sphere_and_boxes': box_summary, 'selectors_and_products': product_summary, 'original_rows': row_summary,
                  'private_evidence': {'boxes': box_pin, 'selectors': selector_pin, 'products': product_pin,
                                       'fractional_Bellman': nonlinear_pin, 'all_original_rows': row_pin},
                  'point_diagnostics_are_not_global_infeasibility_or_model_quality': True,
                  'reuses_qualified_B_exact_row_reconstructor_not_an_independent_reimplementation': True,
                  'no_true_RN_policy_value_or_deployment_claim': True, 'all_original16_seen_dev': True,
                  'work': dict(work), 'phase_cost_before_final_write': budget.spent(),
                  'interpretation': ['A point outside the original ball does not exclude all possible points inside it.',
                                     'Fractional selectors or y!=z*u show a gap at this saved point, not global impossibility.',
                                     'Multiple simultaneous gaps cannot be ranked as causal without a separately frozen ablation.',
                                     'Exact negative original rows invalidate exact feasibility of this particular float point even if solver tolerance accepted it.',
                                     'Even exact satisfaction of necessary OUTER would require separate stored-weight/RN/quality validation; none is run here.']}
        save(out/'RESULT.json', result)
        budget.check()
        print(json.dumps({'status': result['status'], 'inside_original_ball': box_summary['inside_original_ball'],
                          'box_violations': box_summary['box_violations'],
                          'fractional_selector_words': product_summary['selector_classification']['neither_zero_nor_one'],
                          'product_residual_nonzero': product_summary['product_residual_y_minus_z_u']['negative']+product_summary['product_residual_y_minus_z_u']['positive'],
                          'negative_original_rows': row_summary['all_original_rows']['negative'], 'work': dict(work)}), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'FAILURE.json', {'type': type(error).__name__, 'message': str(error), 'work': dict(work),
                                 'no_retry_or_point_repair': True})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'COMPLETE_COST.json', {**budget.spent(), 'source': p['source'],
             'protocol_sha256': args.protocol_sha256, 'work': dict(work)})


if __name__ == '__main__':
    main()
