"""One fresh triple replay, followed by independent checks on the measured ledgers."""
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE=Path(__file__).resolve().parent

class TestBatches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=subprocess.check_output([sys.executable,'-ISBO',str(HERE/'run475.py')],timeout=50)
        cls.s=json.loads(cls.raw)
        cls.ref=json.loads((HERE.parent/'work469/results469.json').read_bytes())
        cls.modes=[cls.s['serial'],cls.s['paired']]

    def test_replay(self):
        self.assertTrue(self.s['baseline_reexecuted_here'])
        self.assertEqual(self.raw,(HERE/'results475.json').read_bytes())
        for result in self.modes:
            self.assertEqual(result['clean_processes'],10)
            self.assertEqual(result['delivery_B'],self.ref['delivery_B'])
            self.assertEqual(result['control_pipes']['I'],self.ref['control_pipes']['I'])

    def test_withdrawal_and_recovery(self):
        for run in self.modes:
            b=run['batches']
            self.assertEqual(b['finish']['known_owners'],[1,3,4])
            self.assertEqual(b['after_exit']['known_owners'],[3,4])
            self.assertEqual(b['repair']['known_owners'],[3,4])
            self.assertEqual(b['after_repair']['known_owners'],[2,3,4])
            self.assertEqual({path[-1] for path,m,ids in b['after_exit']['paths_masks_pieces']},{3,4})
            self.assertEqual([ids for path,m,ids in b['after_repair']['paths_masks_pieces'] if path[-1]==2],
                             [self.ref['assigned_pieces']['1']])

    def test_serial_and_paired(self):
        serial,paired=self.modes
        for name,job in serial['batches'].items():
            p=paired['batches'][name]
            self.assertEqual(job['dispatch'],'GDGD')
            self.assertEqual(p['dispatch'],'GGYYTTDD')
            self.assertEqual(job['paths_masks_pieces'],p['paths_masks_pieces'])
        self.assertEqual(serial['by_type']['D'],paired['by_type']['D'])
        self.assertEqual(paired['totals'][1]-serial['totals'][1],2*7*16)
        for r in self.modes:
            for col in ('by_type','by_edge','by_stage'):
                self.assertEqual([sum(row[i] for row in r[col].values()) for i in range(3)],r['totals'])
        self.assertLess(self.s['cumulative_serial'][2][3],0)
        self.assertGreater(self.s['cumulative_serial'][4][3],0)

    def test_enumerated_body_bound(self):
        # Exhaust all per-piece supplier choices, admitting even more than two suppliers.
        # On this backbone any two distinct relays are adjacent.
        leaf={1:5,2:5,3:6,4:7,8:5,9:7,10:5}
        sizes=self.ref['per_piece_B']
        placements={k:self.ref['assigned_pieces'][str(1 if k==2 else k)] for k in (1,2,3,4)}
        labels=['range','finish','after_exit','repair','after_repair']
        cases=[];total=0
        for phase in labels:
            batch=self.s['serial']['batches'][phase]
            indexes=[row[2] for row in self.ref['peer_wire']['queries'] if row[1]==phase]
            costs=[[sizes[i]*(2+(leaf[batch['reader']]!=leaf[owner]))
                   for owner in batch['known_owners'] if i in placements[owner]] for i in indexes]
            values=list(map(sum,product(*costs)))
            cases.append(len(values))
            total+=min(values)
            for r in self.modes:
                self.assertEqual(r['by_stage'][phase][2],min(values))
        self.assertEqual(cases,[4,1024,16,1,4096])
        self.assertEqual(total,1163301)

    def test_frame_costs(self):
        for r in self.modes:
            jobs=r['batches'].values()
            forward=sum((len(path)-1)*len(indexes) for job in jobs
                        for path,mask,indexes in job['paths_masks_pieces'])
            self.assertEqual(forward,108)
            self.assertEqual(r['by_type']['D'][1],r['totals'][2]+7*21+2*forward)
            self.assertEqual(r['control_B'],12*(7+2+8*32+7)+8*(7+2+7)+10*14+
                             5*(7+7)+44*32+16*(7+3+7)+2*forward+(224 if 'Y' in r['by_type'] else 0))
            self.assertEqual(r['totals'][1],r['totals'][2]+r['control_B'])

if __name__=='__main__':
    unittest.main()
