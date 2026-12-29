"""Regression checks against the pinned observations only. No runtime is invoked."""
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parent
m = runpy.run_path(str(ROOT/'verify115.py'))


class Source(unittest.TestCase):
    def test_phase_boundary(self):
        source,ref=m['precheck']()
        phases=source['expected_phases']
        self.assertEqual(len([s for s in phases if 'completed_journal=true' in s]),2)
        self.assertEqual(len([s for s in phases if 'reservation_held=true' in s]),1)
        self.assertFalse(any(s.startswith('B04_HISTORY ') for s in phases))
        self.assertEqual(ref['parent_revoked']['isolated_copy_exit'],0)

    def test_control_identity(self):
        old=m['read']('controls115.json')
        self.assertEqual(set(old),{'dispatch','revoked'})
        self.assertTrue(all(s['prior_criterion_passed'] and not s['stock_accepted'] for s in old.values()))
        self.assertEqual([(old[k]['prefix_recovered'],old[k]['prefix_worker_exit']) for k in ('dispatch','revoked')],
                         [(False,1),(True,0)])
        self.assertEqual(old['dispatch']['phase_count'],50)
        self.assertEqual(old['revoked']['phase_count'],69)


class Built(unittest.TestCase):
    def setUp(self):
        self.b=m['read']('build115.json')
        self.j=m['read']('build_runner115.json')
        self.r=m['precheck']()

    def test_five_accepted_programs(self):
        self.assertEqual(m['built'](self.b,self.j,*self.r)['artifacts'],5)

    def test_retained_not_included(self):
        self.b['binaries']['hepta-infer-worker-b04-retained']=self.r[1]['parent_binaries']['hepta-infer-worker-b04-retained']
        with self.assertRaises(ValueError):
            m['built'](self.b,self.j,*self.r)

    def test_no_preceding_test_program(self):
        name=self.r[1]['parent_test']
        self.b['binaries'][self.b['test']]=self.r[1]['parent_binaries'][name]
        with self.assertRaises(ValueError):
            m['built'](self.b,self.j,*self.r)

    def test_roster(self):
        self.j['records'].pop(8)
        with self.assertRaises(ValueError):
            m['built'](self.b,self.j,*self.r)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.b=m['read']('projection115.json')
        self.j=m['read']('caller_runner115.json')

    def reject(self):
        with self.assertRaises(ValueError):
            m['audit'](self.b,self.j)

    def test_actual(self):
        receipt=m['audit'](self.b,self.j)
        self.assertFalse(receipt['dispatch_prefix_recovered'])
        self.assertEqual(receipt['fresh_stock_reopens'],[3,5])
        self.assertTrue(receipt['completed_primary_output_equal'])
        self.assertEqual(receipt["withdrawn_source_denied"],[3,5])

    def test_publication_blobs(self):
        record=m['read']('remote115.json')
        record['files'][0]['head']=record['files'][0]['base']
        with self.assertRaises(ValueError):
            m['publication'](m['read']('source115.json'),m['read']('publication115.json'),record)

    def test_diagnostic_counts(self):
        observed=m['read']('warnings115.json')
        observed['115']['bins']['diagnostics']=0
        with self.assertRaises(ValueError):
            m['diagnostics'](observed,self.b['build'],self.b['caller'])

    def test_no_cross_case_timestamps(self):
        self.j['counterpart']['same_selected_rows']=False
        self.reject()

    def test_missing_events(self):
        rows=self.b['phases']['markers']
        for index in range(len(rows)):
            original=rows.pop(index)
            self.reject()
            rows.insert(index,original)

    def test_control_cannot_substitute(self):
        controls=m['read']('controls115.json')
        for control in controls.values():
            self.b['caller']['sha256']=control['caller_sha256']
            self.reject()

    def test_revocation_denominator(self):
        self.b['phases']['source_denied_after_revocations']=[3]
        self.reject()

    def test_dispatch_held(self):
        self.b['phases']['prefix_recovered']=True
        self.reject()

    def test_actual_host(self):
        self.b['phases']['retained_worker']=True
        self.reject()

    def test_no_unknown_stage(self):
        self.j['status']['output_durable']=False
        self.reject()

    def test_separate_exit(self):
        self.j['status']['exit_code']=1
        self.reject()

    def test_caller_length(self):
        self.b['caller']['bytes']+=1
        self.reject()

    def test_exchange_commands(self):
        actual=self.b['receiver']['commands']
        for k in list(actual):
            before=actual.pop(k)
            self.reject()
            actual[k]=before

    def test_real_previous_task(self):
        self.b['receiver']['linked']['task_submits']+=1
        self.reject()

    def test_active_depth(self):
        self.b['receiver']['linked']['task_depth']+=1
        self.reject()

    def test_separate_credit_boundary(self):
        self.b['phases']['first_capture']=True
        self.reject()


if __name__=='__main__':
    unittest.main()
