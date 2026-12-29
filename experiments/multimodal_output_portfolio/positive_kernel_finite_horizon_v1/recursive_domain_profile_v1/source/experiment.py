"""One fixed pure admission qualification. Import only at the root's launch.

39 declared boundary calls, 33 full returns, 6 expected structural refusals.
No exp/log/C0/CE, native, model, target, network or optimization evaluation.
"""
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'source'))
import domain_profile as d
import b2_bridge as b2
from record_readback import readback_records
from audit_io import Retainer, read_regular, identity, load_json


def oracle_fraction(value):
    # Independent reading of the existing root's saved exact cost result.
    if type(value) is not dict or set(value) != {'numerator', 'denominator'}:
        raise ValueError('Saved oracle rational fields')
    n, den = value['numerator'], value['denominator']
    if type(n) is not str or type(den) is not str or len(n) > 1300 or len(den) > 1300:
        raise ValueError('Saved oracle integer bounds')
    v = F(int(n), int(den))
    if (str(v.numerator), str(v.denominator)) != (n, den):
        raise ValueError('Canonical saved oracle fraction')
    return v


def fixed_node(fees, source_sha, label):
    actions = tuple(d.ActionWords(i, ('3fe0000000000000', '3fe0000000000000'),
        ('bff0000000000000', '3ff0000000000000'),
        ('3fd0000000000000', '3fe8000000000000'),
        ('3fb8000000000000', '3fa0000000000000', '3fc8000000000000'),
        'fixed-binary64-words') for i in range(4))
    return d.NodeContract(hashlib.sha256(('synthetic-domain:' + label).encode()).hexdigest(),
        source_sha, 0, fees, (F(), F(1)), (((F(), F(1)), (F(), F(1))),) * 4,
        actions, ('0000000000000000',) * 5, 'declared-mathematical-intervals')


def replace_action(node, index, **changes):
    actions = list(node.actions)
    actions[index] = replace(actions[index], **changes)
    return replace(node, actions=tuple(actions))


