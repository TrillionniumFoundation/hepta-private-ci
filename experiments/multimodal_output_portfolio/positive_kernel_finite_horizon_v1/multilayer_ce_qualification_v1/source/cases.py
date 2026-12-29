"""Fixed six groups; all calls occur only under the authorized child entry."""
from fractions import Fraction as F
from pathlib import Path
from finite_oracles import finite_truth


def exact(i, v):
    return i.lo == v == i.hi


def contains(i, v):
    return i.lo <= v <= i.hi


def overlap(a, b, scale=F(1)):
    return max(a.lo, scale*b.lo) <= min(a.hi, scale*b.hi)


class Cases:
    def __init__(self, journal, core, backend, fixtures, contract):
        self.j, self.core, self.b = journal, core, backend
        self.fixtures, self.graphs, self.extra = fixtures, fixtures['graphs'], fixtures['extra']
        self.contract, self.successes = contract, 0

    def graph(self, name, failure=False):
        spec = self.graphs[name]
        def execute(supplied):
            return self.core.compose_finite_graph(supplied['nodes'], supplied['root_id'],
                policy_semantics=supplied['policy_semantics'], strict_api=self.b, error_api=self.b)
        begin = len(self.j.calls)
        try:
            returned = self.j.invoke('graph.compose', execute, spec)
        except self.core.CompositionFailure as error:
            if not failure:
                raise
            return error.record, tuple(self.j.calls[begin:])
        if failure:
            raise AssertionError(name + ' unexpectedly returned')
        self.successes += 1
        self.j.check(name + '.conditional_flags', returned['actual_regret_certificate'] is False
            and returned['physical_error_and_common_domain_verified_here'] is False
            and returned['production_IEEE_error_included'] is False)
        self.j.check(name + '.exact_input_returned', returned['input_nodes'] == spec['nodes'])
        return returned

    def truth(self, group):
        return self.j.invoke('oracle.finite_model', finite_truth, group, self.graphs, self.extra)

    def q01(self):
        n, r = self.graph('Q01.normalized')['root'], self.graph('Q01.raw')['root']
        t = self.truth('Q01')
        self.j.check('Q01.exact_oracle', (t['optimal'], t['raw'], t['raw_difference'])
                     == (F(5, 8), F(7, 8), F(-1, 4)))
        self.j.check('Q01.normalized_same_stop_zero', exact(n['comparator_minus_policy_enclosure'], F()))
        self.j.check('Q01.raw_negative_not_clipped', exact(r['comparator_minus_policy_enclosure'], t['raw_difference'])
            and r['comparator_minus_policy_upper'] < 0 and r['normalized_policy_regret_upper'] is None)
        self.j.check('Q01.true_values', exact(n['optimal_value_enclosure'], t['optimal'])
            and exact(r['policy_value_enclosure'], t['raw']))

    def q02(self):
        self.opportunity = self.graph('Q02.opportunity')['root']
        r, t = self.opportunity, self.truth('Q02')
        self.j.check('Q02.finite_opportunity_truth', t['difference'] == F(1, 2))
        self.j.check('Q02.support_not_menu', r['strict_calculation']['original_return']['support']
            == (True, False, False, False, False) and r['only_stop_comparator'] is False)
        self.j.check('Q02.real_loss', exact(r['gamma'], F(1, 2))
            and exact(r['comparator_minus_policy_enclosure'], t['difference']))
        self.j.check('Q02.true_values', exact(r['optimal_value_enclosure'], t['optimal'])
            and exact(r['policy_value_enclosure'], t['policy']))

    def q03(self):
        normal, raw = self.graph('Q03.normalized'), self.graph('Q03.raw')
        t = self.truth('Q03')
        self.j.check('Q03.exact_finite_truth', t['normalized_children'] == (F(1, 4), F(1, 4))
            and t['raw_children'] == (F(3, 8), F(1, 8)) and t['normal_parent'] == F(1, 32)
            and t['raw_parent'] == F(5, 128) and t['difference'] == F(-1, 128))
        self.j.check('Q03.domain_contraction', all(F() <= v <= F(1, 2) for v in
            t['normalized_children'] + t['raw_children']) and t['derivative_row_sum_bound'] == F(1, 2))
        self.j.check('Q03.anchor_operator_exact', t['parent_anchor_operator_value']
            == self.graphs['Q03.raw']['nodes'][-1]['values'][1] and t['local_error'] == 0)
        self.j.check('Q03.average_offset_not_cancellation', t['sum_child_offsets'] == 0
            and t['zero_average_shift_prediction'] != t['raw_parent'])
        self.j.check('Q03.child_raw_offsets', exact(raw['nodes']['a']['local_raw_offset'], F(-1, 8))
            and exact(raw['nodes']['b']['local_raw_offset'], F(1, 8)))
        self.j.check('Q03.errors_propagated_before_parent', raw['root']['action_error_policy'][1] == F(1, 16)
            and raw['root']['action_error_star'][1] == 0)
        self.j.check('Q03.normalized_zero', exact(normal['root']['comparator_minus_policy_enclosure'], F()))
        self.j.check('Q03.raw_truth_enclosed', contains(raw['root']['policy_value_enclosure'], t['raw_parent'])
            and contains(raw['root']['comparator_minus_policy_enclosure'], t['difference']))

    def q04(self):
        logs, width = {}, self.extra['exact_identity_interval_width_limit']
        for count in (2, 6, 7):
            r = self.graph('Q04.context' + str(count))['root']
            logs[count] = self.b.log_integer_oracle(F(count))
            box = r['strict_star_calculation']
            self.j.check('Q04.%d.constant_identity' % count, exact(box['normalized_center'], F(3, 8))
                and exact(box['M'], F()) and exact(r['optimal_value_enclosure'], F(1, 4))
                and exact(r['comparator_minus_policy_enclosure'], F()))
            self.j.check('Q04.%d.no_context_gamma' % count, r['gamma_is_absent'] is True
                and box['context_gap_is_not_used'] is True)
            self.j.check('Q04.%d.independent_log_integer_consistency' % count,
                overlap(box['offset'], logs[count], F(1, 4))
                and box['offset'].hi - box['offset'].lo < width
                and logs[count].hi - logs[count].lo < width)
            self.j.check('Q04.%d.equal_error_reuse' % count,
                r['strict_star_calculation'] is r['strict_policy_calculation'])
            expected = {'action_ce_intervals': 1, 'direct_logsumexp_enclosure': 0,
                'logsumexp_inside_action_ce': 4} if count == 2 else {
                'action_ce_intervals': 0, 'direct_logsumexp_enclosure': 16,
                'logsumexp_inside_action_ce': 0}
            self.j.check('Q04.%d.call_count' % count, r['strict_api_counts'] == expected)
        r = self.graph('Q04.raw7')['root']
        b, v, d = r['local_raw_offset'], r['policy_value_enclosure'], r['comparator_minus_policy_enclosure']
        self.j.check('Q04.raw_constant_identity', v.lo+b.lo <= F(1, 4) <= v.hi+b.hi
            and (v.hi+b.hi)-(v.lo+b.lo) < width)
        self.j.check('Q04.raw_difference_mass_offset', overlap(d, logs[7], F(1, 4))
            and d.hi-d.lo < width and r['normalized_policy_regret_upper'] is None)

    def q05(self):
        zero, uncertain = self.graph('Q05.future_fee_exact'), self.graph('Q05.future_fee_uncertain')
        mixed, t = self.graph('Q05.current_fee_context'), self.truth('Q05')
        self.j.check('Q05.true_fee_valid', t['true_fee_deviation'] == F(1, 16)
            and t['future_fee_parent'] == F(5, 32))
        self.j.check('Q05.current_stop_fee_cancels', zero['nodes']['c']['comparator_minus_policy_upper'] == 0
            and uncertain['nodes']['c']['comparator_minus_policy_upper'] == 0)
        self.j.check('Q05.future_absolute_radius', uncertain['nodes']['c']['optimal_value_error_upper'] == F(1, 16)
            and uncertain['root']['action_error_star'][1] == F(1, 32)
            and uncertain['root']['action_error_policy'][1] == F(1, 32))
        self.j.check('Q05.future_fee_survives', zero['root']['comparator_minus_policy_upper'] == 0
            and uncertain['root']['comparator_minus_policy_upper'] == F(1, 16))
        self.j.check('Q05.finite_truth_enclosed', contains(uncertain['root']['optimal_value_enclosure'], t['future_fee_parent'])
            and contains(uncertain['root']['policy_value_enclosure'], t['future_fee_parent']))
        r = mixed['nodes']['r']
        self.j.check('Q05.nonzero_direct_same_fee_cancels', r['comparator_minus_policy_upper']
            == self.opportunity['comparator_minus_policy_upper'] == t['opportunity_difference'] == F(1, 2))
        self.j.check('Q05.current_absolute_uncertainty', r['optimal_value_error_upper'] == F(1, 16)
            and r['policy_value_error_upper'] == F(9, 16))
        c = mixed['root']
        self.j.check('Q05.context_two_boxes', c['strict_star_calculation'] is not c['strict_policy_calculation']
            and c['strict_api_counts']['action_ce_intervals'] == 2 and c['gamma_is_absent'] is True)
        self.j.check('Q05.context_finite_truth', contains(c['optimal_value_enclosure'], t['equal_context_optimal'])
            and contains(c['policy_value_enclosure'], t['equal_context_policy'])
            and contains(c['comparator_minus_policy_enclosure'], F(1, 2)))

    def q06(self):
        failure, calls = self.graph('Q06.partial_lse', failure=True)
        primitive = [c for c in calls if c['label'] == 'strict.logsumexp_enclosure']
        self.j.check('Q06.first_return_then_reject', len(primitive) == 2
            and primitive[0]['outcome'] == 'return' and primitive[1]['outcome'] == 'exception'
            and primitive[0]['return']['event_sequence'] < primitive[1]['request']['event_sequence'])
        first = self.j.codec.decode(Path(primitive[0]['return']['path']).read_bytes())
        rejected = self.j.codec.decode(Path(primitive[1]['exception']['path']).read_bytes())
        self.j.check('Q06.first_full_LSE_reopened', first['terms'] == (F(),)*5
            and len(first['shifted_exp_intervals']) == 5 and first['result'].lo > 0)
        self.j.check('Q06.exact_gate_and_prefix', rejected['type'] == 'ValueError'
            and rejected['message'] == 'logsumexp span exceeds the declared 64 bound'
            and len(failure['completed_nodes']) == 7 and failure['index'] == 7)
        for name in ('forward_reference', 'extra_schema', 'non_fraction_anchor'):
            record, calls = self.graph('Q06.' + name, failure=True)
            self.j.check('Q06.' + name + '.no_backend', len(calls) == 1
                and record['index'] == 0 and not record['completed_nodes'])
        record, calls = self.graph('Q06.unused_after_compute', failure=True)
        self.j.check('Q06.unused_reject_keeps_work', record['cause_message'] == 'Unused nodes are not admitted'
            and len(record['completed_nodes']) == 3
            and sum(c['label'] == 'strict.action_ce_intervals' and c['outcome'] == 'return' for c in calls) == 1
            and sum(c['label'] == 'strict.logsumexp_enclosure' and c['outcome'] == 'return' for c in calls) == 4)

    def run(self):
        for number in range(1, 7):
            self.j.begin('Q%02d' % number)
            getattr(self, 'q%02d' % number)()
            self.j.complete()
        actual, plan = self.j.counts(), self.contract
        self.j.check('FINAL.named_counts', actual['by_label'] == plan['by_label'])
        self.j.check('FINAL.no_unknown', actual['requests'] == plan['boundary_requests']
            and actual['durable_returns'] == actual['returned_in_memory'] == plan['boundary_returns']
            and actual['durable_exceptions'] == actual['exceptions_observed'] == plan['boundary_exceptions']
            and actual['unknown_requests'] == 0 and not actual['poisoned'])
        self.j.check('FINAL.six_groups', self.j.completed_groups == list(self.fixtures['groups']))
        return {'success_graphs': self.successes, 'expected_failed_graphs': 5,
                'physical_error_certificates_generated': False, 'physical_cubic_C0_executed': False}
