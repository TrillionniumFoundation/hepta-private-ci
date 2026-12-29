"""Offline checks for the retained ai395 run. Does not invoke Cargo or any host."""
import copy
import csv
import io
import json
from pathlib import Path
import runpy
import unittest

D=Path(__file__).resolve().parent
V=runpy.run_path(str(D/'verify.py'))


class Run(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src=V['archived']()
        cls.rec=V['controller'](cls.src)
        cls.rows,cls.logs=V['unpack']()
        cls.out=V['recompute']()
        cls.result=json.loads(cls.out['result.json'])
        cls.wire=list(csv.DictReader(io.StringIO(cls.out['announcements.csv'])))
        cls.cases=list(csv.DictReader(io.StringIO(cls.out['tests.csv'])))

    def test_original_files(self):
        V['verify_files']()
        for name,value in self.out.items():
            self.assertEqual((D/name).read_text(),value)

    def test_trees(self):
        self.assertEqual(self.rec['roots'],['bfe65a15dbffd956c818c689b3d6ba99cdd0276f']+
                         ['1ce7a71f52cb8c0de194a5fa8e92a5875d2df254']*4)
        self.assertEqual(self.result['blob'],'451c837f089f2612f12004490f88cbedc87a1718')
        self.assertEqual(self.result['source'],'db73cd192f57f1ed6e9f98d14e9fa1b15deb5087')

    def test_checkout(self):
        self.assertEqual(V['obtained'](),'ext4 259:2')
        self.assertEqual(self.result['mount_observations'],28)
        self.assertFalse(self.result['same_host_volume_comparison'])
        self.assertFalse(self.result['production_activation'])
        self.assertIsNone(self.result['independent_operator'])

    def test_unchanged_experiment(self):
        src=copy.deepcopy(self.src)
        src['raw']['formatted']=src['raw']['draft']
        with self.assertRaisesRegex(ValueError,'tested tree'):
            V['P']['source'](src)

    def test_binary(self):
        self.assertEqual(self.result['binary'],'6d881c8dd86aa6c6be29cc95d826ea55d6455c7ff1343cc16a3053a310967970')
        self.assertEqual(self.result['roster'],'aff7c61c74e6fd05be77b8ce28ecfb69e72ab255584fac8cf262c229f2426145')
        self.assertEqual({r['sha256']for r in self.rows},{self.result['binary']})
        self.assertEqual(self.rec['size'],1002)

    def test_schedule(self):
        self.assertEqual(len(self.rows),26)
        self.assertEqual([x['mode']for x in self.cases],['delete','wal','wal','delete']*6+['delete','wal'])
        self.assertEqual([x['label']for x in self.rows if '--ignored' in x['argv']],['wal-test-11','delete-test-11'])
        self.assertTrue(all(x['argv'][1:4]==['--exact','--nocapture','--test-threads=1']for x in self.rows))

    def test_exit_information(self):
        self.assertEqual(self.result['outer_exit'],0)
        self.assertEqual(self.result['terminal'],101)
        self.assertEqual(sum(row['exit']=='0'for row in self.cases),self.result['successful'])
        self.assertTrue(all(x[0]==0 for x in self.rec['stages'].values()))

    def test_invocation_order(self):
        rows=self.rows.copy()
        rows[0],rows[1]=rows[1],rows[0]
        with self.assertRaisesRegex(ValueError,'schedule'):
            V['observed']('ai395',self.rec,rows,self.logs)

    def test_log_length(self):
        logs=self.logs.copy()
        logs['wal-test-5.log']=logs['wal-test-5.log'][1:]
        with self.assertRaisesRegex(ValueError,'log'):
            V['observed']('ai395',self.rec,self.rows,logs)

    def test_retained_failure(self):
        rec=copy.deepcopy(self.rec)
        rec['codes'][5]=0
        with self.assertRaisesRegex(ValueError,'outcome'):
            V['observed']('ai395',rec,self.rows,self.logs)

    def test_sizes(self):
        sizes=list(csv.DictReader(io.StringIO(self.out['sizes.csv'])))
        self.assertEqual([int(r['total_bytes']) for r in sizes],[16384]*4+[53376,65736,73976,49152])
        self.assertEqual([int(r['wal_bytes'])for r in sizes[4:]],[16512,28872,37112,0])

    def test_failures(self):
        self.assertEqual(self.result['successful'],17)
        self.assertEqual(self.result['modes']['delete']['failures'],[10,11,12])
        self.assertEqual(self.result['modes']['wal']['failures'],[2,5,9,10,11,12])
        self.assertEqual(sum(x['exit']=='101'for x in self.cases),9)
        self.assertEqual(self.result['shared_successes'],0)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(self.out['paired.csv'])))),0)

    def test_query_snapshot(self):
        q,p=self.result['snapshots']
        self.assertEqual([q['index'],p['index']],[2,5])
        self.assertEqual(q['changed_columns'],['revision'])
        self.assertEqual([q[k]for k in ('observed_revision','observed_sequence','clock_delta')],[2,1,0])
        for row in (q,p):
            self.assertEqual([row['before_revision'],row['before_sequence']],[1,1])
            self.assertTrue(row['left_row_matches_wire'] and row['right_row_matches_wire'])
            self.assertFalse(row['returned_ok_under_reader_assertion'])
            self.assertIsNone(row['independent_reopen'])

    def test_publication_snapshot(self):
        q,p=self.result['snapshots']
        self.assertEqual(p['changed_columns'],['revision','sequence','wire','digest'])
        self.assertEqual([p[k]for k in ('observed_revision','observed_sequence','clock_delta')],[2,2,0])
        self.assertEqual(p['failure_location'],'directory.rs:712:5')
        self.assertEqual(p['refusal_category'],'absolute_deadline_or_database_busy')

    def test_same_second(self):
        item,=[x for x in self.cases if x['label']=='wal-test-9']
        self.assertEqual(item['failure_location'],'directory.rs:801:22')
        self.assertEqual(item['returned_ok_under_reader_assertion'],'True')

    def test_announcement_only(self):
        self.assertEqual(len(self.wire),6)
        self.assertEqual({x['outer_exit']for x in self.wire},{'101'})
        success,=[x for x in self.wire if x['last_stage']=='complete']
        self.assertEqual(success['label'],'wal-test-11')
        self.assertEqual([int(success[k])for k in ('response_bytes','exchange_ns','commit_ns','readback_ns')],[41,165703896,158859969,287971])

    def test_timeout_results(self):
        failed=[x for x in self.wire if x['last_stage']=='reply_header']
        self.assertEqual(len(failed),5)
        self.assertEqual([int(x['commit_ns'])for x in failed if x['mode']=='delete'],[5865451092,2147143850,578388822])
        self.assertEqual([int(x['commit_ns'])for x in failed if x['mode']=='wal'],[455396763,919018050])
        for item in failed:
            self.assertEqual([item[k]for k in ('response_bytes','final_write_result','frame_bytes','readback_ns')],['0','io','9',''])
            self.assertGreater(min(int(item[k])for k in ('commit_minus_server_limit_ns','commit_minus_caller_limit_ns')),0)

    def test_query_in_separate_process(self):
        query,=list(csv.DictReader(io.StringIO(self.out['queries.csv'])))
        self.assertEqual(query['label'],'wal-test-11')
        self.assertEqual(query['child_caller'],'True')
        self.assertEqual([int(query[k])for k in ('exchange_ns','server_commit_ns','commit_minus_server_limit_ns')],
                         [201849385,771260755,521787938])
        self.assertEqual([query[k]for k in ('received','stage','server_readback','server_io_kind')],['0','reply_header','False','Some(TimedOut)'])
        strict=V['P']['followup_query']('ai395',11,self.logs['wal-test-11.log'])
        self.assertIsNone(strict['header_commit_overlap_ns'])
        self.assertEqual([strict[k]for k in ('expected_bytes','expected_validations','actual_validations')],[345,1,0])

    def test_stage_partition(self):
        rows=list(csv.DictReader(io.StringIO(self.out['stages.csv'])))
        self.assertEqual(len(rows),6)
        fractions=[int(x['commit_share_directory_ppm'])for x in rows]
        self.assertEqual([min(fractions),max(fractions)],[992305,999384])
        for row in rows:
            self.assertEqual(sum(int(row[k])for k in ('entry_to_lock_ns','lock_ns','lock_to_begin_ns','begin_immediate_ns',
                             'begin_to_cas_ns','clock_cas_ns','cas_to_commit_ns')),int(row['before_commit_ns']))
            self.assertEqual(max(0,int(row['commit_ns'])-int(row['caller_room_at_commit_ns'])),int(row['excess_ns']))


if __name__=='__main__':
    unittest.main(verbosity=2)
