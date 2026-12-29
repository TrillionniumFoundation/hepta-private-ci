"""Offline regression checks. Each mismatch is applied only to a transient copy."""
from pathlib import Path
import runpy
import unittest

m=runpy.run_path(str(Path(__file__).resolve().with_name('verify123.py')))


class Verify(unittest.TestCase):
    def setUp(self):
        self.meta,self.trace,self.jobs=m['inputs']()
        self.fresh=self.trace['cases']['native123fresh']
        self.revoke=self.trace['cases']['native123revoke']

    def reject(self):
        with self.assertRaises(ValueError):
            m['verify'](self.meta,self.trace,self.jobs)

    def test_real(self):
        result=m['verify'](self.meta,self.trace,self.jobs)
        self.assertEqual(result['passed'],2)
        self.assertEqual(result['cli_calls'],26)
        self.assertEqual(result['rev5_denial_tests'],1)
        self.assertIsNone(result['cases'][0]['revision5_denied_after_withdrawal'])
        self.assertIs(result['cases'][1]['revision5_denied_after_withdrawal'],True)

    def test_missing_programs(self):
        for k in list(self.trace['copies']):
            value=self.trace['copies'].pop(k)
            self.reject()
            self.trace['copies'][k]=value

    def test_separate_copy(self):
        self.trace['copies'][m['RETAINED']]['different_inode']=False
        self.reject()

    def test_independent_artifact_directory(self):
        self.trace['retained_in_115']=True
        self.reject()

    def test_stock_not_retained(self):
        self.trace['copies'][m['RETAINED']]=self.trace['copies'][m['STOCK']]
        self.reject()

    def test_duplicate_receipt(self):
        self.revoke['receiver']['report_sha256']=self.fresh['receiver']['report_sha256']
        self.reject()

    def test_prior_caller(self):
        self.fresh['caller']['raw_sha256']=self.fresh['baseline']['raw_sha256']
        self.reject()

    def test_control_denominator(self):
        self.fresh['caller']['filtered']=25
        self.reject()

    def test_prior_stable_digest(self):
        self.revoke['baseline']['stable_rows_sha256']=self.fresh['baseline']['stable_rows_sha256']
        self.reject()

    def test_no_substitution(self):
        self.fresh['caller']['markers']=self.revoke['caller']['markers']
        self.reject()

    def test_ordered_phases(self):
        for case in (self.fresh,self.revoke):
            rows=case['caller']['markers']
            for k in range(len(rows)):
                before=rows.pop(k)
                self.reject()
                rows.insert(k,before)

    def test_missing_commands(self):
        for case in (self.fresh,self.revoke):
            cmds=case['receiver']['commands']
            for k in list(cmds):
                before=cmds.pop(k)
                self.reject()
                cmds[k]=before

    def test_window(self):
        self.revoke['caller']['cooldown_ms']=300001
        self.reject()

    def test_incomplete_job(self):
        for key in self.jobs:
            self.jobs[key]['status']['output_complete']=False
            self.reject()
            self.jobs[key]['status']['output_complete']=True

    def test_archive_exit(self):
        self.jobs['fresh']['status']['exit_code']=1
        self.reject()

    def test_receiver_scope(self):
        self.fresh['receiver']['linked']['hepta_exit_verified']=True
        self.reject()

    def test_application_bytes(self):
        self.revoke['caller']['raw_bytes']+=1
        self.reject()


if __name__=='__main__':
    unittest.main()
