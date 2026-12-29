"""In-memory checks against the original experimental controls and outcomes."""
import copy
import csv
import io
import json
from pathlib import Path
import runpy
import unittest

D=Path(__file__).resolve().parent
V=runpy.run_path(str(D/'verify.py'))


class Journal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src,cls.rec,cls.arc,cls.seals=V['load']()
        cls.out=V['assess'](cls.src,cls.rec,cls.arc,cls.seals)
        cls.result=json.loads(cls.out['results.json'])
        cls.hosts=cls.result['hosts']
        cls.rog=cls.hosts['rog']
        cls.rows,cls.logs=V['unpack']('rog',cls.arc['rog'],cls.seals['rog'])
        cls.cases=V['observed']('rog',cls.rec['rog'],cls.rows,cls.logs)
        cls.wire=V['network']('rog',cls.cases,cls.logs)
        cls.desk=cls.hosts['desktop']
        cls.drows,cls.dlogs=V['unpack']('desktop',cls.arc['desktop'],cls.seals['desktop'])
        cls.dcases=V['observed']('desktop',cls.rec['desktop'],cls.drows,cls.dlogs)
        cls.dwire=V['network']('desktop',cls.dcases,cls.dlogs)

    def test_offline(self):
        for name,data in self.out.items():
            self.assertEqual((D/name).read_text(),data)

    def test_tree_and_scope(self):
        self.assertFalse(self.result['production_activation'])
        self.assertEqual(self.result['parent_tree'],'bfe65a15dbffd956c818c689b3d6ba99cdd0276f')
        self.assertEqual(self.result['scratch_tree'],'1ce7a71f52cb8c0de194a5fa8e92a5875d2df254')
        self.assertEqual(self.out['experiment.patch'].count('--- a/'),2)
        self.assertEqual(self.out['experiment.patch'].count('+++ b/'),2)

    def test_bound_directory(self):
        src=copy.deepcopy(self.src)
        src['raw']['formatted']=src['raw']['draft']
        with self.assertRaisesRegex(ValueError,'tested tree'):
            V['source'](src)

    def test_bound_preflight(self):
        rec=copy.deepcopy(self.rec['rog'])
        rec['stages']['first-lint'][0]=1
        with self.assertRaisesRegex(ValueError,'build and lint'):
            V['control'](self.src,rec)

    def test_no_changed_journal_environment(self):
        rec=copy.deepcopy(self.rec['rog'])
        rec['controls']=[c for c in rec['controls']if 'TC_LAB_JOURNAL' not in c]
        with self.assertRaisesRegex(ValueError,'arm configuration'):
            V['control'](self.src,rec)

    def test_original_artifact(self):
        with self.assertRaisesRegex(ValueError,'fixed archive'):
            V['unpack']('rog',self.arc['rog']+b'\n',self.seals['rog'])

    def test_complete_seal(self):
        with self.assertRaisesRegex(ValueError,'seal'):
            V['unpack']('rog',self.arc['rog'],self.seals['rog'].strip())

    def test_mode_order(self):
        self.assertEqual([x['mode']for x in self.cases[:8]],['delete','wal','wal','delete']*2)
        self.assertEqual(sum(x['mode']=='wal' for x in self.cases),13)
        self.assertEqual([x['index']for x in self.cases if x['mode']=='delete'],list(range(13)))
        rows=self.rows.copy()
        rows[0],rows[1]=rows[1],rows[0]
        with self.assertRaisesRegex(ValueError,'schedule'):
            V['observed']('rog',self.rec['rog'],rows,self.logs)

    def test_identical_binary_per_device(self):
        for host in self.hosts:
            rows,_=V['unpack'](host,self.arc[host],self.seals[host])
            self.assertEqual({x['sha256']for x in rows},{self.rec[host]['binary']})

    def test_executable_substitution(self):
        rows=copy.deepcopy(self.rows)
        rows[0]['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'executable'):
            V['observed']('rog',self.rec['rog'],rows,self.logs)

    def test_log_lengths(self):
        logs=self.logs.copy()
        logs['wal-test-9.log']=logs['wal-test-9.log'][1:]
        with self.assertRaisesRegex(ValueError,'log'):
            V['observed']('rog',self.rec['rog'],self.rows,logs)

    def test_roster_and_real_ignored(self):
        self.assertEqual([x['label']for x in self.rows if '--ignored' in x['argv']],['wal-test-11','delete-test-11'])
        self.assertEqual(sum(x['child_runs']for x in self.cases),4)
        self.assertEqual([x['index']for x in self.cases if x['child_runs']],[11,11])

    def test_retained_failures(self):
        self.assertEqual(self.rec['rog']['outer_exit'],0)
        self.assertEqual([self.rog[k] for k in ('passed','total','terminal')],[23,26,101])
        self.assertEqual(self.rog['modes']['delete']['failures'],[])
        self.assertEqual(self.rog['modes']['wal']['failures'],[2,5,9])
        self.assertEqual([x['order']for x in self.cases if x['exit']],[5,10,18])

    def test_deadline_is_not_an_elapsed_measure(self):
        failed=self.rog['modes']['wal']['reader_assertions']
        self.assertEqual([x['invocation_ns']for x in failed],[31832140,64092924,15693458])
        self.assertEqual([x['budget_ns']for x in failed],[100000000,100000000,50000000])
        self.assertTrue(all(x['outer_duration_below_budget']for x in failed))
        self.assertEqual([x['index']for x in failed],[2,5,9])

    def test_owner_and_writer(self):
        for arm in ('delete','wal'):
            c=self.rog['modes'][arm]['categories']
            self.assertEqual([c[k]['passed']for k in ('owner','other_writer','network','confirmed_clock')],[2,2,3,1])
            self.assertEqual(c['deferred_reader']['passed'],0 if arm=='wal'else 3)

    def test_per_file_bytes(self):
        wal=V['sizes']('rog','wal',self.logs['wal-test-0.log'])
        delete=V['sizes']('rog','delete',self.logs['delete-test-0.log'])
        self.assertEqual([s['total_bytes']for s in delete],[16384]*4)
        self.assertEqual([s['db_bytes']for s in wal],[4096,4096,4096,16384])
        self.assertEqual([s['shm_bytes']for s in wal],[32768]*4)
        self.assertEqual([s['wal_bytes']for s in wal],[16512,28872,37112,0])
        self.assertEqual([s['total_bytes']for s in wal],[53376,65736,73976,49152])
        self.assertEqual([s['wal_frame_slots']for s in wal],[4,7,9,None])

    def test_no_peak_upper_bound(self):
        self.assertEqual(self.result['main_file_bound_bytes'],16777216)
        self.assertFalse(self.result['main_file_limit_includes_sidecars'])
        self.assertIsNone(self.result['sidecar_peak_upper_bound'])

    def test_cross_namespace_samples(self):
        with self.assertRaisesRegex(ValueError,'journal captures'):
            V['sizes']('rog','wal',self.logs['delete-test-0.log'])

    def test_snapshot_shortening(self):
        raw=self.logs['wal-test-0.log'].replace('37112','37111')
        with self.assertRaisesRegex(ValueError,'geometry'):
            V['sizes']('rog','wal',raw)

    def test_all_announcement_observations(self):
        self.assertEqual(len(self.wire),10)
        self.assertTrue(all(x['response_bytes']==41 for x in self.wire))
        self.assertEqual(sum('fixture_value' in x for x in self.wire),8)
        self.assertEqual([x['capture']for x in self.wire if x['mode']=='wal' and x['index']==11],[0,1])

    def test_stage_visibility(self):
        for x in self.wire:
            self.assertEqual(x['commit_ns'],x['commit_end_at']-x['commit_start_at'])
            self.assertEqual(x['readback_ns'],x['readback_begin_ns']+x['readback_body_ns']+x['readback_commit_ns'])
            self.assertEqual(x['header_ns'],x['header_end_at']-x['header_start_at'])

    def test_paired_small_sample(self):
        self.assertEqual(self.rog['complete_pair_count'],5)
        metric=self.rog['wal_minus_delete_shared_success']
        self.assertEqual([metric[x]['negative']for x in ['exchange_ns','header_ns','commit_ns','readback_ns']],[5,5,5,4])
        self.assertEqual([metric[x]['median']for x in ['exchange_ns','header_ns','commit_ns','readback_ns']],[-4306474,-4373931,-4070804,-37060])

    def test_partial_result_not_a_pair(self):
        sample=copy.deepcopy(self.wire)
        sample[0]['last_stage']='reply_header'
        self.assertEqual(len(V['contrast'](sample)),4)

    def test_one_row_per_outer_process(self):
        records=list(csv.DictReader(io.StringIO(self.out['tests.csv'])))
        self.assertEqual(len(records),26*len(self.rec))
        self.assertEqual(len({(x['host'],x['label'])for x in records}),len(records))

    def test_separate_artifacts(self):
        self.assertEqual(set(self.hosts),{'desktop','rog'})
        self.assertNotEqual(self.desk['physical_sha256'],self.rog['physical_sha256'])
        self.assertEqual(self.rec['desktop']['roster'],self.rec['rog']['roster'])
        self.assertEqual([r['argv']for r in self.drows],[r['argv']for r in self.rows])

    def test_desktop_failure_groups(self):
        self.assertEqual(self.rec['desktop']['outer_exit'],0)
        self.assertEqual([self.desk[k] for k in ('passed','total','terminal')],[17,26,101])
        self.assertEqual(self.desk['modes']['delete']['failures'],[10,11,12])
        self.assertEqual(self.desk['modes']['wal']['failures'],[2,5,9,10,11,12])
        for arm in ('delete','wal'):
            groups=self.desk['modes'][arm]['categories']
            self.assertEqual([groups[k]['passed']for k in ('owner','other_writer','network','confirmed_clock')],[2,2,0,1])
            self.assertEqual(groups['deferred_reader']['passed'],0 if arm=='wal'else 3)

    def test_desktop_readers(self):
        counters=self.desk['modes']['wal']['reader_assertions']
        self.assertEqual([x['index']for x in counters],[5,9])
        self.assertEqual([x['invocation_ns']for x in counters],[1318328986,2638707814])
        self.assertTrue(all(not x['outer_duration_below_budget']for x in counters))
        row,=self.result['snapshots']
        self.assertEqual([row[k]for k in ('host','mode','index','exit','invocation_ns')],['desktop','wal',2,101,2625362935])
        self.assertEqual([row[k]for k in ('before_revision','observed_revision','before_sequence','observed_sequence','clock_delta')],[1,2,1,1,0])
        self.assertEqual(row['changed_columns'],['revision'])
        self.assertFalse(row['returned_ok_under_reader_assertion'])
        self.assertIsNone(row['independent_reopen'])

    def test_snapshot_pair_needed(self):
        incomplete=self.dlogs['wal-test-2.log'].replace('right:','unavailable:')
        with self.assertRaisesRegex(ValueError,'snapshot sides'):
            V['snapshot_detail'](incomplete)

    def test_both_hosts_size_series(self):
        raw=list(csv.DictReader(io.StringIO(self.out['sizes.csv'])))
        self.assertEqual(len(raw),16)
        def normalized(name):
            return [{k:v for k,v in row.items()if k!='host'}for row in raw if row['host']==name]
        self.assertEqual(normalized('rog'),normalized('desktop'))

    def test_no_desktop_complete_pairs(self):
        self.assertEqual(len(self.dwire),6)
        self.assertEqual(self.desk['complete_pair_count'],0)
        self.assertNotIn('wal_minus_delete_shared_success',self.desk)
        self.assertTrue(all(x['outer_exit']==101 and x['announcement']==1 for x in self.dwire))
        self.assertEqual([x['index']for x in self.dwire if x['last_stage']=='complete'],[10,11])
        self.assertEqual([x['exchange_ns']for x in self.dwire if x['last_stage']=='complete'],[97544821,149298277])
        self.assertEqual([x['readback_ns']for x in self.dwire if x['last_stage']=='complete'],[786623,559027])

    def test_desktop_delete_deadline(self):
        delete=[r for r in self.dwire if r['mode']=='delete']
        self.assertEqual([r['commit_ns']for r in delete],[650783461,911399880,1328434772])
        self.assertEqual([r['exchange_ns']for r in delete],[205899007,206336763,205046278])
        for r in delete:
            self.assertEqual([r[k]for k in ('response_bytes','readback_ns','frame_bytes','final_write_result')],[0,None,9,'io'])
            self.assertGreater(min(r['commit_minus_caller_limit_ns'],r['commit_minus_server_limit_ns']),0)

    def test_separate_followup_queries(self):
        q=self.result['followup_failures']
        self.assertEqual([r['index']for r in q],[10,11])
        self.assertEqual([r['kind']for r in q],[1,1])
        self.assertEqual([r['exchange_ns']for r in q],[205406173,204921903])
        self.assertEqual([r['server_commit_ns']for r in q],[297906743,521617778])
        self.assertEqual([r['clock_cas_ns']for r in q],[112036,66423])
        self.assertEqual([r['commit_minus_server_limit_ns']for r in q],[49215748,272379174])
        self.assertEqual([r['server_readback_ns']for r in q],[None,None])
        self.assertTrue(all(r['server_write']=='TimedOut' and r['response_bytes']==0 and r['server_frame_bytes']==9 for r in q))
        self.assertEqual([r['header_commit_overlap_ns']for r in q],[198818745,None])
        self.assertEqual(q[0]['retained_identities'],0)
        self.assertIsNone(q[1]['caller_deadline_at'])
        self.assertEqual([q[1][k]for k in ('expected_bytes','expected_validations','actual_validations')],[345,1,0])
        self.assertEqual(len(list(csv.DictReader(io.StringIO(self.out['queries.csv'])))),2)

    def test_server_finished_after_client(self):
        r,=[r for r in self.dwire if r['mode']=='wal' and r['index']==12]
        self.assertEqual([r[k]for k in ('exchange_ns','header_ns','commit_ns','readback_ns')],[204425975,203877705,245008885,610364])
        self.assertEqual([r[k]for k in ('commit_after_header_ns','commit_minus_caller_limit_ns','commit_minus_server_limit_ns')],[47703983,51966485,-2686256])
        self.assertEqual([r[k]for k in ('response_bytes','frame_bytes','final_write_result','final_write_remaining_ns')],[0,41,'ok',1774949])


if __name__=='__main__':
    unittest.main(verbosity=2)
