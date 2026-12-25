"""Only fixed synthetic fixtures for two new mathematical backends.
No model/data/threshold study. Do not import or run during source preparation.
"""
from fractions import Fraction as F
import exact_affine_policy_cells as cells
import exact_incremental_fixed_law as inc
import frozen_value_core as original


def need(ok, message):
    if not ok:
        raise ValueError(message)


def dyadic(value):
    need(type(value) is list and len(value) == 2, 'one literal dyadic coefficient')
    coefficient, exponent = value
    need(type(coefficient) is int and abs(coefficient) <= 2
         and type(exponent) is int and -150 <= exponent <= 1, 'bounded synthetic coefficient')
    return F(coefficient << exponent) if exponent >= 0 else F(coefficient, 1 << -exponent)


def strings(values):
    return [str(x) for x in values]


class FixtureRun:
    def __init__(self, frozen, event, caps):
        need(callable(event), 'outer retained event sink')
        self.frozen = frozen
        self.event = event
        self.caps = caps
        self.affine_counts = {}
        self.inc_counts = {}
        self.original_counts = {}
        self.counts = dict(policy_cases=0, partition_calls=0, affine_rows=0,
                          cells=0, switches=0, signed_zero_wrapper_checks=0,
                          DP_cases=0, valid_caches=0, original_full_DP_calls=0,
                          incremental_updates=0, expected_rejections=0,
                          model_calls=0, scientific_input_reads=0,
                          actual_Actor_calls=0, real_model_candidates=0)

    def policy_case(self, case):
        rows = tuple(cells.AffineRow(
            r['ordinal'], tuple(r['mask']), dyadic(r['alpha']), dyadic(r['beta']),
            tuple(None if v is None else dyadic(v) for v in r['fixed_scores']))
            for r in case['rows'])
        answer = cells.partition_exact_rational_rows(
            rows, case['first_rank'], case['last_rank'], self.affine_counts, 14, 512)
        self.counts['partition_calls'] += 1
        self.counts['affine_rows'] += len(rows)
        need(answer.semantics == cells.SEMANTICS
             == 'EXACT_RATIONAL_AFFINE_ABSTRACTION_NOT_ACTUAL_BLAS', 'explicit mathematical semantics')
        need(list(answer.initial_actions) == case['expected_initial'], 'literal initial policy')
        observed_switches = [[s.rank, s.state, s.old_action, s.new_action] for s in answer.switches]
        need(observed_switches == case['expected_switches'], 'all literal state switches')
        need(len(answer.cells) == len(case['expected_cells']), 'all literal policy cells')
        policy, observed = list(answer.initial_actions), []
        for actual, expected in zip(answer.cells, case['expected_cells']):
            need([actual.first_rank, actual.last_rank]
                 == [expected['first_rank'], expected['last_rank']], 'literal closed rank interval')
            changes = [[s.state, s.old_action, s.new_action] for s in actual.changes_at_start]
            need(changes == expected['changes'], 'literal simultaneous change list')
            changed = cells.apply_cell_changes(policy, actual, self.affine_counts, 14)
            need(list(policy) == expected['policy']
                 and list(changed) == sorted(x[0] for x in expected['changes']), 'complete atomic policy result')
            observed.append(dict(first_rank=actual.first_rank, last_rank=actual.last_rank,
                                 policy=list(policy), changes=changes))
        zero_rows = []
        for check in case.get('zero_storage_checks', []):
            actual = cells.rank_word(2139095039, int(check['original_word'], 16))
            need('%08x' % actual == check['expected_word'], 'new wrapper signed-zero convention')
            self.counts['signed_zero_wrapper_checks'] += 1
            zero_rows.append(dict(original_word=check['original_word'], observed_word='%08x' % actual))
        self.counts['policy_cases'] += 1
        self.counts['cells'] += len(answer.cells)
        self.counts['switches'] += len(answer.switches)
        return dict(semantics=answer.semantics, initial=list(answer.initial_actions),
                    switches=observed_switches, cells=observed, zero_checks=zero_rows)

    def normalize_for_new(self, fixture):
        # Independent adapter from the same literal raw masses. The original
        # core performs its own normalization; neither recurrence is replaced.
        raw = fixture['raw_law']
        masks = tuple(tuple(m) for m in fixture['masks'])
        rewards = tuple(tuple(F(x) for x in row) for row in raw['terminal_rewards'])
        edge_rows = []
        for i, original_rows in enumerate(raw['edges']):
            actions = [None] * 6
            for a in (1, 2, 3):
                if not masks[i][a]:
                    continue
                row = original_rows[a - 1]
                mass = sum((F(x[0]) for x in row), F(0))
                need(mass > 0, 'synthetic positive raw row mass')
                actions[a] = tuple(inc.Edge(F(p) / mass, child, F(fee)) for p, child, fee in row)
            edge_rows.append(tuple(actions))
        return inc.LawInput(fixture['name'], masks, rewards, tuple(edge_rows))

    def original_full(self, law, policy):
        answer = original.evaluate(law, list(policy), self.original_counts, 19, 76)
        self.counts['original_full_DP_calls'] += 1
        return answer

    def new_cache(self, fixture, expected_seed):
        need(len(fixture['states']) == 4 and len(fixture['seed_policy']) == 4,
             'fixed small synthetic state axis')
        raw_new = self.normalize_for_new(fixture)
        prepared = inc.prepare_law(raw_new, 4, self.inc_counts, self.caps)
        original_law = original.prepare_law(fixture['raw_law'], fixture['states'],
                                            fixture['masks'], self.original_counts)
        policy = list(fixture['seed_policy'])
        events = []
        def journal(message):
            row = dict(message, cache=fixture['name'], policy_snapshot=list(policy))
            events.append(row)
            self.event(dict(event='DP_JOURNAL', **row))
        values = inc.full_seed_values(prepared, policy, self.inc_counts, self.caps, journal)
        baseline = self.original_full(original_law, policy)
        need(values == baseline and strings(values) == expected_seed,
             'all four seed values match literal and original complete DP')
        self.counts['valid_caches'] += 1
        return dict(name=fixture['name'], raw_new=raw_new, law=prepared, original=original_law,
                    policy=policy, values=values, seed_policy=tuple(policy), seed_values=tuple(values),
                    events=events)

    def update_cache(self, cache, step):
        before_policy, before_values = list(cache['policy']), list(cache['values'])
        events_before = len(cache['events'])
        changes = tuple(inc.PolicyChange(*row) for row in step['changes'])
        def journal(message):
            phase = message['phase']
            if phase == 'cell_policy_and_closure_intent':
                need(cache['policy'] == before_policy, 'all changes are still pending at cell intent')
                need(message['reverse_topological_closure'] == step['expected_closure'],
                     'literal reverse ancestor closure before mutation')
            elif phase.startswith('incremental_row_'):
                need(cache['policy'] == step['expected_policy'],
                     'all same-rank changes committed before every recurrence row')
            row = dict(message, cache=cache['name'], policy_snapshot=list(cache['policy']))
            cache['events'].append(row)
            self.event(dict(event='DP_JOURNAL', **row))
        updates = inc.update_after_cell(cache['law'], cache['policy'], cache['values'], changes,
                                        self.inc_counts, self.caps, journal)
        self.counts['incremental_updates'] += 1
        complete = self.original_full(cache['original'], cache['policy'])
        need(cache['policy'] == step['expected_policy']
             and strings(cache['values']) == step['expected_values']
             and cache['values'] == complete, 'entire incremental vector equals literal and original full DP')
        need([x[0] for x in updates] == step['expected_closure'], 'actual update set exactly matches retained closure')
        need(all(cache['values'][i] == before_values[i]
                 for i in range(4) if i not in step['expected_closure']), 'no writes outside ancestor closure')
        need(all(old == before_values[i] and new == cache['values'][i] for i, old, new in updates),
             'complete old/new update identity')
        return dict(policy=list(cache['policy']), values=strings(cache['values']),
                    updates=[[i, str(old), str(new)] for i, old, new in updates],
                    journal_events=len(cache['events']) - events_before)

    def dp_case(self, case):
        cache = self.new_cache(case['fixture'], case['expected_seed'])
        if 'expected_zero_mass_child_no_ancestors' in case:
            i = case['expected_zero_mass_child_no_ancestors']
            need(cache['law'].reverse_all_legal[i] == (), 'zero mass never creates an ancestor edge')
        observed = [self.update_cache(cache, step) for step in case['steps']]
        self.counts['DP_cases'] += 1
        return dict(cache=cache['name'], seed=case['expected_seed'], updates=observed)

    def multi_cache_case(self, case):
        caches = [self.new_cache(fixture, seed)
                  for fixture, seed in zip(case['fixtures'], case['expected_seeds'])]
        need(len(caches) == 4 and len({c['name'] for c in caches}) == 4, 'two worlds by two distinct laws')
        need(len({id(c['policy']) for c in caches}) == 4
             and len({id(c['values']) for c in caches}) == 4, 'mutable caches never alias')
        observed = []
        for group in case['events']:
            before = [(list(c['policy']), list(c['values']), len(c['events'])) for c in caches]
            entries = []
            for index in group['cache_indices']:
                step = dict(changes=group['changes'], expected_policy=group['expected_policy'],
                            expected_closure=group['expected_closure'],
                            expected_values=group['expected_all_values'][index])
                entries.append(dict(cache=index, actual=self.update_cache(caches[index], step)))
            for index, cache in enumerate(caches):
                need(strings(cache['values']) == group['expected_all_values'][index],
                     'complete cross-world cross-law literal vector')
                if index not in group['cache_indices']:
                    need((cache['policy'], cache['values'], len(cache['events'])) == before[index],
                         'unaffected world/law state and journal remain unchanged')
                need(cache['seed_policy'] == tuple(case['fixtures'][index]['seed_policy'])
                     and strings(cache['seed_values']) == case['expected_seeds'][index],
                     'immutable original seed remains available for opposite traversal')
            observed.append(entries)
        self.counts['DP_cases'] += 1
        return dict(cache_names=[c['name'] for c in caches], events=observed,
                    final_values=[strings(c['values']) for c in caches])

    def denial_case(self, case):
        cache = self.new_cache(case['fixture'], case['expected_seed'])
        before = (list(cache['policy']), list(cache['values']), dict(self.inc_counts), len(cache['events']))
        errors = []
        def must_not_journal(message):
            raise AssertionError('stale complete cell must fail before its journal/mutation')
        try:
            inc.update_after_cell(cache['law'], cache['policy'], cache['values'],
                tuple(inc.PolicyChange(*r) for r in case['stale_changes']),
                self.inc_counts, self.caps, must_not_journal)
        except ValueError as error:
            need(str(error) == case['expected_stale_error'], 'exact stale-predecessor refusal')
            errors.append(str(error))
        else:
            raise AssertionError('stale atomic event accepted')
        need((cache['policy'], cache['values'], self.inc_counts, len(cache['events'])) == before,
             'no earlier valid change applied when a later member is stale')
        rows = [list(row) for row in cache['raw_new'].edges]
        state, action, child = case['backward_edge']
        rows[state][action] = (inc.Edge(F(1), child, F(0)),)
        bad = inc.LawInput('synthetic-invalid-backward-edge', cache['raw_new'].masks,
                          cache['raw_new'].rewards, tuple(tuple(row) for row in rows))
        before_rows = self.inc_counts.get('DP_row_intents', 0)
        try:
            inc.prepare_law(bad, 4, self.inc_counts, self.caps)
        except ValueError as error:
            need(str(error) == case['expected_backward_error'], 'exact strict-DAG refusal')
            errors.append(str(error))
        else:
            raise AssertionError('backward edge accepted')
        need(self.inc_counts.get('DP_row_intents', 0) == before_rows, 'rejected graph performed no recurrence')
        self.counts['expected_rejections'] += 2
        self.counts['DP_cases'] += 1
        return dict(expected_errors=errors, complete_prior_policy=cache['policy'],
                    complete_prior_values=strings(cache['values']), no_partial_policy_mutation=True)

    def run_one(self, ordinal):
        case = self.frozen['cases'][ordinal]
        mode = case['mode']
        if mode == 'policy':
            return self.policy_case(case)
        if mode == 'dp':
            return self.dp_case(case)
        if mode == 'multi_cache':
            return self.multi_cache_case(case)
        if mode == 'denials':
            return self.denial_case(case)
        raise ValueError('unknown frozen case mode')

    def snapshot(self):
        return dict(functional_counts=dict(self.counts), affine_operations=dict(self.affine_counts),
                    incremental_operations=dict(self.inc_counts),
                    original_core_operations=dict(self.original_counts))
