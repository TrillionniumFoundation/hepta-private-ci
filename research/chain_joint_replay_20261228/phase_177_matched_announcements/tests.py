"""Independent local consistency checks for recorded roles, timings and schedules."""
import copy
import csv
import io
import json
from pathlib import Path
import runpy
import unittest

D=Path(__file__).resolve().parent
V=runpy.run_path(str(D/'verify.py'))


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code,cls.rc,cls.arc=V['load']()
        cls.out=V['assess'](cls.code,cls.rc,cls.arc)
        cls.result=json.loads(cls.out['results.json'])
        cls.stats=cls.result['run177']
        cls.rows,cls.logs=V['unpack']('177',cls.arc['177'],cls.rc['seals']['177'])
        cls.obs=list(csv.DictReader(io.StringIO(cls.out['timings177.csv'])))
        cls.post=cls.result['run179']['observations']

    def test_report(self):
        for name,body in self.out.items():
            self.assertEqual((D/name).read_text(),body)

    def test_tree_binding(self):
        changed=copy.deepcopy(self.code)
        changed['raw']['candidate']=changed['raw'][V['DIR']]
        with self.assertRaisesRegex(ValueError,'arm tree B'):
            V['binding'](changed,self.rc)

    def test_probe_scope(self):
        changed=copy.deepcopy(self.code)
        changed['raw']['traced']=changed['raw'][V['TESTS']]
        with self.assertRaisesRegex(ValueError,'trace source'):
            V['binding'](changed,self.rc)

    def test_positional_balance(self):
        for arm in 'ABab':
            for path in range(3):
                subset={(r['label'],int(r['slot'])) for r in self.obs if r['arm']==arm and int(r['path'])==path}
                self.assertEqual(sorted(x[1]for x in subset),[0,1,2,3])

    def test_incorrect_order(self):
        rows=self.rows.copy()
        rows[0],rows[1]=rows[1],rows[0]
        with self.assertRaisesRegex(ValueError,'schedule'):
            V['paired'](self.rc['paired'],rows,self.logs)

    def test_program_separation(self):
        rows=copy.deepcopy(self.rows)
        rows[0]['sha256']=self.rc['paired']['programs']['a']
        with self.assertRaisesRegex(ValueError,'exact call'):
            V['paired'](self.rc['paired'],rows,self.logs)

    def test_no_native_inference(self):
        native=[x for x in self.obs if x['arm'].isupper()]
        self.assertEqual(len(native),40)
        self.assertTrue(all(not x['capture'] and not x['header_ns'] and not x['commit_ns'] for x in native))

    def test_restart_children_not_independent_calls(self):
        c=self.stats['counts']
        self.assertEqual([c['outer_invocations'],c['actual_restart_children'],c['announcements']],[48,32,80])
        self.assertEqual([c['active_captures'],c['trace_events'],c['fixture_marks']],[32,6715,32])

    def test_restarts_reset_origin(self):
        rows=[r for r in self.obs if r['label']=='a-0-1']
        self.assertEqual([r['capture'] for r in rows],['0','1'])
        self.assertEqual([r['fixture_value']for r in rows],['1','2'])
        self.assertEqual([r['server_ordinal']for r in rows],['1','1'])

    def test_caller_ordinal_reused(self):
        rows=[r for r in self.obs if r['label']=='a-0-2']
        self.assertEqual([r['capture']for r in rows],['0','0'])
        self.assertEqual([r['fixture_ordinal']for r in rows],['0','1'])
        self.assertEqual([r['local']for r in rows],['1','1'])
        self.assertEqual([r['server_ordinal']for r in rows],['1','2'])
        self.assertEqual([r['fixture_value']for r in rows],['1','2'])

    def test_budget_without_fixture(self):
        rows=[r for r in self.obs if r['path']=='0' and r['trace']=='1']
        self.assertEqual(len(rows),8)
        self.assertTrue(all(not r['fixture_value'] and r['commit_ns'] for r in rows))

    def test_unused_marker_wrong_value(self):
        sample=self.logs['a-0-2.log']
        changed=sample.replace('stage=fixture_announce','stage=other',1)
        with self.assertRaisesRegex(ValueError,'fixture position'):
            V['success_path'](changed,2,True)

    def test_missing_capture(self):
        with self.assertRaisesRegex(ValueError,'capture count'):
            V['success_path'](self.logs['A-0-0.log'],0,True)

    def test_excess_events(self):
        sample=self.logs['a-0-0.log'].replace('overflow=0','overflow=1',1)
        with self.assertRaisesRegex(ValueError,'capture buffers'):
            V['captures'](sample)

    def test_caller_server_durations(self):
        r=next(x for x in self.obs if x['label']=='a-0-0')
        self.assertEqual(int(r['header_ns']),58615566-47800794)
        self.assertEqual(int(r['commit_ns']),58408408-53290855)
        self.assertEqual(int(r['readback_ns']),58563529-58413237)
        self.assertEqual(int(r['readback_commit_ns']),58563529-58532491)

    def test_readback_and_commit(self):
        for x in self.obs:
            if x['trace']=='1':
                self.assertEqual(int(x['readback_ns']),sum(int(x[k])for k in
                    ('readback_begin_ns','readback_body_ns','readback_commit_ns')))
                self.assertEqual(x['commit_ns'],x['header_commit_overlap_ns'])

    def test_comparisons(self):
        n=self.stats['native_B_minus_A']['overall']['exchange_ns']
        p=self.stats['instrumented_b_minus_a']['overall']['exchange_ns']
        self.assertEqual((n['n'],n['negative'],n['median']),(20,9,225382.5))
        self.assertEqual((p['n'],p['negative'],p['median']),(20,11,-117525.5))
        self.assertNotIn('commit_ns',self.stats['native_B_minus_A']['overall'])
        self.assertEqual(self.stats['instrumented_b_minus_a']['overall']['before_commit_ns']['negative'],18)

    def test_prior_failure(self):
        self.assertEqual(self.result['prior175']['exchange_ns'],208273092)
        self.assertEqual(self.result['prior175']['passed'],12)
        self.assertIsNone(self.result['prior175']['observed_loop_value'])

    def test_desktop_same_tree(self):
        changed=copy.deepcopy(self.rc)
        changed['controllers']['179']['sha256']=self.rc['paired']['programs']['A']
        with self.assertRaisesRegex(ValueError,'older executable'):
            V['binding'](self.code,changed)

    def test_desktop_all_failures(self):
        self.assertEqual([x['prior_index']for x in self.post],[14,15,16,16,15,14])
        self.assertEqual([x['exchange_ns']for x in self.post],[206603009,201067621,200679407,206997481,207324586,205125897])
        self.assertTrue(all(x['response_bytes']==0 and x['last_stage']=='reply_header'for x in self.post))

    def test_probe_gaps(self):
        self.assertTrue(all('commit_ns' not in x for x in self.post[1:-1]))
        self.assertTrue(all(x['observed_loop_value'] is None for x in self.post))
        self.assertTrue(all(x['readback_ns'] is None for x in self.post[::5]))

    def test_commit_return(self):
        rows=self.post[::5]
        self.assertEqual([r['commit_ns']for r in rows],[886369244,1233054142])
        self.assertEqual([r['header_ns']for r in rows],[206146857,204751820])
        self.assertEqual([r['header_commit_overlap_ns']for r in rows],[201268429,199149093])
        self.assertEqual([r['commit_after_header_ns']for r in rows],[685100815,1033905049])
        self.assertEqual([r['frame_bytes']for r in rows],[9,9])
        self.assertTrue(all(r['commit_minus_server_limit_ns']>0 and r['final_write_result']=='io'for r in rows))

    def test_archive_identity(self):
        with self.assertRaisesRegex(ValueError,'original archive'):
            V['unpack']('177',self.arc['179'],self.rc['seals']['177'])


if __name__=='__main__':
    unittest.main(verbosity=2)
