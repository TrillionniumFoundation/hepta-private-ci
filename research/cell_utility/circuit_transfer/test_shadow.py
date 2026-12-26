import json
import os
from pathlib import Path
import unittest
import numpy as np

import shadow as s
import shadow_replay as replay


class Shadow(unittest.TestCase):
    def test_unbiased_for_any_served_graph(self):
        # Linearity makes one common coin and phase enough for the expectation.
        g0 = np.random.default_rng(862612)
        eps = [[int(x) for x in g0.integers(1<<17,size=n)] for n in (1,5,29,47)]
        n,actual,scopes = data = replay.table(eps)
        true = np.stack([(actual[:,s.AGENT,v]/n).mean(1) for v in s.G],axis=1)
        true -= true.mean(axis=-1,keepdims=True)
        for d in (1,2,4,8):
            draws = np.arange(16)
            phase = np.broadcast_to((draws%8)[:,None],(16,4))
            coin = np.broadcast_to((draws//8)[None,:,None],(4,16,4))
            for start in range(9):
                service = np.full((4,16),start)
                shadow = s.targets(service,coin)
                self.assertTrue(np.all(shadow!=s.G[service]) and np.all(shadow!=s.AGENT))
                wire,rate,_,queries,_ = replay.serve(data,service,shadow,phase,d)
                self.assertEqual(len(wire),16*20)
                length,diff = s.decode(wire,16,d)
                result = s.gradient(shadow,diff,length,d)
                np.testing.assert_allclose(result.mean(1),true,rtol=0,atol=2e-14)
                self.assertEqual(queries.mean(),sum(n)/d)

    def test_unchosen(self):
        z = [[0]*7 for _ in s.V]
        n,actual,scopes = data = replay.table(z)
        main = np.zeros((4,1),int)
        phase = np.zeros((1,4),int)
        shadow = s.targets(main,np.zeros((4,1,4),int))
        wire = replay.serve(data,main,shadow,phase,4)[0]
        unseen = s.targets(main,np.ones((4,1,4),int))
        for i in s.V:
            scopes[4][0,i,unseen[0,0,i],0] += 1
        self.assertEqual(replay.serve(data,main,shadow,phase,4)[0],wire)
        self.assertNotEqual(replay.serve(data,main,unseen,phase,4)[0],wire)

    def test_limits(self):
        z = np.zeros((4,1,4),int)
        n = np.array([[1,1,1,127]])
        z[1,0,3] = -127
        record = s.encode(n,z,1)
        np.testing.assert_array_equal(s.decode(record,1,1)[1],z)
        self.assertRaises(ValueError,s.decode,record,1,2)
        self.assertRaises(ValueError,s.decode,record[:-1],1,1)
        self.assertRaises(ValueError,s.encode,n+1,z,1)
        self.assertRaises(ValueError,s.decode,bytes(20),1,1)

    def test_step(self):
        agent = s.Observer(1,4,4)
        wire = s.encode(np.full((1,4),10),np.zeros((4,1,4),int),4)
        u = np.full((4,1),.5)
        c = np.zeros((4,1,4),int)
        self.assertRaises(ValueError,agent.learn,0,wire)
        main,alt = agent.choose(u,c)
        self.assertTrue((main==4).all())
        self.assertRaises(ValueError,agent.choose,u,c)
        self.assertRaises(ValueError,agent.learn,1,wire)
        self.assertRaises(ValueError,agent.learn,0,wire[:-2])
        alt[:,:,:] = -1
        agent.learn(0,wire)
        self.assertEqual(agent.step,1)
        self.assertTrue((agent.scores==0).all())

    def test_outcome(self):
        v = json.loads((replay.HERE/"shadow.json").read_bytes())
        self.assertEqual((v["n"],v["events"],v["bytes"]),(1024,49163,18240))
        self.assertEqual(v["scenario"],[True]*4+[False,True])
        self.assertFalse(v["passed"] or v["production"])
        self.assertLess(v["halfway"]["mean"],0)
        for name,d,rate in s.SPECS:
            cost = v["costs"][name]
            self.assertEqual(cost["perfect"],0)
            self.assertAlmostEqual(cost["queries"]["mean"],49163/d,delta=3)
            self.assertEqual(sum(p[name]["shadow"] for p in v["panels"].values()),
                             round(v["n"]*cost["queries"]["mean"]))
            self.assertEqual(sum(p[name]["hits"] for p in v["panels"].values()),
                             round(v["n"]*cost["hits"]["mean"]))
        t = v["means"]
        value = ((t["quarter"]["mean"]-t["start"]["mean"])/
                 (t["feedback"]["mean"]-t["start"]["mean"]))
        self.assertAlmostEqual(value,0.48618117,places=7)

    @unittest.skipUnless(os.getenv("SWAP"),"requires public hit masks")
    def test_replay(self):
        self.assertEqual(replay.run(Path(os.environ["SWAP"])),
                         json.loads((replay.HERE/"shadow.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
