"""Data-integrity and positive functional replay tests. No native/remote invocations."""
import copy
import json
from pathlib import Path
import runpy
import sys
import unittest

HERE=Path(__file__).resolve().parent
S96=Path(sys.argv.pop(1)).resolve() if len(sys.argv)>1 and not sys.argv[1].startswith('-') else None
V=runpy.run_path(str(HERE/'verify.py'))


class NativeEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=V['read']()
        cls.versions=V['sources'](cls.d)
        cls.result=V['audit'](cls.d)
        cls.e=V['unpack'](cls.d,'restore',(HERE/'restore153.zb64').read_bytes())
        cls.b=V['unpack'](cls.d,'joint',(HERE/'joint153.zb64').read_bytes())

    def test_same_aggregate(self):
        self.assertEqual(self.result,json.loads((HERE/'verified.json').read_bytes()))

    def test_all_pairs(self):
        result=self.result['rog']
        self.assertEqual([result[k] for k in ('processes','cold','same','cross')],[12,3,3,6])
        self.assertEqual(set(result['summaries']),set('ABE'))
        for x in result['summaries'].values():
            self.assertEqual(set(x['readbacks']),set('ABE'))

    def test_matrix_inner_ignored_and_program(self):
        m=json.loads((HERE/'matrix.json').read_bytes())
        # Exercise the native status checker, not just the container digest.
        for attempt in m['calls']:
            case=attempt['call'][0]
            V['summary'](attempt['log'],case,attempt['reader'],0)
            with self.assertRaises(ValueError):
                V['summary'](attempt['log'].replace('0 ignored','1 ignored'),case,attempt['reader'],0)
        altered=copy.deepcopy(self.versions)
        altered['B']['binary']=self.versions['A']['binary']
        with self.assertRaisesRegex(ValueError,'native matrix process'):
            V['matrix'](self.d,altered,(HERE/'matrix.json').read_bytes())

    def test_source_link(self):
        doc=copy.deepcopy(self.d)
        doc['releases']['E']['ancestor']=self.versions['A']['tree']
        with self.assertRaisesRegex(ValueError,'metadata chain'):
            V['sources'](doc)

    def test_initial_failure_is_not_a_test(self):
        result=self.result['desktop_prepare']
        self.assertEqual(result['initial_B']['tests_started'],0)
        self.assertEqual(result['initial_B']['outer_exit'],1)
        self.assertEqual(result['prepare_E']['tests_started'],0)
        self.assertEqual(result['prepare_E']['target'],self.versions['E']['tree'])

    def test_actual_101_despite_outer_success(self):
        result=self.result['desktop']['B']
        self.assertEqual([result[k] for k in ('outer_exit','terminal','attempted','passed','failed')],[0,101,28,27,1])
        self.assertEqual(result['codes'][25],101)
        self.assertEqual(result['failed_cases'][0]['elapsed_ns'],204602246)
        self.assertEqual(result['failed_cases'][0]['kind'],'WouldBlock')
        self.assertEqual(result['failed_cases'][0]['stage'],'reply_header')

    def test_restore_failure_not_plan_creation(self):
        e=self.result['desktop']['E']
        self.assertEqual([e[k] for k in ('outer_exit','terminal','attempted','passed','failed')],[0,101,29,28,1])
        fail,=e['failed_cases']
        self.assertEqual((fail['stage'],fail['kind'],fail['line']),('write_capacity_batches','CacheWriterBusy',374))
        self.assertIsNone(fail['capacity'])
        self.assertTrue(fail['first_batch_succeeded'])
        self.assertFalse(fail['reached_create_for_failing_capacity'])
        self.assertEqual([e['codes'][k] for k in (0,23,24,26)],[0,101,0,0])
        self.assertEqual(e['additional_child_summaries'],2)

    def test_crossing_outcomes(self):
        self.assertEqual(self.result['common_exit_pairs_be'],{'0,0':24,'101,0':1,'0,101':1,'101,101':0})
        b,e=(self.result['desktop'][v]['selectors'] for v in 'BE')
        self.assertEqual(b[22:24],e[23:25])

    def test_restore_output_length(self):
        changed=copy.deepcopy(self.e)
        changed['logs']['restore-case-23.log']+=' '
        with self.assertRaisesRegex(ValueError,'entire test log'):
            V['suite'](self.d,self.versions,'E',changed)

    def test_per_case_log_content(self):
        for key in ['joint-case-0.log','joint-case-24.log','joint-case-25.log']:
            altered=copy.deepcopy(self.b)
            altered['logs'][key]=altered['logs'][key][1:]
            with self.assertRaisesRegex(ValueError,'entire test log'):
                V['suite'](self.d,self.versions,'B',altered)

    def test_missing_row(self):
        altered=copy.deepcopy(self.b)
        del altered['logs']['joint-case-25.log']
        with self.assertRaisesRegex(ValueError,'all tests retained'):
            V['suite'](self.d,self.versions,'B',altered)

    def test_terminal_checked_independently(self):
        doc=copy.deepcopy(self.d)
        e=doc['events']['s139objects']
        e['output']=e['output'].replace('terminal 101 ','terminal 0 ')
        with self.assertRaisesRegex(ValueError,'terminal vs native statuses'):
            V['suite'](doc,self.versions,'B',self.b)

    def test_equal_names_do_not_enlarge_denominator(self):
        first,second=(self.result['desktop'][v]['selectors'] for v in 'BE')
        self.assertEqual((len(first),len(second),len(set(first)&set(second))),(28,29,26))
        self.assertEqual(first[25],second[26])
        self.assertTrue(second[0].endswith('retained_shard_plan_last_original_window_stays_atomic_after_reopen'))

    @unittest.skipUnless(S96,'optional stage96 metadata')
    def test_original_input_replay(self):
        self.assertEqual(runpy.run_path(str(HERE/'extract.py'))['get'](S96),self.d)


if __name__=='__main__':
    unittest.main()
