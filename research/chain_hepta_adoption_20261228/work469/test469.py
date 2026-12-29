"""Fresh process replay and independent byte/placement checks, no external packages."""
import collections
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE=Path(__file__).resolve().parent
REFERENCE=HERE/'results469.json'

class TestDelivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=subprocess.check_output([sys.executable,'-ISBO',str(HERE/'run469.py')],timeout=30)
        cls.s=json.loads(cls.raw)
        cls.network=cls.s['peer_wire']
        cls.queries=cls.network['queries']

    def test_replay(self):
        self.assertEqual(self.raw,REFERENCE.read_bytes())
        self.assertEqual(self.s['clean_processes'],10)
        self.assertEqual(len(self.network['wire_sha256']),2*len(self.s['links']))

    def test_any_two_initial_providers(self):
        placement=self.s['assigned_pieces']
        slots=[set(placement[str(i)]) for i in [1,3,4]]
        self.assertEqual([len(i) for i in slots],[8]*3)
        self.assertEqual(sum(map(len,slots)),24)
        for x,y in ((0,1),(1,2),(0,2)):
            self.assertEqual(slots[x]|slots[y],set(range(12)))
        self.assertEqual(set.intersection(*slots),set())
        self.assertEqual(self.s['initial_replica_B'],2*self.s['distinct_body_B'])

    def test_discovery_and_repair(self):
        got=collections.defaultdict(list)
        edges={frozenset(e) for e in self.s['links']}
        for q,stage,i,route,m,b,body in self.queries:
            self.assertEqual(self.s['assigned_pieces'][str(route[0])],[])
            self.assertEqual(len(route),len(set(route)))
            self.assertGreaterEqual(len(route),3)
            self.assertTrue(all(frozenset([u,v]) in edges for u,v in zip(route,route[1:])))
            if stage in ('after_exit','repair'):
                self.assertIn(route[-1],(3,4))
            got[stage].append((i,route[-1]))
        self.assertEqual([i for i,_ in got['range']],[6,7])
        self.assertEqual(self.s['base_range']['size'],13)
        for jobs in [got['range']+got['finish'],got['after_exit'],got['after_repair']]:
            self.assertEqual(sorted(i for i,_ in jobs),list(range(12)))
        self.assertEqual(sorted(i for i,_ in got['repair']),self.s['assigned_pieces']['1'])
        self.assertEqual(sorted(i for i,n in got['after_repair'] if n==2),self.s['assigned_pieces']['1'])

    def test_tariff(self):
        # A successful hop carries Q,H,G,D. A search edge returning M carries Q,M only.
        for q,stage,i,route,m,b,body in self.queries:
            h=len(route)-1
            misses,extra=divmod(m-4*h,2)
            self.assertGreaterEqual(misses,0)
            self.assertEqual(extra,0)
            self.assertEqual(body,self.s['per_piece_B'][i]*h)
            self.assertEqual(b,body+h*(39+6+5+5)+misses*(39+5))
        for key in ['by_stage','by_directed_edge','by_opcode']:
            self.assertEqual([sum(r[i] for r in self.network[key].values()) for i in range(3)],self.network['total'])
        self.assertEqual(sum(self.s['delivery_B'].values()),3*131076+81923)
        self.assertEqual(sum(r[5] for r in self.queries)+2*5*len(self.s['links']),self.network['total'][1])

if __name__=='__main__':
    unittest.main()
