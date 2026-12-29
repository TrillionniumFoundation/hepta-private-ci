"""Evidence checks only. No native workload."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify as v


class Evidence(unittest.TestCase):
    def setUp(self):
        self.archive=v.decode()
        self.rows,self.logs,_=v.unpack('first175.zb64',v.REPORT)

    def test_complete(self):
        summary=v.verify()
        self.assertEqual((summary['native']['passed'],summary['native']['total']),(12,13))
        self.assertFalse(summary['release_ready'])

    def test_terminal_distinct_from_h(self):
        r=self.archive['observations']
        self.assertEqual(r['exit'],0)
        r['output']=r['output'].replace('terminal 101 ','terminal 0 ')
        with self.assertRaisesRegex(ValueError,'terminal mismatch'):
            v.outer(self.archive,self.rows,self.logs)

    def test_all_markers_on_restart(self):
        lines=v.announcements(self.logs['first-test-11.log'])
        self.assertEqual([x['local_ordinal']for x in lines],[1,1])
        self.assertEqual([x['call_in_output']for x in lines],[1,2])
        self.assertEqual([x['bytes']for x in lines],[41,41])

    def test_no_unknown_server_claim(self):
        d=v.native(self.archive)
        self.assertIsNone(d['server_175_commit'])
        self.assertEqual(d['client_exchange_175'][2][0]['excess_over_200ms_ns'],8273092)

    def test_original_number_and_hash(self):
        self.rows[0]['output_sha256']='a'*64
        with self.assertRaisesRegex(ValueError,'actual run excerpts'):
            v.outer(self.archive,self.rows,self.logs)

    def test_early_sql_is_not_early_publication(self):
        d=v.doc('sqlite.json')
        d['early_prepare']['prepares_at_open'][2]['steps']=1
        with self.assertRaisesRegex(ValueError,'premature steps'):
            v.sqlite(d)

    def test_count_lifecycle(self):
        d=v.doc('sqlite.json')
        d['early_prepare']['tracked_plan_compiles']=0
        with self.assertRaisesRegex(ValueError,'full lifecycle'):
            v.sqlite(d)

    def test_historical_late_commit_not_early_read(self):
        results=v.historical(self.archive)['archived_announcements']
        late=[r for r in results if r['announcement']=='io']
        self.assertEqual(len(late),3)
        self.assertTrue(all(not r['readback_entered'] and r['commit_result']=='ok' and
                            r['commit_end_minus_client_return_ns']>0 for r in late))

    def test_historical_status_cannot_be_relabelled(self):
        d=self.archive['older_events']
        key=next(iter(d))
        d[key]=[s.replace('stage=directory_write_commit outcome=ok',
                          'stage=directory_write_commit outcome=io')for s in d[key]]
        with self.assertRaisesRegex(ValueError,'trace arithmetic'):
            v.historical(self.archive)

    def test_transport_binding(self):
        a=self.archive['code']
        a['transport.rs']=a['transport.rs'].replace('response.as_ref().err()', 'changed')
        with self.assertRaisesRegex(ValueError,'transport.rs'):
            v.scope(self.archive)


if __name__=='__main__':
    unittest.main()
