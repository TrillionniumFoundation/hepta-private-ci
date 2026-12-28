"""Synthetic/source integration checks; no registered NPZs or model loads."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import registration

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent/'path_probability_actual'
PREFIX = '../path_probability_floor/v2/'
OLD_IMPORT = '            floor = registration.load_bound_module("path_actual_floor", source, "../path_probability_floor/path_probability_floor.py", freeze)\n'
NEW_IMPORT = ('            registration.load_bound_module("newton_cg_refinement", source, "../path_probability_floor/v2/newton_cg_refinement.py", freeze)\n'
              '            floor = registration.load_bound_module("path_actual_floor", source, "../path_probability_floor/v2/path_probability_floor.py", freeze)\n')
NEW_OPTIONS = {'refinement_max_steps': 8, 'refinement_max_cg_iterations': 128,
               'refinement_max_backtracks': 24, 'refinement_armijo': 1e-4, 'retain_candidate': False}
V2_HASHES = {
    'path_probability_floor.py': '72c4bb488b8c97ad37066ebcac65f7a9de2331fcd8f9712cca54f7663fc02ab5',
    'newton_cg_refinement.py': '4c87485836b7639d0b24a218e398afd980c055f6228021e2955931e4ae6fde5e',
    'PROTOCOL_V2.json': '1907af8764abd41ff9f3e7007ef7896a5d483bb867f7d98bc638ca9879f56484',
}


class V2IntegrationChecks(unittest.TestCase):
    def setUp(self):
        self.old = json.loads((PARENT/'PROTOCOL.json').read_text())
        self.new = json.loads((ROOT/'PROTOCOL.json').read_text())
        self.freeze = json.loads((ROOT/'SOURCE_FREEZE.json').read_text())

    def test_runner_only_adds_bound_helper_and_switches_bound_solver(self):
        before = (PARENT/'run_model_experiment.py').read_text()
        self.assertEqual(before.count(OLD_IMPORT), 1)
        self.assertEqual((ROOT/'run_model_experiment.py').read_text(), before.replace(OLD_IMPORT, NEW_IMPORT))
        old_ast = ast.parse(before)
        new_ast = ast.parse((ROOT/'run_model_experiment.py').read_text())
        old_functions = {node.name: ast.dump(node, include_attributes=False) for node in old_ast.body if isinstance(node, ast.FunctionDef)}
        new_functions = {node.name: ast.dump(node, include_attributes=False) for node in new_ast.body if isinstance(node, ast.FunctionDef)}
        self.assertEqual(set(old_functions), set(new_functions))
        for name in old_functions:
            if name != 'main':
                self.assertEqual(old_functions[name], new_functions[name], name)

    def test_registration_only_switches_required_solver_dependencies(self):
        before = (PARENT/'registration.py').read_text()
        old = "    '../path_probability_floor/path_probability_floor.py', '../path_probability_floor/PROTOCOL.json',\n"
        new = ("    '../path_probability_floor/v2/path_probability_floor.py', '../path_probability_floor/v2/PROTOCOL_V2.json',\n"
               "    '../path_probability_floor/v2/newton_cg_refinement.py',\n")
        self.assertEqual(before.count(old), 1)
        self.assertEqual((ROOT/'registration.py').read_text(), before.replace(old, new))

    def test_wrapper_helpers_and_original_mock_assertions_unchanged(self):
        for name in ('execute_registered.py', 'runner_helpers.py'):
            self.assertEqual((ROOT/name).read_bytes(), (PARENT/name).read_bytes(), name)
        before = (PARENT/'test_actual_runner.py').read_text()
        old = '                   "../path_probability_floor/path_probability_floor.py": fake_floor}\n'
        new = ('                   "../path_probability_floor/v2/newton_cg_refinement.py": types.SimpleNamespace(),\n'
               '                   "../path_probability_floor/v2/path_probability_floor.py": fake_floor}\n')
        self.assertEqual(before.count(old), 1)
        self.assertEqual((ROOT/'test_actual_runner.py').read_text(), before.replace(old, new))

    def test_all_scientific_protocol_fields_and_existing_options_unchanged(self):
        allowed = {'id', 'status', 'frozen_dependency_sha256', 'solver_options', 'development_followup'}
        self.assertEqual(set(self.new)-set(self.old), {'development_followup'})
        for key in self.old:
            if key not in allowed:
                self.assertEqual(self.old[key], self.new[key], key)
        self.assertEqual({key: self.new['solver_options'][key] for key in self.old['solver_options']},
                         self.old['solver_options'])
        self.assertEqual(set(self.new['solver_options'])-set(self.old['solver_options']), set(NEW_OPTIONS))
        self.assertEqual({key: self.new['solver_options'][key] for key in NEW_OPTIONS}, NEW_OPTIONS)

    def test_development_disclosure_and_distinct_protocol_identity(self):
        self.assertNotEqual(self.old['id'], self.new['id'])
        self.assertEqual(self.new['id'], 'pft-path-probability-actual-20261220-v2-development')
        development = self.new['development_followup']
        self.assertEqual(development['parent_protocol_id'], self.old['id'])
        self.assertTrue(development['same_three_cases_already_exposed'])
        self.assertFalse(development['independent_confirmation_sample'])
        self.assertEqual(development['probability_buffer'], 0.0)
        self.assertFalse(development['rejected_candidate_retention'])
        self.assertEqual([item['case_id'] for item in development['V1_observed_records']], list(registration.CASE_IDS))
        self.assertEqual([item['scientific_success'] for item in development['V1_observed_records']], [True, True, False])

    def test_fixed_dependency_hashes_and_inherited_dependency_map(self):
        old = dict(self.old['frozen_dependency_sha256'])
        old.pop('../path_probability_floor/path_probability_floor.py')
        old.pop('../path_probability_floor/PROTOCOL.json')
        expected = {**old, **{PREFIX+name: digest for name, digest in V2_HASHES.items()}}
        self.assertEqual(self.new['frozen_dependency_sha256'], expected)
        for name, digest in V2_HASHES.items():
            self.assertEqual(registration.digest(ROOT/(PREFIX+name)), digest)
            self.assertEqual(self.freeze['files'][PREFIX+name], digest)
        self.assertIn('test_actual_runner.py', self.freeze['files'])
        self.assertIn('test_v2_integration.py', self.freeze['files'])

    def test_source_freeze_inherits_identical_eighteen_inputs_and_six_model_files(self):
        before = json.loads((PARENT/'SOURCE_FREEZE.json').read_text())
        self.assertEqual(self.freeze['input_files'], before['input_files'])
        self.assertEqual(self.freeze['model'], before['model'])
        self.assertEqual(len(self.freeze['input_files']), 18)
        self.assertEqual(len(self.freeze['model']), 6)
        self.assertEqual(len(self.freeze['files']), 19)

    def test_missing_refinement_helper_is_rejected_before_any_bound_file_read(self):
        broken = copy.deepcopy(self.freeze)
        del broken['files'][PREFIX+'newton_cg_refinement.py']
        with mock.patch.object(registration, 'digest', side_effect=AssertionError('unexpected file read')) as digest:
            with self.assertRaisesRegex(ValueError, 'required direct or transitive'):
                registration.validate_freeze(Path('/synthetic/source'), Path('/synthetic/model'), broken, self.new)
            digest.assert_not_called()

    def test_wrong_refinement_hash_is_rejected_before_any_bound_file_read(self):
        broken = copy.deepcopy(self.freeze)
        broken['files'][PREFIX+'newton_cg_refinement.py'] = '0'*64
        with mock.patch.object(registration, 'digest', side_effect=AssertionError('unexpected file read')) as digest:
            with self.assertRaisesRegex(ValueError, 'previously frozen dependency'):
                registration.validate_freeze(Path('/synthetic/source'), Path('/synthetic/model'), broken, self.new)
            digest.assert_not_called()

    def test_freeze_control_checks_all_sources_inputs_and_model_identities_with_mock_bytes(self):
        source, model = Path('/synthetic/source'), Path('/synthetic/model')
        expected = {}
        for section, base in (('files', source), ('input_files', source), ('model', model)):
            expected.update({str((base/name).resolve()): digest for name, digest in self.freeze[section].items()})
        with mock.patch.object(registration, 'digest',
                               side_effect=lambda path: expected[str(Path(path).resolve())]) as digest:
            registration.validate_freeze(source, model, self.freeze, self.new)
            self.assertEqual(digest.call_count, 19+18+6)

    def test_bound_loader_refuses_changed_synthetic_module_bytes(self):
        with tempfile.TemporaryDirectory(prefix='pft_v2_import_fixture_') as directory:
            source = Path(directory)
            path = source/'helper.py'
            path.write_text('SYNTHETIC_VALUE = 7\n')
            freeze = {'files': {'helper.py': registration.digest(path)}}
            loaded = registration.load_bound_module('pft_v2_synthetic_loader', source, 'helper.py', freeze)
            self.assertEqual(loaded.SYNTHETIC_VALUE, 7)
            path.write_text('SYNTHETIC_VALUE = 8\n')
            with self.assertRaisesRegex(ValueError, 'changed before import'):
                registration.load_bound_module('pft_v2_synthetic_loader', source, 'helper.py', freeze)

    def test_reviewed_helper_is_imported_under_exact_name_before_tiny_synthetic_solve(self):
        import numpy as np
        helper = registration.load_bound_module('newton_cg_refinement', ROOT,
                                               PREFIX+'newton_cg_refinement.py', self.freeze)
        floor = registration.load_bound_module('pft_actual_v2_synthetic_floor', ROOT,
                                              PREFIX+'path_probability_floor.py', self.freeze)
        self.assertIs(floor.refine_inner, helper.refine_inner)
        self.assertIs(sys.modules['newton_cg_refinement'], helper)
        self.assertEqual(Path(helper.__file__).resolve(), (ROOT/(PREFIX+'newton_cg_refinement.py')).resolve())
        update, report = floor.solve_probability_floor(
            np.array([[1.0, 0.0]]), np.zeros((1, 2)), np.array([0], dtype=np.int64),
            np.array([0], dtype=np.int64), protection=np.array([[0.0, 1.0]]),
            rho=self.new['rho'], **self.new['solver_options'])
        self.assertEqual(report['counts']['network_forward_calls'], 0)
        self.assertEqual(report['counts']['network_backprop_calls'], 0)
        self.assertIn('refinement_calls', report['counts'])
        self.assertFalse(report['general_infeasibility_proven'])
        if report['accepted']:
            self.assertIsNotNone(update)
            self.assertGreaterEqual(report['path_probability_F64'], self.new['rho'])
            self.assertLessEqual(float(np.max(np.abs(np.array([[0.0, 1.0]])@update))), 1e-8)
        else:
            self.assertIsNone(update)
        self.assertNotIn('torch', sys.modules)


if __name__ == '__main__':
    unittest.main(verbosity=2)
