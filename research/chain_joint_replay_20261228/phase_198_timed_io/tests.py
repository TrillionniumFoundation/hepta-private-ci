"""Regression tests over sealed observations only."""
import copy
import csv
import io
import json
from pathlib import Path
import runpy
import unittest


D=Path(__file__).resolve().parent
V=runpy.run_path(str(D/'verify.py'))


class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records,cls.logs=V['combined']()
        cls.cases,cls.events,cls.threads,cls.batches=V['analyse'](cls.records,cls.logs)
        cls.outputs=V['compute']()
        cls.report=json.loads(cls.outputs['result.json'])

    def test_all_original_records(self):
        V['verify_files']()
        for path,value in self.outputs.items():
            self.assertEqual((D/path).read_text(),value)
        self.assertEqual(len(self.cases),24)
        self.assertEqual(len(self.logs),24)

    def test_exact_layout(self):
        self.assertEqual(''.join(x['arm']for x in self.cases[::3]),'ABBABAAB')
        self.assertEqual([x['index']for x in self.cases],[10,11,12]*8)
        self.assertEqual([x['slot']for x in self.cases[::3]],['11','12','13','14','21','22','23','24'])
        self.assertEqual(len({r['binary']for r in self.records}),1)
        self.assertEqual({r['device']for r in self.records},{'ext4 259:2'})

    def test_original_flags(self):
        self.assertEqual(len([x for x in self.records if x['trace']]),12)
        for x in self.records:
            self.assertEqual('--ignored'in x['argv'],x['index']==11)
            self.assertEqual(x['argv'][1:4],['--exact','--nocapture','--test-threads=1'])
            if x['arm']=='A':
                self.assertNotIn('syncs',x)
                self.assertNotIn('flags',x)
            else:
                self.assertEqual(x['flags'],['-ff','-qq','-ttt','-T','-y','-e','trace=fsync,fdatasync','-e','signal=none'])

    def test_first_slot(self):
        self.assertEqual([x['first_failed_kind']for x in self.cases[:3]],[2,2,1])
        self.assertEqual([x['completed_announcements']for x in self.cases[:3]],[0,0,2])
        self.assertEqual([x['completed_queries']for x in self.cases[:3]],[0,0,0])
        self.assertEqual(self.cases[2]['rejected_bootstraps'],2)
        self.assertEqual(self.cases[2]['failure_location'],'548:6')

    def test_second_query_budget_overlaps_first_commit(self):
        first,second=[x for x in self.events if x['name']=='base-12' and x.get('kind')==1]
        self.assertEqual([first['commit_ns'],second['commit_ns']],[1548350676,260011118])
        self.assertEqual([first['exchange_ns'],second['exchange_ns']],[207591313,207908532])
        self.assertEqual(second['previous_commit_overlap_ns'],199999100)
        self.assertEqual(second['previous_commit_overlap_ns'],second['caller_limit_at']-second['caller_start_at'])
        self.assertEqual(second['server_start_minus_caller_limit_ns'],1141765331)
        self.assertEqual(second['caller_room_at_commit_ns'],-1142309493)
        self.assertEqual(second['previous_commit_to_server_request_ns'],124826)
        self.assertLess(first['commit_start_at'],second['caller_start_at'])
        self.assertGreater(first['commit_end_at'],second['caller_end_at'])

    def test_observation_is_local(self):
        for x in self.events:
            if x.get('process')=='consumer':
                self.assertNotIn('caller_limit_at',x)
                self.assertNotIn('previous_commit_overlap_ns',x)
        self.assertFalse(self.report['causal_effect_identified'])
        self.assertFalse(self.report['production_activation'])

    def test_original_first_AB_clocks(self):
        self.assertEqual([x['commit_ns']for x in self.events[:6]],
                         [931880155,551689568,65152781,84427276,1548350676,260011118])
        self.assertEqual([x['sum_ns']for x in self.batches[:8]],
                         [48225000,41346000,32165000,34100000,33872000,33175000,33621000,30952000])

    def test_first_successful_restart(self):
        restart=self.cases[4]
        self.assertEqual(restart['name'],'sync-11')
        self.assertEqual(restart['exit'],0)
        self.assertEqual(restart['child_runs'],2)
        self.assertEqual(restart['completed_announcements'],2)
        self.assertEqual(restart['completed_queries'],4)

    def test_trace_identity(self):
        row=copy.deepcopy(self.records[3])
        row['syncs'][0]['calls']+='\n'
        with self.assertRaisesRegex(ValueError,'sync hashes'):
            V['trace_calls'](row)

    def test_no_service_thread_inference_from_count_alone(self):
        row=copy.deepcopy(self.records[3])
        row['syncs']=[]
        with self.assertRaisesRegex(ValueError,'synchronous batch'):
            V['syncs'](row,[e for e in self.events if e['name']==row['name']])

    def test_only_four_part_syncs(self):
        for r in self.batches:
            self.assertEqual(r['sum_ns'],sum(r[k] for k in ('journal_first_ns','dir_ns','journal_second_ns','db_ns')))
            self.assertEqual(r['sum_ns']+r['residual_ns'],r['commit_ns'])
            self.assertLessEqual(r['sum_ns'],r['first_to_last_ns']+4000)
            self.assertLessEqual(r['first_to_last_ns'],r['commit_ns']+4000)

    def test_distinguish_no_sync_from_missing_data(self):
        roles=[r for r in self.threads if r['role']=='server']
        self.assertEqual(sum(r['syncs']for r in roles),len(self.batches)*4)
        self.assertTrue(all(r['role']!='server' or r['other']==0 for r in self.threads))
        self.assertTrue(all(r['trace_sync_batches']is None for r in self.cases if r['arm']=='A'))

    def test_eight_separate_positions(self):
        self.assertEqual([p['passed']for p in self.report['positions']],[0,3,0,0,0,0,0,0])
        self.assertEqual([self.report['arms'][a]['passed']for a in ('A','B')],[0,3])
        self.assertEqual(sum(r['exit']==101 for r in self.cases),21)
        self.assertEqual([x['index']for x in self.cases if x['first_failed_kind']==1],[12,11])

    def test_reached_and_unreached(self):
        self.assertEqual(len(self.events),38)
        self.assertTrue(all(x['ordered_match'] and x['commit_observed']for x in self.events))
        self.assertEqual(sum(c['never_reached_query']for c in self.cases),19)
        self.assertEqual(sum(x['kind']==2 for x in self.events),27)
        self.assertEqual(sum(x['kind']==1 for x in self.events),11)
        self.assertEqual(sum(x['readback_completed']for x in self.events),16)
        self.assertEqual(sum(x['directory_result']=='absolute_deadline'for x in self.events),22)
        self.assertEqual(sum(x.get('commit_minus_caller_limit_ns',0)>0 for x in self.events),21)
        self.assertTrue(all(x['commit_result']=='ok'for x in self.events))

    def test_queried_child_did_not_restart(self):
        first,query=[e for e in self.events if e['name']=='23-base-11']
        self.assertEqual([first['received'],first['exchange_ns']],[41,165395253])
        self.assertEqual([query['received'],query['exchange_ns'],query['commit_ns']],[0,206807863,1418619389])
        self.assertEqual(query['process'],'consumer')
        self.assertNotIn('caller_limit_at',query)
        self.assertIn('received_response_bytes: 345, record_validation_attempts: 1',self.logs['23-base-11'])
        self.assertIn('received_response_bytes: 0, record_validation_attempts: 0',self.logs['23-base-11'])

    def test_selective_count(self):
        self.assertEqual([sum(t['role']==k for t in self.threads) for k in ('server','fixture_open','other_fixture_work')],[13,12,14])
        self.assertEqual(len(self.batches),17)
        self.assertEqual(sum(x['syncs']for x in self.threads),1022)
        self.assertEqual(sum(x['syncs']for x in self.threads if x['role']=='server'),68)
        self.assertTrue(all(x['arm']=='B'for x in self.events if x['floor_reuse']))
        self.assertEqual(sum(x['floor_reuse']for x in self.events),5)
        self.assertTrue(all(x['readback_completed']for x in self.events if x['floor_reuse']))

    def test_transaction_outcomes(self):
        failure=self.report['serving_sync_B']['absolute_deadline']
        success=self.report['serving_sync_B']['ok']
        self.assertEqual([failure[k]for k in ('over_200ms','over_250ms','any_individual_over_200ms','residual_over_200ms')],[9,9,8,3])
        self.assertEqual(failure['sum_ns'],dict(minimum=361773000,maximum=1858631000,median=911174000,n=9))
        self.assertEqual(success['sum_ns'],dict(minimum=30952000,maximum=48225000,median=33746500,n=8))
        self.assertEqual(failure['longest_count'],dict(journal_first=0,journal_second=4,db=2,dir=3))
        self.assertEqual(failure['sync_share_ppm'],dict(minimum=636726,maximum=930153,median=877377,n=9))

    def test_roles_observed(self):
        for x in self.events:
            if x['last_stage']=='reply_header':
                self.assertIn('WouldBlock',x['error'])
                self.assertEqual(x['received'],0)
                self.assertEqual(x['final_write_result'],'io')
                self.assertGreater(x['commit_minus_server_limit_ns'],0)
                self.assertFalse(x['readback_completed'])


if __name__=='__main__':
    unittest.main(verbosity=2)
