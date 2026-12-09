"""Analytic and metamorphic checks for the finite-panel research guard."""
import copy
import unittest
from fractions import Fraction as F

from build_fixtures import fixtures
from function_guard import (attribution_guard, checked_case, gram, identity,
                            matrix, multiply, pivots, rational, span_relation)


class FunctionAttributionTests(unittest.TestCase):
    def setUp(self):
        self.cases = {case['name']: case for case in fixtures()}

    def run_case(self, name):
        return attribution_guard(self.cases[name])

    def test_duplicate_exact_risk_and_matched_baseline(self):
        result = self.run_case('duplicate_cell')
        self.assertEqual(result['arms']['parent']['parameter_ridge_evaluation_loss'], F(1, 4))
        self.assertEqual(result['arms']['candidate']['parameter_ridge_evaluation_loss'], F(1, 9))
        self.assertEqual(result['raw_parameter_ridge_gain'], F(5, 36))
        self.assertEqual(result['matched_parent_parameter_metric'], [[F(1, 2)]])
        self.assertEqual(result['matched_parent_evaluation_loss'], F(1, 9))
        self.assertEqual(result['function_ridge_gain'], 0)

    def test_full_rank_basis_transform(self):
        case = checked_case(self.cases['full_rank_scaled_rotation'])
        self.assertEqual(gram(case['candidate_reference'], case['reference_weights']),
                         [[F(2), F(0)], [F(0), F(2)]])
        result = self.run_case('full_rank_scaled_rotation')
        self.assertEqual(result['raw_parameter_ridge_gain'], F(25, 144))
        self.assertEqual(result['function_ridge_gain'], 0)
        self.assertEqual(result['candidate_rank'], 2)

    def test_rank_deficient_nonscalar_metric(self):
        result = self.run_case('rank_deficient_nonisotropic_replication')
        case = checked_case(self.cases['rank_deficient_nonisotropic_replication'])
        self.assertEqual(len(pivots(gram(case['candidate_reference'], case['reference_weights']))), 2)
        self.assertEqual(result['matched_parent_parameter_metric'],
                         [[F(6, 83), F(-1, 83)], [F(-1, 83), F(14, 83)]])
        self.assertEqual(result['arms']['candidate']['parameter_ridge_evaluation_loss'], F(1, 128))
        self.assertEqual(result['raw_parameter_ridge_gain'], F(39, 128))
        self.assertEqual(result['candidate_gain_over_matched_metric'], 0)

    def test_parameter_order_and_sign_scale_invariance(self):
        original = self.cases['rank_deficient_nonisotropic_replication']
        expected = self.run_case('rank_deficient_nonisotropic_replication')
        changed = copy.deepcopy(original)
        for suffix in ('train', 'reference', 'evaluation'):
            changed['candidate_' + suffix] = [
                [str(-F(row[4])*7), row[1], row[0], row[3], row[2]]
                for row in original['candidate_' + suffix]]
        result = attribution_guard(changed)
        self.assertEqual(result['arms']['candidate']['evaluation_prediction'],
                         expected['arms']['candidate']['evaluation_prediction'])
        self.assertEqual(result['function_ridge_gain'], 0)
        self.assertEqual(result['candidate_gain_over_matched_metric'], 0)
        self.assertNotEqual(result['raw_parameter_ridge_gain'], expected['raw_parameter_ridge_gain'])

    def test_noise_has_rank_without_gain(self):
        result = self.run_case('irrelevant_noise_function')
        self.assertEqual(result['new_function_directions'], 1)
        self.assertEqual(result['function_ridge_gain'], 0)
        self.assertEqual(result['decision'], 'NO_DECLARED_PANEL_GAIN')

    def test_spurious_train_improvement_harms_panel(self):
        result = self.run_case('spurious_training_noise')
        parent, candidate = (result['arms'][k] for k in ('parent', 'candidate'))
        self.assertEqual(parent['function_ridge_train_loss'], F(1, 4))
        self.assertEqual(candidate['function_ridge_train_loss'], F(1, 9))
        self.assertEqual(candidate['function_ridge_evaluation_loss'], F(5, 9))
        self.assertEqual(result['function_ridge_gain'], F(-11, 36))

    def test_xor_skill_is_not_removed(self):
        result = self.run_case('xor_composition')
        self.assertEqual(result['arms']['parent']['function_ridge_evaluation_loss'], 1)
        self.assertEqual(result['arms']['candidate']['function_ridge_evaluation_loss'], F(1, 4))
        self.assertEqual(result['new_function_directions'], 1)
        self.assertEqual(result['decision'], 'STRUCTURAL_GAIN_ON_DECLARED_PANEL')

    def test_near_duplicate_real_direction_and_coefficient_amplification(self):
        result = self.run_case('near_duplicate_useful_direction')
        self.assertEqual(result['function_ridge_gain'], F(3, 4))
        self.assertEqual(result['candidate_rank'], 4)
        self.assertEqual(result['arms']['candidate']['coefficient'], [[0], [-500], [0], [500]])

    def test_reference_alias_has_exact_null_witness(self):
        original = self.cases['within_candidate_reference_alias']
        result = self.run_case('within_candidate_reference_alias')
        witness = [[v] for v in result['arms']['candidate']['alias_witness']]
        joined = matrix(original['candidate_train']) + matrix(original['candidate_reference'])
        probe = matrix(original['candidate_evaluation'])
        self.assertTrue(all(row == [0] for row in multiply(joined, witness)))
        self.assertTrue(any(row != [0] for row in multiply(probe, witness)))
        self.assertEqual(result['decision'], 'INCONCLUSIVE_REFERENCE_ALIAS')

    def test_individual_identifiability_does_not_imply_cross_arm_identifiability(self):
        result = self.run_case('cross_arm_reference_alias')
        self.assertTrue(all(arm['identified'] for arm in result['arms'].values()))
        self.assertEqual(result['cross_arm_relation']['alias_witness'], [F(-1), F(1)])
        self.assertEqual(result['decision'], 'INCONCLUSIVE_REFERENCE_ALIAS')

    def test_zero_rank_and_zero_rank_probe_alias(self):
        result = self.run_case('all_zero_quotient')
        self.assertEqual(result['parent_rank'], 0)
        self.assertEqual(result['candidate_rank'], 0)
        self.assertEqual(result['arms']['candidate']['function_ridge_evaluation_loss'], 1)
        relation = span_relation([[F(0), F(0)]], [[F(0), F(1)]])
        self.assertFalse(relation['identified'])
        self.assertEqual(relation['alias_witness'], [0, 1])

    def test_cost_and_strict_margin(self):
        result = self.run_case('xor_cost_exhausts_gain')
        self.assertEqual(result['function_ridge_net_gain'], 0)
        self.assertEqual(result['decision'], 'NO_DECLARED_PANEL_GAIN')
        case = copy.deepcopy(self.cases['xor_composition'])
        case['minimum_net_gain'] = '3/4'
        self.assertEqual(attribution_guard(case)['decision'], 'NO_DECLARED_PANEL_GAIN')

    def test_nonnested_is_outside_comparison_contract(self):
        result = self.run_case('non_nested_replacement')
        self.assertEqual(result['joint_rank'], 2)
        self.assertEqual(result['decision'], 'INCONCLUSIVE_NON_NESTED_FUNCTION_SPACE')

    def test_multiple_outputs_preserve_function_invariance(self):
        case = copy.deepcopy(self.cases['duplicate_cell'])
        for field in ('train_target', 'evaluation_target'):
            case[field] = [[row[0], str(-2*F(row[0]))] for row in case[field]]
        result = attribution_guard(case)
        self.assertEqual(result['raw_parameter_ridge_gain'], F(25, 72))
        self.assertEqual(result['function_ridge_gain'], 0)

    def test_reject_approximate_or_invalid_objectives(self):
        for value in (True, 0.5, 'nan', 'inf', '1/0'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                rational(value)
        for field, value in (('lambda', '0'), ('lambda', '-1'), ('additional_cost', '-1'),
                             ('minimum_net_gain', '-1'), ('train_weights', ['1']*8)):
            case = copy.deepcopy(self.cases['duplicate_cell'])
            case[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                attribution_guard(case)

    def test_all_expected_decisions_and_no_production_claims(self):
        for case in self.cases.values():
            result = attribution_guard(case)
            with self.subTest(case=case['name']):
                self.assertEqual(result['decision'], case['expected']['decision'])
                for flag in ('production_gate', 'settlement_authorized', 'input_execution_authenticated',
                             'statistical_population_gain_verified', 'global_function_equivalence_verified'):
                    self.assertIs(result[flag], False)


if __name__ == '__main__':
    unittest.main(verbosity=2)
