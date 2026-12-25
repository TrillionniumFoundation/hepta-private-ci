"""Exact saved-evidence qualification. Caller owns identity, deadline, and I/O."""
from dataclasses import asdict
from fractions import Fraction as F
from enumerate_policies import enumerate_all, evaluate_assignment
from finite_fixtures import fixtures
from frozen_expectations import ROWS, TOTALS, SCOPE
from public_oracle import Oracle, replay_witness


def qualify(check, emit):
    profiles = fixtures()
    check('fixture_order', tuple(p.name for p in profiles), tuple(r[0] for r in ROWS))
    observed = dict.fromkeys(TOTALS, 0)
    results = {}
    for profile, expected in zip(profiles, ROWS):
        name, nn, na, no, nr, nf, text_value, ties, nm, np = expected
        value = None if text_value is None else F(text_value)
        nodes = tuple(profile.nodes.values())
        action_count = sum(len(n.actions) for n in nodes)
        outcome_count = sum(len(a.outcomes) for n in nodes for a in n.actions)
        emit('profile', dict(name=name, root=profile.root, beta=profile.beta,
                             nodes=tuple(asdict(n) for n in nodes)))
        oracle = Oracle(profile)
        solution = oracle.solve()
        # Inventory includes syntactic zero-support and impossible successors.
        for node in nodes:
            item = oracle.solve(node.key)
            emit('node_solution', dict(profile=name, key=node.key, viable=oracle.viable(node.key),
                solution=None if item is None else asdict(item)))
        reference = enumerate_all(profile)
        for record in reference['records']:
            emit('raw_policy', dict(profile=name, **record))
        replay = None if solution is None else replay_witness(profile, solution)
        assignment = {n.key: n.actions[0].name if n.actions else None
                      for n in nodes if not n.committed}
        if solution is not None:
            assignment.update(solution.policy)
        independent = None if solution is None else evaluate_assignment(profile, assignment)
        if independent is not None:
            check(name+'/selected_policy_feasible', independent['feasible'], True)
        else:
            check(name+'/selected_policy_feasible', reference['value'], None)
        frontier, seen, consistent = {}, {}, True
        root = profile.nodes[profile.root]
        for record in reference['records']:
            if not record['feasible']:
                continue
            key = record['policy']
            pair = (record['value'], record['expected_charge'])
            consistent = consistent and seen.setdefault(key, pair) == pair
            if not root.committed:
                selected = dict(record['assignment'])[root.key]
                if selected not in frontier or record['value'] > frontier[selected]:
                    frontier[selected] = record['value']
        reference_ties = tuple(a.name for a in root.actions
                               if a.name in frontier and frontier[a.name] == reference['value'])
        same_cost = replay is None and independent is None
        safe_replay = same_cost
        if replay is not None:
            same_cost = replay['expected_charge'] == independent['expected_charge']
            safe_replay = (sum((r['probability'] for r in replay['leaves']), F(0)) == 1
                and sum((r['probability'] for r in independent['leaves']), F(0)) == 1
                and all(r['probability'] > 0 and r['remaining_h'] >= 0
                    and all(F(0) <= c <= b for c, b in zip(r['charges'], root.budget))
                    and all(b >= 0 for b in r['remaining_budget']) for r in replay['leaves']))
        def path_rows(payload):
            return None if payload is None else tuple(sorted((r['path'], r['probability'],
                r['value'], r['charges']) for r in payload['leaves']))
        tests = (
            ('nodes', len(nodes), nn), ('actions', action_count, na),
            ('outcome_atoms', outcome_count, no),
            ('raw_assignments', reference['raw_assignments'], nr),
            ('feasible_assignments', reference['feasible_assignments'], nf),
            ('root_viable', oracle.viable(root.key), value is not None),
            ('dynamic_value', None if solution is None else solution.value, value),
            ('reference_value', reference['value'], value),
            ('local_ties', () if solution is None else solution.tied_actions, ties),
            ('maximizing_assignments', len(reference['maximizing_assignment_ordinals']), nm),
            ('maximizing_reachable', len(reference['maximizing_reachable_policies']), np),
            ('complete_raw_inventory', tuple(r['ordinal'] for r in reference['records']), tuple(range(nr))),
            ('reference_frontier_ties', reference_ties, ties),
            ('selected_witness_value', None if replay is None else
                (replay['value'], independent['value']), None if value is None else (value, value)),
            ('selected_witness_costs', same_cost, True),
            ('selected_witness_paths', path_rows(replay), path_rows(independent)),
            ('selected_witness_policy', solution is None or (solution.policy == independent['policy']
                and solution.policy in reference['maximizing_reachable_policies']), True),
            ('selected_witness_safe', safe_replay, True),
            ('distinct_raw_assignments', len({r['assignment'] for r in reference['records']}), nr),
            ('consistent_reachable_value_and_cost', consistent, True),
        )
        for tag, actual, predicted in tests:
            check(name+'/'+tag, actual, predicted)
        observed['profiles'] += 1
        observed['nodes'] += len(nodes)
        observed['actions'] += action_count
        observed['outcome_atoms'] += outcome_count
        observed['raw_assignments'] += reference['raw_assignments']
        observed['feasible_assignments'] += reference['feasible_assignments']
        observed['infeasible_roots'] += solution is None
        observed['negative_optimal_roots'] += solution is not None and solution.value < 0
        report = dict(profile=name, solution=None if solution is None else asdict(solution),
                      replay=replay, independent_replay=independent, root_action_frontier=frontier,
                      reference={k: v for k, v in reference.items() if k != 'records'})
        results[name] = report
        emit('case_result', report)
    check('total_inventory', observed, TOTALS)
    contrasts(results, check)
    return dict(counts=observed, cases=results, scope=SCOPE,
                optimizer_updates=0, random_draws=0, hcsn_model_calls=0,
                local_ties_are_not_full_policy_ties=True)


