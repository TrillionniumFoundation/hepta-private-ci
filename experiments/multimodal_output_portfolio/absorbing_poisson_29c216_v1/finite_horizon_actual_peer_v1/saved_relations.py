"""Relations among retained returns only. Never evaluate a numerical primitive."""
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction as F
from inert_saved import SavedInterval, referenced_pins

I = (F(-1, 4), F(1))
J = (F(-13, 16), F(1))
STEP = F(1, 16)
T = F(1, 4)
ULP = F(1, 1 << 192)


def displayed(q):
    with localcontext() as context:
        context.prec = 20
        return str(Decimal(q.numerator) / Decimal(q.denominator))


def exact_display(q):
    if type(q) is F:
        return {'fraction': str(q), 'display_decimal_approximation': displayed(q)}
    return [exact_display(x) for x in q]


def audit(records, index, calls, body, fixed, checks):
    n = checks.need
    by_seq = {r['sequence']: r for r in records}
    call_for_return = {c['return']['sequence']: c for c in calls}
    used_points, used_grid = set(), set()

    def record(pin, role=None):
        sequence = pin['sequence']
        n(type(sequence) is int and 1 <= sequence <= len(index), 'references', 'sequence range')
        n(pin == index[sequence - 1], 'references', 'complete retained pin')
        rec = by_seq[sequence]
        if role is not None:
            n(rec['role'] == role, 'references', 'expected role ' + role)
        return rec

    def value(pin, role=None):
        return record(pin, role)['value']

    def request(pin, role=None):
        rec = record(pin, role)
        n(rec['event'] == 'return' and pin['sequence'] in call_for_return,
          'references', 'named return has paired request')
        return value(call_for_return[pin['sequence']]['request'], role)

    for rec in records:
        for pin in referenced_pins(rec['value']):
            record(pin)
            n(pin['sequence'] < rec['sequence'], 'references', 'reference acknowledges an earlier complete record')
    for pin in referenced_pins(body):
        record(pin)

    risks = Counter()
    for c in calls:
        role = c['role']
        req, ret = value(c['request']), value(c['return'])
        if role == 'risk':
            risks[ret['branch']] += 1
            n(req['energy'] == ret['energy'] and req['scale'] == ret['scale']
              and ret['bits'] == 192 and c['risk_branch'] == ret['branch'],
              'backend_links', 'risk request/full return identity')
            n(type(ret['g']) is SavedInterval and type(ret['gp']) is SavedInterval,
              'backend_links', 'risk retained interval types')
            if ret['branch'] == 'positive_energy':
                n(ret['sqrt'] == value(ret['sqrt_return'], 'sqrt')
                  and request(ret['sqrt_return']) == {'s': ret['energy'], 'bits': 192},
                  'backend_links', 'risk complete sqrt identity')
                n(len(ret['exp_endpoints']) == 2, 'backend_links', 'both original exp endpoints')
                for e in ret['exp_endpoints']:
                    n(e['returned'] == value(e['receipt'], 'exp')
                      and request(e['receipt']) == {'x': e['argument']},
                      'backend_links', 'risk complete exp identity')
                n(ret['sqrt']['squared_endpoints'][0] <= ret['energy']
                  <= ret['sqrt']['squared_endpoints'][1], 'backend_links', 'saved squared endpoints enclose request')
            else:
                n(ret['branch'] in ('analytic_zero_energy', 'analytic_zero_scale')
                  and ret['sqrt'] is None and ret['exp_endpoints'] == (),
                  'backend_links', 'analytic branch has no hidden sqrt/exp')
        elif role == 'sqrt':
            n(ret['s'] == req['s'] and ret['bits'] == req['bits'] == 192
              and ret['squared_endpoints'][0] <= ret['s'] <= ret['squared_endpoints'][1],
              'backend_links', 'saved sqrt endpoints only; no square-root evaluation')
        elif role == 'exp':
            n(type(ret) is SavedInterval and ret.lo > 0,
              'backend_links', 'saved positive exp interval only; no exponential evaluation')
        elif role == 'original_qp':
            n(ret['kkt']['passed'] is True and ret['activation_fee'] == 0
              and req['source_function'] == 'allocator.solve',
              'backend_links', 'full original QP state; not a new QP solve')

    def point(pin, contract, contract_pin, common):
        p = value(pin, 'complete_point_oracle')
        used_points.add(pin['sequence'])
        moment = value(p['moments_return'], 'finite_moments')
        model = value(p['representative_model_return'], 'representative_model')
        solved = value(p['complete_local_solver_return'], 'local_global_solve')
        rounded = value(p['rounded_objective_return'], 'round_local_bounds')
        raw_h = value(p['original_h_return'], 'compose_h_from_solver')
        bounded_h = value(p['intersected_h_return'], 'intersect_h_range')
        n(moment['u'] == model['u_anchor'] == solved['local_certificate_at'] == p['at'] == raw_h['at'],
          'point_oracle', 'same exact oracle point across all six returns')
        n(model['admitted'] and all(model['gates'].values())
          and model['contract_return'] == contract_pin and model['moments_return'] == p['moments_return'],
          'point_oracle', 'representative/contract binding')
        n(moment['a'] == model['exact_a'] and moment['v'] == model['exact_v_noncentral']
          and moment['external_common_fee'] == common,
          'point_oracle', 'exact saved moments and fee are carried unchanged')
        n(request(p['complete_local_solver_return'])['model_return'] == p['representative_model_return']
          and request(p['complete_local_solver_return'])['complete_nominal_problem'] == model['nominal']
          == solved['nominal_problem'], 'point_oracle', 'whole original solver input')
        n(solved['recommended_rates'] == rounded['recommended_rates'] == p['rates']
          and p['same_witness_at_all_layers'] is True,
          'same_witness', 'one saved recommended witness at every oracle layer')
        n(rounded['solve_return'] == p['complete_local_solver_return']
          and rounded['raw_objective_bounds'] == solved['exact_jump_control_optimum_bounds']
          and rounded['raw_feasible_lower'] == solved['recommended_exact_control_lower']
          and rounded['raw_gap_upper'] == solved['recommended_exact_control_gap_upper'],
          'point_oracle', 'rounded return binds full original bounds')
        raw, rounded_bounds = rounded['raw_objective_bounds'], rounded['objective_bounds']
        n(0 <= rounded_bounds[0] <= raw[0] <= raw[1] <= rounded_bounds[1]
          and 0 <= rounded['feasible_objective_lower'] <= rounded['raw_feasible_lower']
          and raw[0] - rounded_bounds[0] < ULP and rounded_bounds[1] - raw[1] < ULP,
          'saved_enclosures', 'outward local endpoints')
        n(rounded['endpoint_expansion'] == (raw[0] - rounded_bounds[0], rounded_bounds[1] - raw[1])
          and rounded['feasible_lower_loss'] == rounded['raw_feasible_lower'] - rounded['feasible_objective_lower']
          and 0 <= rounded['feasible_lower_loss'] < ULP,
          'saved_enclosures', 'saved local rounding differences')
        n(raw_h['J_bounds'] == rounded_bounds and raw_h['feasible_J_lower'] == rounded['feasible_objective_lower']
          and raw_h['common_fee_deducted_here'] is False,
          'fees', 'no common fee inside local driver')
        n(raw_h['H_bounds'] == tuple(x - moment['dissipation'] for x in rounded_bounds)
          and raw_h['chosen_h_lower'] == rounded['feasible_objective_lower'] - moment['dissipation'],
          'point_oracle', 'only saved dissipation is subtracted from saved J')
        n(p['raw_selected_policy_gap_upper'] == solved['recommended_exact_control_gap_upper']
          and p['selected_policy_gap_upper'] == raw_h['chosen_policy_gap_upper']
          == rounded['rounded_gap_upper'] == rounded_bounds[1] - rounded['feasible_objective_lower']
          and p['selected_policy_gap_upper'] >= p['raw_selected_policy_gap_upper'] >= 0,
          'same_witness', 'gap belongs to same selected witness')
        n(p['H'] == bounded_h and bounded_h['original_composed_h_return'] == p['original_h_return']
          and bounded_h['original_H_bounds'] == raw_h['H_bounds']
          and bounded_h['H_bounds'] == (max(-contract['optimal']['M_H'], raw_h['H_bounds'][0]),
                                      min(contract['optimal']['M_H'], raw_h['H_bounds'][1])),
          'saved_enclosures', 'explicit saved analytic H intersection')
        n(solved['uniform_input_representation_error'] == p['raw_model_representation_error']
          == model['uniform_Hamiltonian_error'] and len(solved['grid']) == len(solved['grid_rows']) == p['grid_nodes'],
          'point_oracle', 'representation error and complete energy grid')
        solver_call = call_for_return[p['complete_local_solver_return']['sequence']]
        retained_grid = [r for r in records[solver_call['request']['sequence']:p['complete_local_solver_return']['sequence'] - 1]
                         if r['event'] == 'intermediate_return' and r['role'] == 'complete_energy_node']
        n(tuple(r['value'] for r in retained_grid) == solved['grid_rows']
          and len(retained_grid) in (1, 33), 'backend_links', 'every saved energy-node value matches full solver')
        for q, node, rec in zip(solved['grid'], solved['grid_rows'], retained_grid):
            used_grid.add(rec['sequence'])
            qp = value(node['qp_return'], 'original_qp')
            rq = value(node['grid_risk_return'], 'risk')
            rc = value(node['candidate_risk_return'], 'risk')
            n(node['anchor'] == q == rq['energy']
              and node['grid_risk_g'] == rq['g'] and node['grid_risk_gp'] == rq['gp']
              and node['candidate_g'] == rc['g'] and node['candidate_energy'] == rc['energy'],
              'backend_links', 'energy-node references both complete risk returns')
            n(node['rates'] == qp['continuous_rates'] and node['dual_multiplier'] == qp['resource_shadow_price']
              and node['dual_upper'] == qp['continuous_gross_value']
              and request(node['qp_return'])['fields']['marginal'] == node['shifted_marginal'],
              'backend_links', 'energy-node references complete original QP witness/dual')
            n(node['candidate_nominal_bounds'] == (node['candidate_quadratic'] + rc['g'].lo,
                                                  node['candidate_quadratic'] + rc['g'].hi),
              'backend_links', 'saved candidate components compose by addition')
        n(all(0 <= x <= 1 for x in p['rates']) and sum(p['rates'], F()) <= 1
          and p['resource_usage'] == solved['resource_usage'], 'same_witness', 'saved feasible rate witness')
        return p

    n(body['cases'] == 2 and body['new_local_oracles'] == 20 and body['steps_per_row'] == 4
      and body['horizon'] == T and body['ordinary_success_checks'] == 48,
      'fixed_matrix', 'two fixed rows/four cells/20 oracles')
    input_return = value(body['input_return'], 'saved_input_admission')
    resource = value(body['resource_return'], 'original_resource_budget')
    n(tuple(x['episode_id'] for x in body['rows']) == ('P18_08', 'P31_06')
      and len(body['complete_row_returns']) == len(input_return['rows']) == 2,
      'fixed_matrix', 'same exposed development rows only')
    summaries = []
    for row, row_pin, admitted in zip(body['rows'], body['complete_row_returns'], input_return['rows']):
        episode = row['episode_id']
        n(value(row_pin, 'complete_finite_horizon_row') == row,
          'row_complete', 'full row equals independently indexed return ' + episode)
        anchor = value(row['original_anchor_model_return'], 'build_jump_model')
        tight = value(row['original_tight_contract_return'], 'build_original_contract')
        expanded = value(row['new_expanded_contract_return'], 'build_expanded_contract')
        contract = expanded['contract']
        schedule = value(row['fixed_schedule_return'], 'fixed_schedule')
        common = row['outside_common_fee']
        n(anchor['episode_id'] == admitted['episode_id'] == episode
          and anchor['row_identity'] == row['row_identity'] == admitted['row_identity']
          and row['packet_identity'] == admitted['packet_identity'], 'row_complete', 'row identities')
        n(anchor['admitted'] is True and all(anchor['gates'].values())
          and expanded['admitted'] is True and all(expanded['gates'].values())
          and all(expanded['prior_analytic_checks'].values()), 'domain', 'saved actual admission gates true')
        n(contract['optimal']['box'] == I and contract['all_policy']['box'] == J
          and expanded['original_tight_contract_return'] == row['original_tight_contract_return']
          and contract['original_tight_contract_return'] == row['original_tight_contract_return'],
          'domain', 'original tight and new expanded contracts remain separate')
        for key in ('payoffs', 'weights', 'stop', 'common_fee_outside_driver', 'rho', 'kappa', 'risk_scale',
                    'rate_caps', 'resource_k', 'rate_quadratic', 'budget', 'horizon'):
            n(tight[key] == contract[key], 'domain', 'unchanged core contract ' + key)
        n(I[0] <= tight['optimal']['box'][0] <= tight['optimal']['box'][1] <= I[1]
          and J[0] <= tight['all_policy']['box'][0] <= tight['all_policy']['box'][1] <= J[1],
          'domain', 'both original tight boxes included')
        n(0 <= contract['rho'] <= F(1, 8) and 0 <= contract['kappa'] <= F(1, 16)
          and 0 <= contract['risk_scale'] <= F(1, 4)
          and contract['optimal']['K'] <= F(31, 16) and contract['optimal']['M_H'] <= F(59, 16)
          and contract['all_policy']['K'] <= F(71, 32)
          and contract['all_policy']['child_monotonicity_margin'] >= F(3, 32),
          'domain', 'fixed actual coefficient and I/J sufficient envelopes')
        n(schedule['steps'] == 4 and schedule['step'] == STEP
          and schedule['times'] == tuple(F(i, 16) for i in range(5)), 'fixed_matrix', 'fixed saved schedule')
        n(common == contract['common_fee_outside_driver'] == anchor['old_cash_common']
          == admitted['fees']['static_total'][15] + admitted['fees']['critic'], 'fees', 'same original common fee')
        all_net = [contract['stop'] - common]
        for m, branch in enumerate(anchor['branches']):
            n(branch['Y'] == contract['payoffs'][m] and branch['normalized_weights'] == contract['weights'][m]
              and all(w > 0 for w in branch['normalized_weights'])
              and sum(branch['normalized_weights'], F()) == 1, 'fees', 'same original two-atom law/payoffs')
            increment = branch['incremental_old_fee']
            n(increment == admitted['fees']['dynamic_root'] + admitted['fees']['current'][m]
              + admitted['fees']['terminal'][m] - admitted['fees']['static_total'][15]
              and branch['Y'] == tuple(x - increment for x in branch['gross']),
              'fees', 'branch fee is in Y exactly once')
            all_net.extend(x - common for x in branch['Y'])
        n(tuple(all_net) == anchor['original_full_path_net_fractions']
          == admitted['original_external_net_fractions'], 'fees', 'all nine original complete net values')
        current, prior_loss = (contract['stop'], contract['stop']), F()
        cell_summary = []
        for k, bundle in enumerate(row['remaining_time_cells']):
            cell, cell_pin = bundle['cell'], bundle['complete_return']
            n(value(cell_pin, 'complete_finite_horizon_cell') == cell
              and cell['index'] == k and cell['current_optimal_interval'] == current
              and cell['prior_held_policy_loss_upper'] == prior_loss,
              'cell_link', 'complete chronological cell/input chain')
            n(cell['remaining_time_interval'] == (F(k, 16), F(k + 1, 16))
              and cell['calendar_time_interval'] == (T - F(k + 1, 16), T - F(k, 16))
              and cell['actual_policy_common_domain'] == J, 'cell_link', 'remaining/calendar time and common domain')
            centre = (current[0] + current[1]) / 2
            n(cell['centre'] == centre and cell['centre_rounding_displacement'] == 0
              and cell['true_optimal_to_anchor_bound'] == (current[1] - current[0]) / 2,
              'cell_link', 'exact midpoint and saved radius; no new oracle')
            points = {d['complete_return']['sequence']: point(d['complete_return'], contract,
                     row['new_expanded_contract_return'], common) for d in cell['distinct_points']}
            n(len(points) == (1 if k == 0 else 3), 'fixed_matrix', 'fixed within-cell alias count')
            for role, at in [('left', current[0]), ('right', current[1]), ('centre', centre)]:
                pin = cell['role_return_references'][role]
                n(pin['sequence'] in points and points[pin['sequence']]['at'] == at,
                  'same_witness', 'role binds correct original oracle point')
            selected = points[cell['selected_oracle_return']['sequence']]
            n(cell['selected_oracle_return'] == cell['role_return_references']['centre']
              and cell['rates_held_for_whole_cell'] == selected['rates']
              and cell['selected_true_control_gap_upper'] == selected['selected_policy_gap_upper'],
              'same_witness', 'same centre witness held for entire cell')
            n(len(resource['remaining']) == 18 and set(selected['resource_usage']) == set(resource['remaining'])
              and all(selected['resource_usage'][axis] <= resource['remaining'][axis]
                      for axis in resource['remaining']), 'same_witness', 'complete 18-axis saved feasibility')
            e = value(cell['raw_euler_return'], 'interval_euler')
            er = value(cell['rounded_euler_return'], 'round_interval_euler')
            loss = value(cell['raw_held_loss_return'], 'held_policy_loss')
            loss_req = request(cell['raw_held_loss_return'])
            lr = value(cell['rounded_held_loss_return'], 'round_policy_loss')
            n(e['current'] == current and e['step'] == STEP and e['proved_invariant_box'] == I
              and e['left_H_original'] == points[cell['role_return_references']['left']['sequence']]['H']
              and e['right_H_original'] == points[cell['role_return_references']['right']['sequence']]['H'],
              'euler_saved', 'full saved endpoint returns match; Euler not re-evaluated')
            n(er['original_euler_return'] == cell['raw_euler_return']
              and er['raw_next_before_dyadic_rounding'] == e['next']
              and er['next'] == cell['next_optimal_interval'] and er['proved_invariant_box'] == I
              and er['local_flow_remainder'] == e['local_flow_remainder'],
              'euler_saved', 'original and rounded returns remain linked')
            nxt = er['next']
            n(I[0] <= nxt[0] <= e['next'][0] <= e['next'][1] <= nxt[1] <= I[1]
              and nxt[1] - nxt[0] <= er['width_upper_including_rounding']
              and er['endpoint_expansion'] == (e['next'][0] - nxt[0], nxt[1] - e['next'][1])
              and 0 <= sum(er['endpoint_expansion'], F()) <= 2 * ULP,
              'saved_enclosures', 'outward Euler inclusion/width only')
            n(loss_req['selected_oracle_return'] == cell['selected_oracle_return']
              and loss_req['held_rates'] == selected['rates']
              and loss['prior_loss_upper'] == prior_loss
              and loss['anchor_error'] == cell['true_optimal_to_anchor_bound']
              and loss['local_gap_upper'] == selected['selected_policy_gap_upper']
              and loss['policy_common_box'] == J and loss['mode'] == 'dissipative'
              and loss['step'] == STEP, 'held_loss_saved', 'same witness/gap/domain in retained loss request/return')
            n(loss['optimal_path_speed_bound'] == contract['optimal']['M_H']
              and loss['gap_transfer_lipschitz'] == contract['all_policy']['K'] - contract['rho']
              and lr['original_loss_return'] == cell['raw_held_loss_return']
              and lr['raw_loss_upper'] == loss['next_loss_upper']
              and lr['next_loss_upper'] == cell['next_held_policy_loss_upper']
              and 0 <= lr['next_loss_upper'] - lr['raw_loss_upper'] == lr['rounding_added'] < ULP,
              'held_loss_saved', 'I speed/J transfer and outward saved loss; no loss-step evaluation')
            cell_summary.append({'index_remaining_time': k, 'complete_return': cell_pin,
                'selected_oracle_return': cell['selected_oracle_return'], 'rates_exact': selected['rates'],
                'calendar_time': cell['calendar_time_interval'], 'optimal_interval_exact': nxt,
                'held_loss_upper_exact': lr['next_loss_upper'], 'local_gap_upper_exact': selected['selected_policy_gap_upper']})
            current, prior_loss = nxt, lr['next_loss_upper']
        n(len(cell_summary) == 4 and row['distinct_new_local_oracles'] == 10
          and row['optimal_internal_value_interval'] == current
          and row['optimal_minus_held_policy_upper'] == prior_loss, 'row_complete', 'final cell feeds final row')
        for schedule_item, bundle in zip(row['calendar_time_held_policy'], reversed(row['remaining_time_cells'])):
            cell = bundle['cell']
            n(schedule_item['calendar_time_interval'] == cell['calendar_time_interval']
              and schedule_item['rates'] == cell['rates_held_for_whole_cell']
              and schedule_item['witness_return'] == cell['selected_oracle_return']
              and schedule_item['complete_cell_return'] == bundle['complete_return']
              and schedule_item['original_remaining_time_cell'] == cell['index'],
              'same_witness', 'calendar held policy is exact reverse of original remaining-time cells')
        policy = value(row['final_policy_interval_return'], 'final_policy_interval')
        n(policy['optimal_value_interval'] == current and policy['optimal_minus_held_policy_upper'] == prior_loss
          and policy['original_step_returns'] == tuple(x['complete_return'] for x in row['remaining_time_cells'])
          and policy['raw_held_policy_interval'] == (current[0] - prior_loss, current[1])
          and policy['held_policy_interval'] == row['real_held_policy_value_interval']
          == (max(J[0], current[0] - prior_loss), min(J[1], current[1])),
          'saved_enclosures', 'final saved real-policy interval follows saved optimal interval/loss')
        for pin_key, value_key, internal in [
                ('optimum_post_fee_return', 'optimal_net_value_interval', current),
                ('policy_post_fee_return', 'real_held_policy_net_value_interval', policy['held_policy_interval'])]:
            fee = value(row[pin_key])
            n(fee['internal_value'] == internal and fee['outside_fee'] == (common, common)
              and fee['fee_error_coefficient'] == 1 and fee['dissipative_driver_not_recentered'] is True
              and fee['external_value'] == row[value_key] == tuple(x - common for x in internal),
              'fees', 'one outside common fee after whole horizon')
        static = row['saved_immediate_Static15_net_in_same_common_coordinate']
        n(row['saved_immediate_Static15_gross'] == contract['stop'] and static == contract['stop'] - common
          and row['immediate_Stop_is_not_in_this_ODE_control_set'] is True
          and row['policy_value_ODE_separately_numerically_solved'] is False
          and row['actual_clocks_sampled_or_generator_executed'] is False,
          'scope', 'immediate Stop is comparison only, not in evaluated ODE')
        net = row['optimal_net_value_interval']
        relation = 'strictly_below_interval' if static < net[0] else ('strictly_above_interval' if static > net[1] else 'inside_interval_no_strict_ranking')
        summaries.append({'episode_id': episode, 'row_identity': row['row_identity'], 'complete_return': row_pin,
            'outside_common_fee': exact_display(common),
            'optimal_internal_interval': exact_display(current),
            'optimal_net_interval': exact_display(net),
            'held_policy_internal_interval': exact_display(policy['held_policy_interval']),
            'held_policy_net_interval': exact_display(row['real_held_policy_net_value_interval']),
            'optimal_minus_held_policy_upper': exact_display(prior_loss),
            'immediate_static15_gross': exact_display(contract['stop']),
            'immediate_static15_net_same_cash_coordinate': exact_display(static),
            'static_relative_to_optimum_interval': relation,
            'I': tuple(map(str, I)), 'J': tuple(map(str, J)),
            'rates_calendar_order_exact': tuple(x['rates'] for x in row['calendar_time_held_policy']),
            'cells': cell_summary})
    n(len(used_points) == 20 and len(used_grid) == 628, 'coverage', 'all20 complete point oracles and628 energy nodes linked')
    n(used_points == {r['sequence'] for r in records if r['role'] == 'complete_point_oracle'}
      and used_grid == {r['sequence'] for r in records if r['role'] == 'complete_energy_node'},
      'coverage', 'no orphan point or grid-node returns')
    return {'rows': summaries, 'backend_risk_branches': dict(risks),
            'complete_point_oracles': len(used_points), 'complete_energy_nodes': len(used_grid),
            'new_primitive_evaluations': 0, 'no_Euler_or_loss_recurrence_recomputed': True}