class Suite:
    def __init__(self, path):
        self.save = Retainer(path)
        self.counts = dict(requested=0, requests_retained=0, entered=0, returned=0,
                          exceptions=0, retained_returns=0, retained_exceptions=0)
        self.calls, self.checks, self.completed = [], [], []
        self.stage = 'input_admission'

    def call(self, label, api, args, kwargs=None, refusal=None):
        self.stage = label
        kwargs = {} if kwargs is None else kwargs
        self.counts['requested'] += 1
        seq = self.counts['requested']
        base = '%03d_%s' % (seq, label)
        request = {'sequence': seq, 'label': label, 'API': api.__module__ + '.' + api.__name__,
                   'args': args, 'kwargs': kwargs, 'expected_refusal': refusal}
        self.save.json(base + '.request.json', d.project(request))
        self.counts['requests_retained'] += 1
        self.counts['entered'] += 1
        try:
            returned = api(*args, **kwargs)
        except BaseException as exc:
            self.counts['exceptions'] += 1
            original = {'sequence': seq, 'type': type(exc).__name__, 'module': type(exc).__module__,
                        'message': str(exc), 'traceback': traceback.format_exc()}
            self.save.json(base + '.exception.json', original)
            self.counts['retained_exceptions'] += 1
            self.calls.append({'sequence': seq, 'label': label, 'kind': 'exception',
                               'type': original['type'], 'message': original['message']})
            if refusal != (original['type'], original['message']):
                raise
            return {'expected_exception': original}
        self.counts['returned'] += 1
        self.save.json(base + '.return.json', d.project(returned))
        self.counts['retained_returns'] += 1
        self.calls.append({'sequence': seq, 'label': label, 'kind': 'return'})
        if refusal is not None:
            raise ValueError('Declared refusal returned normally')
        return returned

    def group(self, name, checks):
        returned = {'group': name, 'checks': checks, 'counts_after_group': dict(self.counts)}
        self.save.json(name + '.CHECKS.json', returned)
        self.checks.extend({'group': name, 'name': k, 'passed': v} for k, v in checks.items())
        if not all(type(v) is bool and v for v in checks.values()):
            raise ValueError('Retained fixed check failed: ' + name)
        self.completed.append(name)

    def admit(self, label, node, interpretation=d.NOMINAL, refusal=None):
        return self.call(label, d.admit_node, (node,), {'interpretation': interpretation}, refusal)

    def run(self):
        binding_raw = read_regular(ROOT / 'INPUT_BINDING.json')
        binding = load_json(binding_raw)
        self.save.raw('INPUT_BINDING.original.json', binding_raw)
        original_raw = read_regular(binding['B2_result']['path'], 2 * 1024 * 1024)
        self.save.raw('B2_RESULT.original.json', original_raw)
        if identity(original_raw) != {k: binding['B2_result'][k] for k in ('bytes', 'sha256')}:
            raise ValueError('Original B2 input pin')
        oracle_raw = read_regular(binding['cost_v2_result']['path'])
        self.save.raw('COST_V2_RESULT.original.json', oracle_raw)
        if identity(oracle_raw) != {k: binding['cost_v2_result'][k] for k in ('bytes', 'sha256')}:
            raise ValueError('Existing cost V2 result pin')
        oracle = load_json(oracle_raw)
        if oracle['schema'] != 'ndu.b2.new-profile-rational-domain.v2':
            raise ValueError('Saved cost V2 schema')
        matrix_raw = read_regular(ROOT / 'QUALIFICATION_MATRIX.json')
        self.save.raw('QUALIFICATION_MATRIX.original.json', matrix_raw)
        matrix_sha = hashlib.sha256(matrix_raw).hexdigest()
        fees = self.call('R01_original_fees_zero', d.original_fees, (0,))
        base = fixed_node(fees, matrix_sha, 'base')
        nominal = self.admit('R01_nominal', base)
        wordbox = self.admit('R01_word_box', base, d.WORD_REAL)
        boundary = self.call('R01_exact_boundary_word', d.word_real, (d.LOWER_WORD,))
        boundary_node = replace_action(base, 0, child_words=(d.LOWER_WORD, '3fe8000000000000'))
        nominal_boundary = self.admit('R01_word_child_in_nominal_box', boundary_node)
        word_boundary = self.admit('R01_word_child_in_word_box', boundary_node, d.WORD_REAL)
        self.group('R01', {
            'full_interval_node_nominal': nominal['admitted'],
            'full_interval_node_word_box': wordbox['admitted'],
            'nominal_margin_seven_sixtieths': nominal['uniform_score_margin'] == F(7, 60),
            'uniform_sensitivity_twenty_twentyfirsts': nominal['uniform_child_sup_norm_sensitivity'] == F(20, 21),
            'nominal_fee_limit_two_onehundredfifths': all(x['uniform_post_cost_limit'] == F(2, 105) for x in nominal['continuations']),
            'exact_word_boundary_independent_integer_ratio': boundary == F(-3602879701896397, 9007199254740992),
            'word_and_nominal_differ': -boundary - F(2, 5) == F(1, 45035996273704960),
            'literal_word_is_below_nominal_lower': not nominal_boundary['admitted']
                and not nominal_boundary['continuations'][0]['gates']['actual_child_words_in_box'],
            'literal_word_is_on_word_real_boundary': word_boundary['admitted']
                and word_boundary['continuations'][0]['actual_child_words_as_reals'][0] == word_boundary['box'][0],
            'raw_allowance_unknown_not_zero': nominal['raw_mass_admission']['admitted'] is False
                and nominal['raw_mass_admission']['independent_downward_allowance'] is None
                and nominal['raw_mass_admission']['independent_upward_allowance'] is None,
            'IEEE_allowance_unknown_not_zero': nominal['IEEE_admission']['admitted'] is False
                and nominal['IEEE_admission']['independent_downward_allowance'] is None
                and nominal['IEEE_admission']['independent_upward_allowance'] is None,
            'no_production_or_graph_claim': nominal['actual_native_or_production_admitted'] is False
                and nominal['entire_recursive_graph_coverage_verified'] is False})

        at_cap = self.call('R02_original_fees_at_cap', d.original_fees, (26357,))
        over_cap = self.call('R02_original_fees_after_cap', d.original_fees, (26358,))
        cap_node = replace(base, visible_count=26357, fees=at_cap)
        over_node = replace(base, visible_count=26358, fees=over_cap)
        cap_cost = oracle_fraction(oracle['cost_at_cap'])
        over_cost = oracle_fraction(oracle['cost_at_cap_plus_one'])
        checks = {'saved_oracle_cap': oracle['visible_count_integer_cap'] == 26357,
                  'saved_oracle_straddles_nominal_limit': cap_cost <= F(2, 105) < over_cost}
        for i, mode in enumerate(d.INTERPRETATIONS):
            good = self.admit('R02_cap_' + str(i), cap_node, mode)
            bad = self.admit('R02_over_' + str(i), over_node, mode)
            checks['cap_admitted_' + str(i)] = good['admitted']
            checks['next_visible_rejected_' + str(i)] = not bad['admitted'] and not bad['gates']['visible_count_cap']
            checks['all_four_cap_costs_equal_saved_oracle_' + str(i)] = all(x['post_cost'] == cap_cost for x in good['continuations'])
            checks['all_four_next_costs_fail_not_only_integer_cap_' + str(i)] = all(
                x['post_cost'] == over_cost and not x['gates']['complete_post_cost_cap'] for x in bad['continuations'])
        self.group('R02', checks)

        variants = (
            ('zero_mass', 2, {'raw_weight_words': ('0000000000000000', '3ff0000000000000')}, 'positive_raw_law_and_signed_increments'),
            ('weak_scale', 3, {'increment_words': ('bfe0000000000000', '3fe0000000000000')}, 'minus_increment_scale'),
            ('rho_zero', 1, {'coefficient_words': ('0000000000000000', '3fa0000000000000', '3fc8000000000000')}, 'original_coefficient_box'),
            ('kappa_negative', 3, {'coefficient_words': ('3fb8000000000000', 'bfa0000000000000', '3fc8000000000000')}, 'original_coefficient_box'),
            ('amplitude_high', 0, {'coefficient_words': ('3fb8000000000000', '3fa0000000000000', '3fe0000000000000')}, 'original_coefficient_box'))
        checks = {}
        for label, modality, changes, gate in variants:
            returned = self.admit('R03_' + label, replace_action(base, modality, **changes))
            checks[label] = not returned['admitted'] and not returned['continuations'][modality]['gates'][gate]
        self.group('R03', checks)

        checks = {}
        for modality in range(4):
            changed = list(fees.current); changed[modality] += F(1, 100)
            returned = self.admit('R04_current_' + str(modality), replace(base, fees=replace(fees, current=tuple(changed))))
            checks['current_' + str(modality)] = (not returned['admitted']
                and not returned['gates']['all_original_fees_and_positions']
                and not returned['continuations'][modality]['gates']['complete_post_cost_cap'])
        current, terminal = list(fees.current), list(fees.terminal)
        current[2] -= F(1, 2000); terminal[2] += F(1, 2000)
        moved = self.admit('R04_cost_moved_across_C0', replace(base,
            fees=replace(fees, current=tuple(current), terminal=tuple(terminal))))
        checks['unchanged_path_total_cannot_move_fee_across_C0'] = not moved['admitted'] and not moved['gates']['all_original_fees_and_positions']
        self.group('R04', checks)

        stop = self.admit('R05_negative_Stop_gross', replace(base, stop_gross_range=(F(-1, 1000), F(1, 2))))
        terminal = list(base.terminal_gross_ranges)
        terminal[3] = (terminal[3][0], (F(), F(1001, 1000)))
        leaf = self.admit('R05_excess_terminal_gross', replace(base, terminal_gross_ranges=tuple(terminal)))
        missing_terminal = self.admit('R05_missing_terminal_modality', replace(base,
            terminal_gross_ranges=base.terminal_gross_ranges[:3]),
            refusal=('TypeError', 'terminal modalities: complete fixed tuple required'))
        missing_action = self.admit('R05_missing_action_modality', replace(base, actions=base.actions[:3]),
            refusal=('TypeError', 'continuation modalities: complete fixed tuple required'))
        self.group('R05', {'Stop_requires_full_gross_bound': not stop['admitted'] and not stop['gates']['complete_Stop_gross_range'],
            'terminal_requires_full_gross_bound': not leaf['admitted'] and not leaf['gates']['terminal_3_1_gross'],
            'no_omitted_terminal_modality': 'expected_exception' in missing_terminal,
            'no_omitted_current_modality': 'expected_exception' in missing_action})

        checks = {}
        for label in ('original-f64-minus-point35', 'raw-CE-with-unknown-mass', 'IEEE-with-unknown-roundoff'):
            returned = self.admit('R06_' + label, base, label,
                refusal=('ValueError', 'Explicit supported real box interpretation required'))
            checks[label] = 'expected_exception' in returned
        nan_node = replace_action(base, 0,
            coefficient_words=('7ff8000000000000', '3fa0000000000000', '3fc8000000000000'))
        nan_return = self.admit('R06_nonfinite_word', nan_node,
            refusal=('ValueError', 'Canonical finite binary64 word required'))
        checks['nonfinite_word'] = 'expected_exception' in nan_return
        self.group('R06', checks)

        original = self.call('R07_build_original_B2_contracts', b2.build_b2_contracts, (original_raw,))
        checks = {'exact_two_physical_rows': original['physical_rows'] == 2,
                  'both_saved_arms': original['arms'] == ('baseline', 'shared') and len(original['contracts']) == 4}
        for j, node in enumerate(original['contracts']):
            row = j % 2
            expected_cost = oracle_fraction(oracle['rows'][row]['continuation_post_cost'])
            for k, mode in enumerate(d.INTERPRETATIONS):
                returned = self.admit('R07_saved_%d_%d' % (j, k), node, mode)
                checks['saved_%d_%d' % (j, k)] = (returned['admitted']
                    and all(x['post_cost'] == expected_cost for x in returned['continuations'])
                    and returned['all_current_modalities_checked'] == (0, 1, 2, 3)
                    and returned['gross_premise_scope'] == 'saved-hard-exact-points'
                    and returned['future_nodes_require_separate_complete_contracts'] is True)
        self.group('R07', checks)
        expected = dict(requested=39, requests_retained=39, entered=39, returned=33,
                        exceptions=6, retained_returns=33, retained_exceptions=6)
        result = {'schema': 'ndu.b2.recursive-domain.qualification.v1', 'candidate_profile': d.PROFILE,
            'groups': tuple(self.completed), 'counts': dict(self.counts), 'expected_counts': expected,
            'checks': tuple(self.checks), 'boundary_call_index': tuple(self.calls),
            'scope': 'Exact admission predicates and saved public B2 words; no C0/CE or physical operator evaluation',
            'bounded_qualification_runs': 1, 'new_model_or_B2_science_runs': 0,
            'fixed_qualification_groups': 7,
            'new_model_native_target_calls': 0, 'raw_IEEE_or_production_admitted': False}
        self.save.json('COMPLETE_RETURN.json', result)
        if self.counts != expected or len(self.completed) != 7 or len(self.checks) != 50:
            raise ValueError('Frozen boundary-call/count contract')
        readback = readback_records(self.save.root, tuple(self.save.files))
        self.save.json('TYPED_READBACK.json', readback)
        after = {'B2_result': identity(read_regular(binding['B2_result']['path'], 2 * 1024 * 1024)),
                 'cost_v2_result': identity(read_regular(binding['cost_v2_result']['path']))}
        self.save.json('INPUT_AFTER.json', after)
        if after != {key: {k: binding[key][k] for k in ('bytes', 'sha256')} for key in after}:
            raise ValueError('Original input identity changed')
        self.save.json('RESULT.json', dict(result, passed=True))
        return result


def main():
    if len(sys.argv) != 2:
        raise ValueError('One outer-created output directory')
    suite = Suite(sys.argv[1])
    failed = None
    try:
        suite.run()
    except BaseException as exc:
        failed = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc(),
                  'stage': suite.stage, 'counts': dict(suite.counts), 'completed': tuple(suite.completed)}
        suite.save.json('FAILED.original.json', failed)
    suite.save.json('ACTUAL_COUNTS.json', dict(suite.counts))
    suite.save.json('BOUNDARY_CALL_INDEX.json', tuple(suite.calls))
    suite.save.json('CHECKS_PREFIX.json', tuple(suite.checks))
    suite.save.json('RETAINED_INDEX.json', tuple(suite.save.files))
    print(json.dumps({'passed': failed is None, 'counts': suite.counts,
                      'check_count': len(suite.checks), 'failure': failed}, sort_keys=True))
    return 0 if failed is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