def contrasts(rows, check):
    def value(name):
        item = rows[name]['solution']
        return None if item is None else item['value']

    def root_action(name):
        return dict(rows[name]['solution']['policy']).get('root')

    check('contrast/u_opposite_actions', (root_action('u_positive'), root_action('u_negative')),
          ('refine0', 'refine1'))
    check('contrast/u_information_gain', value('u_revealed')-value('u_hidden'), F(1, 8))
    check('contrast/u_wrong_preference_action',
          rows['u_positive']['root_action_frontier']['refine1'], F(21, 40))
    check('contrast/bit_public_information_gain', value('bit_revealed')-value('bit_hidden'), F(1, 2))
    check('contrast/mean_charge_not_hard_feasibility',
          (F(3, 4)*1+F(1, 4)*3 <= 2, value('costly_quarter')), (True, None))
    check('contrast/strict_positive_support', value('costly_tiny'), None)
    zero_leaves = rows['costly_zero']['replay']['leaves']
    check('contrast/zero_support_ignored_only_in_execution',
          (len(zero_leaves), rows['costly_zero']['replay']['expected_charge']), (1, (F(1),)))
    check('contrast/STOP_fee_paid', value('stop_no_budget'), None)
    check('contrast/STOP_timing_same_fixed_terminal', value('stop_fee'), value('stop_duration'))
    check('contrast/early_terminal_discount_is_wrong', F(1, 20)-value('discounted_path'), F(1, 8))
    check('contrast/planning_is_not_free',
          (value('planning_paid'), value('planning_omitted_counterexample')), (None, F(0)))
    check('contrast/witness_budget_changes_value_and_cost',
          tuple((value(n), rows[n]['replay']['expected_charge']) for n in ('witness_b1', 'witness_b2')),
          ((F(2, 5), (F(1),)), (F(4, 5), (F(2),))))
    check('contrast/empty_not_zero_and_negative_not_zero',
          (value('empty_menu'), value('negative_only')), (None, -F(1, 4)))
    check('contrast/committed_root_empty_policy', rows['already_committed']['solution']['policy'], ())
    check('contrast/local_unique_not_policy_unique',
          (rows['downstream_tie']['solution']['tied_actions'],
           len(rows['downstream_tie']['reference']['maximizing_reachable_policies'])), (('start',), 2))
    for name, joint, seq in (
        ('generation_quarter', F(8359, 12800), F(207711, 320000)),
        ('generation_half', F(40337, 64000), F(102033, 160000)),
        ('generation_threequarter', F(8359, 12800), F(207711, 320000)),
    ):
        check('contrast/'+name+'_full_frontier', rows[name]['root_action_frontier'],
              dict(joint=joint, gen0=seq, gen1=seq))
    check('contrast/quarter_joint_advantage', value('generation_quarter')-F(207711, 320000), F(79, 20000))
    check('contrast/half_sequential_advantage', value('generation_half')-F(40337, 64000), F(2381, 320000))
    for name, choices in (('generation_quarter', ('refine1', 'refine0', 'refine1')),
                          ('generation_threequarter', ('refine0', 'refine0', 'refine1'))):
        policy = dict(rows[name]['solution']['policy'])
        check('contrast/'+name+'_receipt_adaptation',
              tuple(policy['root/joint:'+r] for r in ('C', 'A', 'B')), choices)
