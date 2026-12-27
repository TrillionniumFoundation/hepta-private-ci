from pathlib import Path
import os
import unittest
import json
import numpy as np
import menu_label as z


class SameLabels(unittest.TestCase):
    def test_quarter_packets(self):
        x = np.zeros((4,z.D),dtype=np.int64)
        x[:,0] = 31
        y = np.array([0,1,0,1])
        dom = np.array([0,1])
        a = np.ones(4,dtype=bool)
        b = np.array([True,False,True,False])
        for t in (a,b):
            w = np.array([4,4,1,1])
            msg = z.block(x,y,dom,a,t,w)
            self.assertEqual(len(msg),28289+(0 if t is a else 8320))
            vals = z.decode(msg)
            own = z.solve([vals],1)
            whole = z.refit(x,y,dom,a,t,w)
            for q,p in zip(own,whole,strict=True):
                np.testing.assert_allclose(q,p)
            self.assertRaises(ValueError,z.decode,msg[:-1])
            self.assertRaises(ValueError,z.decode,b"\2"+msg[1:])
        self.assertRaises(ValueError,z.block,x,y,dom,b,a,w)

    def test_treatment(self):
        v = json.loads((z.m.HOME/"menu_label.json").read_bytes())
        a = v["results"]
        self.assertEqual([a[k]["new"] for k in ("none_selected","pick_whole","four_none","four_whole","local")],
                         [254,489,551,567,478])
        self.assertEqual(v["inputs"]["pick_whole"]["domain"],173)
        self.assertEqual(v["inputs"]["four_whole"]["intent"],527)
        self.assertEqual(v["compared"],32*2*2320)
        self.assertTrue(v["beats_screen"] and v["robust"] and v["teacher"])
        self.assertFalse(v["production"] or v["settlement"])
        for k,r in a.items():
            self.assertEqual(r["new"]+r["seen"],r["total"])
            self.assertEqual(r["total"]-a["local"]["total"],sum(r["receivers"]))
            self.assertEqual(a["four_whole"]["new"]-r["new"],r["gained"]-r["lost"])
        for i in (0,1,2,3):
            self.assertEqual(a["out"+str(i)]["receivers"][i],a["four_whole"]["receivers"][i])

    @unittest.skipUnless(os.getenv("MENU183"),"public data")
    def test_repeat(self):
        result = z.report(Path(os.environ["MENU183"]))
        ref = json.loads((z.m.HOME/"menu_label.json").read_bytes())
        self.assertLess(result.pop("max_error"),1e-10)
        ref.pop("max_error")
        self.assertEqual(result,ref)
        if os.getenv("LABEL187"):
            raw = Path(os.environ["LABEL187"]).read_bytes()
            self.assertEqual(z.m.sha256(raw).hexdigest(),result["receipt"])
