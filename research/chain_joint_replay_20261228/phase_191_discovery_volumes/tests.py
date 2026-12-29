"""Offline consistency checks. No launcher, native program or volume access."""
import copy
import csv
import io
import json
from pathlib import Path
import runpy
import unittest

D=Path(__file__).resolve().parent
V=runpy.run_path(str(D/'verify.py'))
R=runpy.run_path(str(D/'rehearse.py'))


class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=V['load']()
        cls.out=V['assess'](cls.doc)
        cls.summary=json.loads(cls.out['result.json'])
        cls.storage=cls.summary['storage_137']
        cls.hosts=cls.summary['devices_181']
        for key in ('storage','footprint','deadlines','mounts'):
            setattr(cls,'rows_'+key,list(csv.DictReader(io.StringIO(cls.out[key+'.csv']))))

    def test_seals(self):
        V['verify_files']()
        for name,expected in self.out.items():
            self.assertEqual((D/name).read_text(),expected)

    def test_prior_137(self):
        altered=copy.deepcopy(self.doc)
        altered['disc137']['probe.c']+='\n'
        with self.assertRaisesRegex(ValueError,'probe.c'):
            V['bind'](altered)

    def test_prior_181(self):
        altered=copy.deepcopy(self.doc)
        altered['journalproof181']['queries.csv']+='\n'
        with self.assertRaisesRegex(ValueError,'queries.csv'):
            V['bind'](altered)

    def test_137_roster(self):
        self.assertEqual(len(self.rows_storage),48)
        self.assertEqual(len(self.rows_footprint),64)
        self.assertEqual({r['sequence']for r in self.rows_storage},{'1','2','3'})

    def test_local_first_write(self):
        for mode,low,high,shorter in [('delete',10335246,13413120,0),('persist',8297590,14978232,1),
                                      ('truncate',6869125,113372521,2),('wal',1537229,11517371,3)]:
            row=self.storage[mode][0]
            self.assertEqual([row[k]for k in ('minimum_ns','maximum_ns','shorter')],[low,high,shorter])

    def test_extra_sync_after_busy(self):
        for row in self.rows_storage:
            if row['sequence']!='3':
                continue
            wal=row['mode']=='wal'
            self.assertEqual(row['completion'],'verified'if wal else 'refused')
            self.assertEqual(row['separate_mode'],'wal'if wal else 'delete')
            self.assertEqual(row['separate_sequence'],'3'if wal else '2')
            self.assertEqual(row['after_third_return_before_close_sync'],
                             'journal/dir' if row['mode']in ('truncate','persist')else '')
            if wal:
                self.assertEqual(row['minus_delete_ns'],'')
            elif row['mode']!='delete':
                self.assertGreater(int(row['minus_delete_ns']),0)

    def test_slow_first_sync(self):
        slow=max((r for r in self.rows_storage if r['sequence']=='1'),key=lambda r:int(r['operation_ns']))
        self.assertEqual([slow[k]for k in ('mode','cycle','run')],['truncate','fresh','replay'])
        self.assertEqual(slow['sync_ns'],'63567000/45076000/1374000/736000/1516000')

    def test_refusal_tail(self):
        self.assertEqual([self.storage[m][-1]['maximum_ns']for m in ('delete','persist','truncate')],
                         [103381740,113035289,118841273])

    def test_sizes_not_peaks(self):
        for row in self.rows_footprint:
            if row['mode']=='wal':
                continue
            j={'persist':512 if row['phase']=='opened' else 16928,'truncate':0,'delete':-1}[row['mode']]
            self.assertEqual(int(row['journal']),j)
            self.assertEqual(int(row['total_observed_bytes']),16384+max(0,j))

    def test_deadlines_split(self):
        self.assertEqual(len(self.rows_deadlines),18)
        self.assertEqual(sum(r['kind']=='1' for r in self.rows_deadlines),2)
        self.assertEqual(sum(r['host']=='desktop' for r in self.rows_deadlines),8)
        self.assertTrue(all(r['excess_ns']=='0'for r in self.rows_deadlines if r['host']=='rog'))

    def test_delete_shortfall(self):
        d=[r for r in self.rows_deadlines if r['host']=='desktop' and r['mode']=='delete']
        self.assertEqual([int(r['caller_room_at_commit_ns'])for r in d],[150661952,193932513,193966491])
        self.assertEqual([int(r['excess_ns'])for r in d],[500121509,717467367,1134468281])
        self.assertEqual([int(r['excess_fraction_ppm'])for r in d],[768491,787214,853988])

    def test_separate_child_clock(self):
        last=[r for r in self.rows_deadlines if r['kind']=='1']
        self.assertEqual([r['observed_limiting_window']for r in last],['caller','server_only'])
        self.assertEqual(last[1]['caller_room_at_commit_ns'],'')
        self.assertEqual([int(r['excess_ns'])for r in last],[104421242,272379174])

    def test_mounts(self):
        self.assertEqual(len(self.rows_mounts),21)
        for h,expected in [('desktop','ext4 8:2'),('rog','ext4 259:2')]:
            self.assertIsNone(self.hosts[h]['step181_contemporaneous_mount'])
            self.assertEqual(self.hosts[h]['later_step192_lab_mount'],expected)
            self.assertEqual(self.hosts[h]['surveyed_alternate_ext4'],[])
            self.assertEqual(len(self.hosts[h]['retained_192']['paths']),2)
        self.assertIsNone(self.hosts['ai395']['retained_192'])
        self.assertEqual(self.hosts['ai395']['surveyed_ext4'],['259:2'])
        self.assertFalse(self.summary['volume_trial_performed'])

    def test_192_receipt_identity(self):
        altered=copy.deepcopy(self.doc)
        d=altered['stores192']['desktop']
        d['output']=d['output'].replace('763213d3','deadbeef')
        with self.assertRaisesRegex(ValueError,'program identity'):
            V['placements'](altered,V['bind'](altered))

    def test_device_agreement(self):
        altered=copy.deepcopy(self.doc)
        d=altered['stores192']['rog']
        d['output']=d['output'].replace('259:2','259:3')
        with self.assertRaisesRegex(ValueError,'stat/findmnt'):
            V['placements'](altered,V['bind'](altered))

    def test_only_distinct_ext4(self):
        ref=dict(filesystem='ext4',device='8:2',parent='8:0')
        for b in (ref,dict(ref,device='8:3'),dict(filesystem='tmpfs',device='0:51',parent='0:1')):
            with self.assertRaises(ValueError):
                R['require_pair'](ref,b)
        R['require_pair'](ref,dict(filesystem='ext4',device='259:2',parent='259:0'))

    def test_paired_plan(self):
        plan=R['schedule'](self.doc)
        self.assertEqual(len(plan),52)
        self.assertEqual([t['volume']for t in plan[:8]],list('abbaabba'))
        for a,b in zip(plan[::2],plan[1::2]):
            self.assertNotEqual(a['volume'],b['volume'])
            self.assertEqual(a['argv'],b['argv'])
            self.assertEqual(a['label'],b['label'])
            self.assertEqual('--ignored'in a['argv'],a['index']==11)
        self.assertEqual(len({(p['volume'],p['label'])for p in plan}),52)
        self.assertEqual(sum('--ignored'in p['argv']for p in plan),4)

    def test_build_flags(self):
        cmd=dict(R['commands']())
        self.assertIn('--no-run',cmd['build'])
        self.assertTrue(all(x in cmd['build'] and x in cmd['lint']for x in ('--locked','--offline','--lib')))
        self.assertEqual(cmd['lint'][-3:],['--','-D','warnings'])

    def test_no_direct_replacement(self):
        self.assertFalse(self.summary['production_activation'])
        self.assertEqual(self.summary['eligible_direct_replacement'],[])


if __name__=='__main__':
    unittest.main(verbosity=2)
