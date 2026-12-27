"""Check fixed graph selection and endpoint reconstruction under independent score changes."""
import json
from pathlib import Path
import unittest
import numpy as np
from massive_graph import (GRAPHS,PEERS,STAGES,at_stage,dataset,demonstrations,e5,
                           features,free_choice,graph_mask,score_graphs,topology,trim,view)
from massive_data import FRONT,N,TOTAL


class Graph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task,bank = dataset()
        cls.d = demonstrations(cls.task,bank)["center"]
        cls.x = {"m":features(bank,"m"),"e":np.column_stack([e5().astype(float)/31,np.ones(TOTAL)])}

    def test_choice(self):
        self.assertEqual(len(GRAPHS),9)
        self.assertEqual(sum(all(g[g[i]]==i for i in range(4)) for g in GRAPHS),3)
        equal = np.zeros((4,4),dtype=int)
        self.assertEqual(topology(equal),(1,0,3,2))
        equal[:,0] = 7
        self.assertEqual(free_choice(equal),(1,0,0,0))
        self.assertNotEqual(topology(equal),free_choice(equal))
        equal[0,1] = 3
        equal[1,2] = 3
        equal[2,3] = 3
        self.assertEqual(topology(equal),(1,2,3,0))

    def test_stages(self):
        prior = np.zeros(N,dtype=bool)
        for step in STAGES:
            choose = trim(self.task,self.d,step)
            self.assertTrue((~prior|choose).all())
            prior = choose
        self.assertEqual(int(prior.sum()),114)
        for k,x in self.x.items():
            self.assertEqual(x.shape,(TOTAL,64))
            self.assertTrue((x[:,-1]==1).all())

    def test_isolation(self):
        from dataclasses import replace
        t = self.task
        y = t.action.copy()
        y[FRONT:] = (y[FRONT:]+1)%60
        changed = replace(t,action=y)
        owner = view(t)
        self.assertTrue((np.ptp(owner[FRONT:].reshape(-1,10)[:,4:],axis=1)==0).all())
        for k,x in self.x.items():
            z = x.copy()
            z[FRONT:] = 9999
            self.assertEqual(at_stage(t,x,self.d,178),at_stage(changed,z,self.d,178))

    def test_registered_graphs(self):
        for k,x in self.x.items():
            report,out = score_graphs(self.task,x,self.d)
            self.assertTrue(np.array_equal(out['selected'],out['g'+''.join(map(str,report['selected']))]))
            for i,o in enumerate(graph_mask(report["selected"])):
                self.assertEqual(o.bit_count(),2)
                self.assertTrue(o&PEERS[i])
            self.assertEqual(sum(report["assignments"]),1392)
            raw = json.loads(Path(__file__).with_name("circuit_"+k+".json").read_bytes())
            self.assertEqual(raw,json.loads(json.dumps(report)))


if __name__=="__main__":
    unittest.main()
