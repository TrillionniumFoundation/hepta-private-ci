"""Small, offline consistency checks. The test inputs are copies in memory."""
import copy
import json
import runpy
import unittest
from pathlib import Path

V = runpy.run_path(str(Path(__file__).resolve().with_name('verify.py')))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context, cls.files = V['envelope']()
        cls.result = V['assess'](cls.context, cls.files)
        cls.physical = json.loads(cls.context['old']['physical.json'])
        cls.rebuild = json.loads(cls.files['rebuild.json'])

    def test_report(self):
        self.assertEqual(self.result, V['get']('result.json'))

    def test_count_categories(self):
        summary = self.result['summary']
        self.assertEqual([summary[k]for k in ['original','selected152','selected160']], [14,7,4])
        self.assertEqual((summary['native_invocations'],summary['distinct_selectors'],summary['listing_invocations']), (25,22,28))
        self.assertFalse(summary['production_activation'])

    def test_intersection(self):
        self.assertEqual(len(self.result['repeated_across_builds']),3)
        self.assertEqual(self.result['new_in_160'],['account_cases::account_forks_keep_the_original_state_nonce_owner_without_shared_credits'])
        self.assertTrue(V['keys'](self.result['initial']).isdisjoint(V['keys'](self.result['selected152'])))

    def test_distinct_physical_files(self):
        self.assertEqual(len(self.result['programs']),4)
        for v in self.result['programs'].values():
            self.assertNotEqual(v['old']['sha256'],v['retained']['sha256'])
            self.assertNotEqual(v['old']['bytes'],v['retained']['bytes'])

    def test_do_not_count_list_only(self):
        with self.assertRaisesRegex(ValueError,'exact native output'):
            V['validate_log']('payload','payload: test\n')

    def test_unchanged_old_source(self):
        git = copy.deepcopy(self.context['git'])
        git['index']['trillionnium/Cargo.lock'][1]='0'*40
        projection = json.loads(self.context['old']['projection.json'])
        with self.assertRaisesRegex(ValueError,'source proof'):
            V['sources'](git,projection)

    def test_absence_stays_a_failure(self):
        runs = copy.deepcopy(self.context['runs'])
        runs['142native']['exit']=0
        with self.assertRaisesRegex(ValueError,'preserve failure'):
            V['inspect_runs'](runs, self.rebuild, self.physical)

    def test_rebuilds_not_merged(self):
        runs = copy.deepcopy(self.context['runs'])
        r = runs['138build']
        r['stdout']=r['stdout'].replace(V['FIRST'], V['REBUILD'])
        with self.assertRaisesRegex(ValueError,'separate build identities'):
            V['inspect_runs'](runs, self.rebuild, self.physical)

    def test_workspace_and_package_scope(self):
        record=copy.deepcopy(self.rebuild)
        record['all_workspace']=True
        with self.assertRaisesRegex(ValueError,'targeted build'):
            V['check_build'](record,json.loads(self.context['old']['projection.json']),self.result['source_targets'])

    def test_reuse_not_substitution(self):
        pack=json.loads(self.files['repeat160.json'])
        runner=self.context['sources']['launchers']['repeat160.py']
        pack['records'][-1]['object_sha256']=self.result['programs']['pq_root_v3_native']['old']['sha256']
        with self.assertRaisesRegex(ValueError,'physical binding'):
            V['collect_selected'](pack,self.rebuild,runner,self.context['runs']['160repeat']['stdout'])

    def test_do_not_accept_duplicates(self):
        rows=self.result['selected160']
        with self.assertRaisesRegex(ValueError,'duplicate selected test'):
            V['keys'](rows+[rows[1]])

    def test_missing_output(self):
        pack=json.loads(self.files['all.json'])
        pack['records'][6]['output']=''
        with self.assertRaisesRegex(ValueError,'native log'):
            V['collect_selected'](pack,self.rebuild,self.context['sources']['launchers']['combined152.py'],
                                  self.context['runs']['152direct']['stdout'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
