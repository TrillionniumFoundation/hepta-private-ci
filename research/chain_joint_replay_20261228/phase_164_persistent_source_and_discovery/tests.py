"""In-memory consistency tests for the original unmodified receipts."""
import copy
import json
import runpy
import unittest
from pathlib import Path

D=Path(__file__).resolve().parent
V=runpy.run_path(str(D/'verify.py'))


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data,cls.q,cls.files=V['envelope']()
        cls.patch,cls.out=V['assess'](cls.data,cls.q,cls.files)

    def test_computed_reports(self):
        self.assertEqual(self.patch,(D/'publication.patch').read_text())
        self.assertEqual(self.out,json.loads((D/'result.json').read_bytes()))

    def test_parent_only_changes_directory(self):
        data=copy.deepcopy(self.data)
        data['raw']['select154']=data['raw'][V['DIR']]
        with self.assertRaisesRegex(ValueError,'new blob'):
            V['source'](data,self.q['chain'])

    def test_parent_in_published_receipt(self):
        q=copy.deepcopy(self.q['chain'])
        q['steps'][1]['publication']['parent']=q['base'][0]
        with self.assertRaisesRegex(ValueError,'publication'):
            V['source'](self.data,q)

    def test_review_output(self):
        q=copy.deepcopy(self.q['chain'])
        q['steps'][1]['review_output']+=' '
        with self.assertRaisesRegex(ValueError,'review output'):
            V['source'](self.data,q)

    def test_published_format_binding(self):
        data=copy.deepcopy(self.data)
        data['raw']['batch157']+='\n'
        with self.assertRaisesRegex(ValueError,'new blob'):
            V['source'](data,self.q['chain'])

    def test_grouping(self):
        ranges=self.out['batch_behavior']['ranges_start_inclusive_end_exclusive']
        self.assertEqual((len(ranges['65']), len(ranges['128'])),(8,16))
        self.assertEqual((ranges['65'][-1],ranges['128'][-1]),([56,64],[120,127]))
        for n,groups in ranges.items():
            self.assertEqual([i for a,b in groups for i in range(a,b)],list(range(int(n)-1)))

    def test_common_deadline(self):
        raw=copy.deepcopy(self.data['raw'])
        raw['batch157']=raw['batch157'].replace('put_chunk_batch_with_deadline(batch, Some(end))',
                                                 'put_chunk_batch_with_deadline(batch, Some(deadline()))',1)
        with self.assertRaisesRegex(ValueError,'deadline sites'):
            V['semantics'](raw)

    def test_reopen_assertions(self):
        raw=copy.deepcopy(self.data['raw'])
        raw['batch157']=raw['batch157'].replace('(15, "source_batch", "8..16", 8)', '(15, "source_batch", "8..16", 0)')
        with self.assertRaisesRegex(ValueError,'diagnostic contract'):
            V['semantics'](raw)

    def test_missing_root_cause(self):
        prior=self.out['prior_failure']
        for field in ('complete_chunks','failed_range','elapsed_in_stage_ns','remaining_ns','cause'):
            self.assertIsNone(prior[field])
        self.assertEqual(prior['phase'],'later source batch')
        self.assertEqual(self.out['batch_behavior']['original_possible_later_positions'],22)

    def test_prior_failure_recorded(self):
        old=self.out['by_run']['149']
        self.assertEqual([old['outer_exit'],old['terminal'],old['passed'],old['total']],[0,101,28,29])
        self.assertEqual(old['cases'][23]['exit'],101)
        self.assertEqual(old['cases'][23]['invocation_elapsed_ns'],26386471043)

    def test_no_failure_relabeling(self):
        rec=copy.deepcopy(self.q['runs']['149'])
        rows,logs=V['parse'](rec,self.files[rec['file']])
        rec['terminal']=0
        with self.assertRaisesRegex(ValueError,'test result vs wrapper'):
            V['observation']('149',rec,rows,logs)

    def test_log_bytes(self):
        rec=self.q['runs']['157']
        rows,logs=V['parse'](rec,self.files[rec['file']])
        logs[rows[0]['file']]+=' '
        with self.assertRaisesRegex(ValueError,'original output'):
            V['observation']('157',rec,rows,logs)

    def test_controller_status(self):
        summary=self.out['summary']
        self.assertTrue(summary['same_roster_digest'])
        self.assertFalse(summary['same_executable_digest'])
        self.assertEqual((summary['capacity_passes_164'],summary['discovery_passes_164']),(2,9))
        r=self.q['runs']['164']
        self.assertEqual((r['state'],r['outer_exit'],r['terminal']),('succeeded',0,101))
        self.assertEqual(r['steps']['report-lint'][0],0)

    def test_same_tree_keeps_separate_executables(self):
        rec=self.q['runs']['164']
        rows,logs=V['parse'](rec,self.files[rec['file']])
        rows[0]['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'test executable'):
            V['observation']('164',rec,rows,logs)

    def test_selector_intersection(self):
        s=self.out['summary']
        self.assertEqual([s['new_tree_launches'],s['same_tree_overlap'],s['distinct_new_tree_selectors']],[22,5,17])
        rows,_=V['parse'](self.q['runs']['164'],self.files['report164.zb64'])
        self.assertEqual([i for i,r in enumerate(rows)if '--ignored' in r['argv']],[15])

    def test_fifth_group(self):
        row=self.out['by_run']['164']['cases'][1]
        self.assertEqual(row['exit'],101)
        detail=row['diagnostic']
        self.assertEqual((detail['phase'],detail['complete'],detail['model']),('source_batch',65,64))
        self.assertEqual((detail['range'],detail['elapsed_ns'],detail['remaining_ns']),([32,40],10582277281,0))
        self.assertIn('TimedOut',detail['error'])
        self.assertIn('cell absolute deadline',detail['error'])

    def test_misaligned_group_not_accepted(self):
        rec=self.q['runs']['164']
        rows,logs=V['parse'](rec,self.files[rec['file']])
        captured=logs[rows[1]['file']]
        with self.assertRaisesRegex(ValueError,'source group'):
            V['diagnostic'](captured.replace('range=32..40','range=33..40'))

    def test_plan_and_capacity_cases(self):
        rows=self.out['by_run']['164']['cases']
        self.assertEqual([r['index'] for r in rows if r['exit']],[1,2,3,14,15,16])
        self.assertEqual(rows[2]['diagnostic']['phase'],'plan_create')
        self.assertEqual(rows[2]['diagnostic']['elapsed_ns'],10247340239)
        self.assertEqual(rows[2]['diagnostic']['source_mode'],'PerChunk')
        self.assertEqual(rows[3]['diagnostic']['range'],[64,72])
        self.assertEqual(rows[3]['diagnostic']['error'],'CacheWriterBusy')
        self.assertEqual(rows[3]['diagnostic']['elapsed_ns'],10399692948)
        self.assertEqual([r['diagnostic']['remaining_ns']for r in rows[1:4]],[0,0,0])

    def test_exchange_measurements(self):
        stages=[r['discovery'] for r in self.out['by_run']['164']['cases'][14:]]
        self.assertEqual([s['line']for s in stages],[427,1445,509])
        self.assertEqual([s['elapsed_ns']for s in stages],[201383322,205122089,202385815])
        self.assertTrue(all(s['phase']=='reply_header' and s['received_bytes']==0 for s in stages))
        self.assertTrue(all(s['server_sync_time_ns'] is None for s in stages))

    def test_no_extra_award_for_restart_children(self):
        rec=self.q['runs']['164']
        rows,logs=V['parse'](rec,self.files[rec['file']])
        i=15
        record=self.out['by_run']['164']['cases'][i]
        self.assertEqual(record['exit'],rows[i]['rc'])
        self.assertEqual(record['selector'],rows[i]['argv'][0])
        self.assertEqual(sum('consumer_process_restart' in r['selector'] for r in self.out['by_run']['164']['cases']),1)


if __name__=='__main__':
    unittest.main(verbosity=2)
