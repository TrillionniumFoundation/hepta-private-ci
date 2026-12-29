"""Offline checks of identities, scope labels, and report reproducibility."""
import copy
import pathlib
import runpy
import unittest

D = pathlib.Path(__file__).resolve().parent
v = runpy.run_path(str(D/'verify.py'))


class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p, cls.h, cls.b = v['envelope']()
        cls.out = v['assess'](cls.p, cls.h, cls.b)
        cls.report = cls.out['result.json']

    def test_reports(self):
        for name, data in self.out.items():
            self.assertEqual(data, v['get'](D / name))

    def test_projection_sizes(self):
        index = self.p['index']
        self.assertEqual(sum(x[2] for x in index.values()), 41872)
        self.assertEqual(sum(x[0] == '40000' for x in index.values()), 591)
        self.assertEqual(v['git_tree'](index), v['BASE'][1])
        self.assertEqual(len(self.report['steps']), 12)

    def test_before_object(self):
        history = copy.deepcopy(self.h)
        history[1]['delta'][0][2] = None
        with self.assertRaisesRegex(ValueError, 'before'):
            v['replay'](self.p['index'], history)

    def test_matched_pins_and_presence_are_separate(self):
        row = self.report['steps'][-1]
        self.assertEqual((row['pins_present'], row['pins_exact']), (2613,2369))
        self.assertEqual((row['required_present'], row['required_exact']), (2517,2273))
        self.assertEqual(len(self.out['drift.json']), 244)
        self.assertEqual(len(self.out['changes.json']), 86)

    def test_mapped_use_paths(self):
        m = self.out['bindings.json']['by_use']
        self.assertEqual({k: r['different'] for k, r in m.items() if r['different']},
                         {'storage-cell-chunks': [v['STORE']], 'storage-bep52-root': [v['STORE']]})
        self.assertEqual(len(m), 19)
        self.assertEqual(self.report['gate_sources_exact'], 23)
        self.assertFalse(self.report['production_activation'])

    def test_persistent_drift_and_reversion(self):
        six = set(self.report['edited_within_previous_drift'])
        self.assertEqual(len(six), 6)
        self.assertEqual({r['path'] for r in self.out['drift.json'] if r['previous'] != r['target']}, six)
        self.assertEqual({p.split('/cell/')[1] for p in self.report['three_version_delta']['restored_to_discovery132']},
                         {'retention.rs', 'erasure/retained_plan.rs', 'version_retention/owner.rs'})

    def test_do_not_skip_the_final_tree(self):
        history = copy.deepcopy(self.h)
        history[-1]['delta'].pop()
        with self.assertRaisesRegex(ValueError, 'tree keep144'):
            v['replay'](self.p['index'], history)

    def test_receipt_scope(self):
        build = copy.deepcopy(self.b)
        build['all_features']['tree'] = v['TIP'][1]
        with self.assertRaisesRegex(ValueError, 'older scope'):
            v['build_review'](build, self.h)

    def test_package_only(self):
        build = copy.deepcopy(self.b)
        build['current']['compile_argv'].append('--all-features')
        with self.assertRaisesRegex(ValueError, 'candidate build scope'):
            v['build_review'](build, self.h)

    def test_ignored_and_failed_work_retained(self):
        self.assertEqual(self.b['intermediate']['steps']['lint'][0], 101)
        self.assertEqual(self.b['current']['steps']['lint'][0], 0)
        build = copy.deepcopy(self.b)
        build['current']['cases'][26][3] = False
        with self.assertRaisesRegex(ValueError, 'selected rc'):
            v['build_review'](build, self.h)

    def test_distinct_selectors(self):
        build = copy.deepcopy(self.b)
        build['readback']['cases'][0] = list(build['current']['cases'][0])
        with self.assertRaisesRegex(ValueError, 'distinct selectors'):
            v['build_review'](build, self.h)

    def test_common_spans(self):
        out = v['span'](b'line1\nline2\nline3\n', b'line1\nchange\nextra\nline3\n')
        self.assertEqual(out['before']['last'], 2)
        self.assertEqual(out['after']['last'], 3)
        self.assertEqual(out['common_suffix'], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
