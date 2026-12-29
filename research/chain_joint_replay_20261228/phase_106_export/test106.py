"""Offline consistency tests. Use the recorded local development outputs only."""
import unittest
from pathlib import Path
import runpy
import json

HERE=Path(__file__).resolve().parent
gate=runpy.run_path(str(HERE/'proof106.py'))
read=gate['read']
obj=gate['obj']


class Review(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(gate['audit'](),obj('verified106.json'))

    def test_both_labelled_controls_share_task_packet(self):
        a=obj('manifest.json')['cases']
        self.assertEqual(len({t['packet_sha256'] for t in a}),2)
        self.assertEqual([k['name']for k in a if not k['expected_success']],['owner-mismatch'])
        self.assertEqual(a[0]['packet_sha256'],a[2]['packet_sha256'])
        self.assertEqual(a[0]['packet_sha256'],a[3]['packet_sha256'])

    def test_old_source_cannot_count_as_new_export(self):
        m=obj('manifest.json')
        m['chain_source']=gate['OLD']
        with self.assertRaises(ValueError):
            gate['manifest_checks'](obj('export.json'),m,obj('baseline/prefix-result.json'))

    def test_every_packet_needs_round_trip(self):
        for i in range(4):
            results=obj('baseline/prefix-result.json')
            results['checks'][i]['exact']=False
            with self.assertRaises(ValueError):
                gate['manifest_checks'](obj('export.json'),obj('manifest.json'),results)

    def test_interrupted_stage_is_kept(self):
        jobs=obj('launch106.json')
        jobs['106export-a']['status']['exit_code']=0
        with self.assertRaises(ValueError):
            gate['runners'](jobs,obj('export.json'),obj('binding.json'))

    def test_first_receiver_has_no_admission(self):
        r=obj('baseline/prefix-result.json')
        r['admissions_by_helper']=1
        with self.assertRaises(ValueError):
            gate['manifest_checks'](obj('export.json'),obj('manifest.json'),r)

    def test_prior_read_not_new_submit(self):
        cases=obj('baseline.json')['calibration']
        with self.assertRaises(ValueError):
            gate['invocation'](cases[4],'task-0',read('baseline/task-1.json'),obj('manifest.json'),
                               obj('baseline/prefix-result.json'))

    def test_h1_and_h2_different_depths(self):
        p=obj('baseline/after-prefix.json')['result']
        t=obj('baseline/after-task.json')['result']
        self.assertEqual(p['active_tip'],t['block'])
        self.assertEqual([p['active_depth'],t['active_depth']],[1,0])
        self.assertIsNone(t['accepted_task'])

    def test_both_calibrations_cover_full_trace(self):
        self.assertEqual(gate['compare'](obj('baseline.json'),obj('manifest.json'),
                                        obj('baseline/prefix-result.json')),23659)

    def test_nonzero_node_exit(self):
        row=obj('baseline.json')['calibration'][5]
        row['exit']=1
        with self.assertRaises(ValueError):
            gate['invocation'](row,'task-1',read('baseline/task-1.json'),obj('manifest.json'),
                               obj('baseline/prefix-result.json'))

    def test_only_private_test_literals(self):
        bound=obj('binding.json')
        gate['private_patch'](bound)
        bound['applied']=True
        with self.assertRaises(ValueError):
            gate['private_patch'](bound)

    def test_prior_untouched(self):
        for r in obj('baseline.json')['changed'].values():
            self.assertNotEqual(r['prior']['sha256'],r['actual']['sha256'])
            self.assertEqual(r['prior']['bytes'],r['actual']['bytes'])
            self.assertGreater(r['different'],0)
            self.assertLess(r['different'],r['compared'])

    def test_cli_calibration_has_no_application_caller(self):
        d=obj('calibrated106.json')
        for k in ('relay_bindings_checked','hepta_exit_verified','external_adoption','production'):
            self.assertIs(d[k],False)


if __name__=='__main__':
    unittest.main()
