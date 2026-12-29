"""Check original receipts and the bounds of the conclusions with in-memory copies."""
import copy
import json
import runpy
import unittest
from pathlib import Path

D=Path(__file__).resolve().parent
V=runpy.run_path(str(D/'verify.py'))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data,cls.refs,cls.inc,cls.runs,cls.archives=V['load']()
        cls.result=V['assess'](cls.data,cls.refs,cls.inc,cls.runs,cls.archives)

    def test_file_report(self):
        self.assertEqual(self.result,json.loads((D/'result.json').read_bytes()))

    def test_original_file(self):
        full=self.data['raw'][V['BATCH']]+self.inc['170']
        self.assertEqual(V['oid']('blob',full.encode()),'163f7665f7ec1216ed112eef6e81ec6889e5b652')
        self.assertEqual(V['sha'](full.encode()),'93fc3adb71a312c0ddd5d6e58009b482825d42780e537f8bda8b51012a61dd87')
        self.assertIn('count.is_multiple_of',full.splitlines()[2034])

    def test_failed_assertion_preserved(self):
        prior=self.result['by_run']['170']
        self.assertEqual([prior['outer_exit'],prior['terminal'],prior['passed'],prior['total']],[0,101,6,7])
        self.assertEqual(prior['cases'][1]['exit'],101)
        self.assertEqual(prior['cases'][1]['invocation_elapsed_ns'],10132436367)
        self.assertEqual(prior['cases'][1]['log_sha256'],'821c52f7c8bb626c833e44f5145542a902bd32b5e18830fba05dbf57448872b6')
        self.assertIsNone(prior['commit'])
        self.assertIsNone(self.result['failure']['observed_count'])
        self.assertIsNone(self.result['failure']['observed_read_phase'])

    def test_independent_releases(self):
        self.assertNotEqual(self.runs['170']['tree'],self.runs['174']['tree'])
        self.assertEqual(self.runs['170']['checkpoints'][0],self.runs['174']['checkpoints'][0])
        self.assertEqual(self.runs['174']['tree'],self.runs['176']['checkpoints'][0])
        self.assertEqual(self.result['tree'],V['ANCHOR']['176'][1])

    def test_parent_identity(self):
        refs=copy.deepcopy(self.refs)
        refs['resume174']['published']['ancestor']=V['ANCHOR']['170'][1]
        with self.assertRaisesRegex(ValueError,'published parent'):
            V['binding'](self.data,refs,self.inc,self.runs)

    def test_appended_source(self):
        inc=dict(self.inc)
        inc['176']+='\n'
        with self.assertRaisesRegex(ValueError,'tested file 176'):
            V['binding'](self.data,self.refs,inc,self.runs)

    def test_historical_reference(self):
        refs=copy.deepcopy(self.refs)
        refs['previous']['raw']='0'*64
        with self.assertRaisesRegex(ValueError,'prior evidence'):
            V['binding'](self.data,refs,self.inc,self.runs)

    def test_different_old_predicate(self):
        inc=dict(self.inc)
        inc['170']=self.inc['174']
        with self.assertRaisesRegex(ValueError,'only two changes'):
            V['semantics'](self.data,inc)

    def test_exact_ranges(self):
        g=self.result['groups']
        self.assertEqual([x['refused']for x in g],[[32,40],[64,72]])
        self.assertEqual([x['original_whole_model_assertion'] for x in g],[True,False])
        self.assertEqual([x['whole_model_remainder']for x in g],[0,7])
        self.assertEqual(g[1]['resume'][-1],[120,127])
        for item in g:
            actual=[i for start,end in item['resume'] for i in range(start,end)]
            self.assertEqual(actual,list(range(item['boundary'],item['model'])))

    def test_live_budget_never_reset(self):
        inc=dict(self.inc)
        inc['176']=inc['176'].replace('verify(&cold, 64);','let end=deadline(); verify(&cold, 64);')
        with self.assertRaisesRegex(ValueError,'live deadline'):
            V['semantics'](self.data,inc)

    def test_original_deadline_rejected_on_reopen(self):
        inc=dict(self.inc)
        for k in ('170','174'):
            inc[k]=inc[k].replace('refused(&resumed);','')
        with self.assertRaisesRegex(ValueError,'required refused'):
            V['semantics'](self.data,inc)

    def test_snapshot_kept(self):
        inc=dict(self.inc)
        inc['176']=inc['176'].replace('execute_batch("BEGIN")','execute_batch("END")')
        with self.assertRaisesRegex(ValueError,'required execute_batch'):
            V['semantics'](self.data,inc)

    def test_wal_content_retained(self):
        inc=dict(self.inc)
        inc['176']=inc['176'].replace('assert_eq!(fs::read(&wal).unwrap(), committed);','',1)
        with self.assertRaisesRegex(ValueError,'required'):
            V['semantics'](self.data,inc)

    def test_late_busy_does_not_qualify(self):
        inc=dict(self.inc)
        inc['176']=inc['176'].replace('refused < end','refused >= end')
        with self.assertRaisesRegex(ValueError,'required refused'):
            V['semantics'](self.data,inc)

    def test_exact_invocation_count(self):
        self.assertEqual([self.result[x]for x in ('invocations','successful_invocations','distinct_selectors')],[22,21,8])
        self.assertEqual(self.result['occurrences'][V['BUSY']],['176'])
        self.assertEqual([len(v)for k,v in self.result['occurrences'].items()if k!=V['BUSY']],[3]*7)
        self.assertEqual(self.result['explicit_expiry_runs'],6)

    def test_actual_busy_case(self):
        newest=self.result['by_run']['176']
        first=newest['cases'][0]
        self.assertEqual([first['seconds'],first['invocation_elapsed_ns'],first['exit']],['0.17',214352767,0])
        self.assertFalse(first['explicit_ignored'])
        self.assertEqual([x['index']for x in newest['cases'] if x['explicit_ignored']],[1,2])

    def test_physical_item(self):
        rec=self.runs['176']
        calls,logs=V['parse']('176',rec,self.archives['176'])
        calls[0]['sha256']=self.runs['174']['binary_sha256']
        with self.assertRaisesRegex(ValueError,'physical executable'):
            V['observed']('176',rec,calls,logs)

    def test_real_ignored_selector_flags(self):
        rec=self.runs['174']
        calls,logs=V['parse']('174',rec,self.archives['174'])
        calls[0]['argv'].remove('--ignored')
        with self.assertRaisesRegex(ValueError,'exact flags'):
            V['observed']('174',rec,calls,logs)

    def test_wrapper_not_verdict(self):
        rec=copy.deepcopy(self.runs['170'])
        calls,logs=V['parse']('170',rec,self.archives['170'])
        rec['terminal']=0
        with self.assertRaisesRegex(ValueError,'wrapper vs test'):
            V['observed']('170',rec,calls,logs)

    def test_archive_separate(self):
        with self.assertRaisesRegex(ValueError,'untouched archive'):
            V['parse']('170',self.runs['170'],self.archives['174'])

    def test_full_logs(self):
        rec=self.runs['170']
        calls,logs=V['parse']('170',rec,self.archives['170'])
        logs[calls[1]['file']]=logs[calls[1]['file']][1:]
        with self.assertRaisesRegex(ValueError,'raw output'):
            V['observed']('170',rec,calls,logs)

    def test_lint_receipt(self):
        rec=copy.deepcopy(self.runs['176'])
        calls,logs=V['parse']('176',rec,self.archives['176'])
        rec['stages']['batches-lint'][0]=1
        with self.assertRaisesRegex(ValueError,'compile and lint'):
            V['observed']('176',rec,calls,logs)


if __name__=='__main__':
    unittest.main(verbosity=2)
