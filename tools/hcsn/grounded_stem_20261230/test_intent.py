import unittest
import json
import numpy as np
from . import intent_cell as c, intent_eval as e


class Intent(unittest.TestCase):
    def test_codes(self):
        x=c.codes(1017)
        gram=x@x.T
        self.assertTrue(np.allclose(np.diag(gram),1))
        np.fill_diagonal(gram,-1)
        self.assertLessEqual(gram.max(),.5+1e-10)
        self.assertGreaterEqual(gram.min(),-1-1e-10)
        with self.assertRaises(ValueError):
            c.codes(1018)

    def test_table(self):
        labels,events,t=c.load()
        self.assertEqual((len(labels),len(events),int(np.count_nonzero(t))),(150,1005,1018))
        proof=json.loads((c.HERE/"intent_readback.json").read_bytes())
        self.assertEqual(proof["installed"]["decoded"],c.fingerprint(t))
        self.assertEqual(proof["installed"],proof["replay"])
        self.assertEqual(proof["undone"]["physical"],proof["blank"])

    def test_triggers(self):
        m=c.Matcher(["some text","find&key*","it","tell me*","find"])
        self.assertEqual(m.active("Kéy it’s"),[])
        self.assertEqual(m.active("keychain! Some TEXT. FIND, find..."),[0,1,4])
        self.assertEqual(m.active("tell me it"),[2,3])

    def test_allow(self):
        self.assertEqual(c.pick((8,7,5),(5,2)),8)
        self.assertEqual(c.pick((8,7,6),(5,2)),-1)
        self.assertEqual(c.pick((8,5,5),(5,2)),-1)
        self.assertEqual(c.pick((8,4,1),(5,2)),-1)

    def test_predict(self):
        names,_,t=c.load()
        answers,seal=e.predict(["calculate","spell","tell a joke","zzzz", "my tire pressure"],t,t)
        self.assertEqual(answers["5_2"].tolist(),[names.index("calculator"),names.index("spelling"),
                        names.index("tell_joke"),-1,names.index("tire_pressure")])
        self.assertEqual(len(set(seal["scores"][k] for k in ("hcsn","symbolic","attention"))),1)
        z=t.copy()
        z[:]=0
        alt,other=e.predict(["calculate","zzzz"],t,z)
        self.assertEqual(alt["5_2"].tolist(),[-1,-1])
        self.assertEqual(other["differences"]["symbolic"],1)

    def test_scoring(self):
        names=c.load()[0]
        domain={str(i):names[15*i:15*(i+1)] for i in range(10)}
        gold=[j for j in names for _ in range(30)]+["oos"]*1000
        out=np.r_[np.repeat(np.arange(150),30),np.full(1000,-1)]
        r=e.summarize({"5_2":out,"reject":np.full(5500,-1)},gold,domain)
        self.assertEqual(r["panels"]["5_2"]["correct"],4500)
        self.assertEqual(r["panels"]["5_2"]["oos_false"],0)
        self.assertEqual(r["paired"]["reject"]["inside_gain"],4500)
        self.assertEqual(len(r["main_confusion"]),151)
        with self.assertRaises(ValueError):
            e.summarize({"5_2":out},gold[1:],domain)


if __name__=="__main__":
    unittest.main()
