"""Projection consistency checks. Uses already collected local receipts only."""
from copy import deepcopy
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parent
tool = runpy.run_path(str(HERE/'verify99.py'))
read = tool['read']
audit = tool['audit']


class References(unittest.TestCase):
    def test_source_extraction(self):
        select=runpy.run_path(str(HERE/'extract99.py'))['select']
        rows=read('build_runner99.json')['records']
        self.assertEqual(select('build',rows),rows)

    def test_unfinished_terminal_session(self):
        job=read('build_runner99.json')
        job['status']['output_complete']=False
        with self.assertRaises(ValueError):
            tool['h_job'](job)

    def test_source_files(self):
        src = read('source99.json')
        reference = read('references99.json')
        self.assertEqual(src['tree'],reference['declared_tree'])
        self.assertEqual(dict(src['files']),reference['revised_blobs'])
        self.assertEqual(src['after'],src['dest'])

    def test_reference_scope(self):
        ref = read('references99.json')
        self.assertEqual(ref['old_receiver'],ref['calibration']['fixture_source'])
        self.assertEqual(ref['fleet_revision'],ref['calibration']['source'])
        self.assertFalse(ref['calibration']['relay_bindings_checked'])
        self.assertEqual([k for k,c in ref['commands'].items() if c['action']=='submit'],['init-1','task-1'])

    def test_real_build(self):
        test=tool['build_stage'](read('build_material99.json'),read('source99.json'),read('references99.json'),
                                 read('build_runner99.json'))
        self.assertEqual(test,read('inputs99.json')['pins'][read('build_material99.json')['test']])

    def test_prior_coverage_differs(self):
        x = read('references99.json')['earlier']
        self.assertIsNone(x['fifth']['phases']['rev5_replay_denied'])
        self.assertIs(x['revoked']['phases']['rev5_replay_denied'],True)
        self.assertEqual(x['revoked']['phases']['marker_count']-x['fifth']['phases']['marker_count'],2)


class Matched(unittest.TestCase):
    def setUp(self):
        self.data=read('projection99.json')
        self.jobs=read('launch99.json')

    def test_launch_allowlist(self):
        select=runpy.run_path(str(HERE/'extract99.py'))['select']
        for name,job in self.jobs.items():
            self.assertEqual(select(name,job['records']),job['records'])

    def test_cli_both_depths(self):
        data=deepcopy(self.data)
        data['cases']['native99revoke']['receiver']['linked']['task_depth']=1
        with self.assertRaises(ValueError):
            audit(data,self.jobs)

    def test_receipt(self):
        self.assertEqual(audit(self.data,self.jobs),read('verified99.json'))

    def test_separate_runs(self):
        one = self.data['cases']['native99fresh']
        other = self.data['cases']['native99revoke']
        self.assertEqual(one['receiver']['commands'],other['receiver']['commands'])
        self.assertNotEqual(one['receiver']['report_sha256'],other['receiver']['report_sha256'])
        one['receiver']['report_sha256']=other['receiver']['report_sha256']
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)

    def test_keep_old_selector(self):
        self.data['cases'].pop('native99fresh')
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)

    def test_completed_caller_required(self):
        for name in tool['PLAN']:
            jobs = deepcopy(self.jobs)
            jobs[name]['records'].pop(2)
            with self.assertRaises(ValueError):
                audit(self.data,jobs)

    def test_independent_receiver_readbacks(self):
        for name in tool['PLAN']:
            data=deepcopy(self.data)
            del data['cases'][name]['receiver']['commands']['after-task']
            with self.assertRaises(ValueError):
                audit(data,self.jobs)

    def test_revocation_is_specific(self):
        self.data['cases']['native99fresh']['phases']['rev5_replay_denied']=True
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)

    def test_previous_export_remains_a_fixture(self):
        self.data['build']['receiver']=self.data['build']['fixture']
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)

    def test_current_dependencies_required(self):
        self.data['build']['resolved'].pop('trnm-protocol')
        with self.assertRaises(ValueError):
            audit(self.data,self.jobs)


if __name__ == '__main__':
    unittest.main()
