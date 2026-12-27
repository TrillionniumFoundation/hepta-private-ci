import json
import os
from pathlib import Path
import unittest

import order_joint as j

HERE = Path(__file__).resolve().parent
PAIRED = json.loads((HERE/"order_joint.json").read_bytes())
BASE = json.loads((HERE/"order_feedback.json").read_bytes())["folds"]
ARGS = [os.environ.get(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


class Joint(unittest.TestCase):
    def test_margins(self):
        self.assertEqual(set(PAIRED),set(BASE))
        for name,models in PAIRED.items():
            for k,batches in models.items():
                self.assertEqual(set(batches),set(BASE[name]))
                for trial,groups in batches.items():
                    for group,(a,b,c,d) in groups.items():
                        x = BASE[name][trial][group]
                        self.assertEqual(a+b+c+d,x[k+"/same"][0])
                        self.assertEqual(b+d,x[k+"/all"][1])
                        self.assertEqual(c+d,x[k+"/same"][1])

    def test_joint(self):
        for m,x,y in (("cue",[277,7,1,4],[346,24,39,58]),("path",[278,7,0,4],[347,22,35,63])):
            for g,ref in (("new",x),("repeat",y)):
                derived = j.f.u.tc.reduce_rows(r[g] for v in PAIRED.values() for r in v[m].values())
                self.assertEqual(derived,ref)

    @unittest.skipUnless(all(ARGS),"raw public simulations")
    def test_raw(self):
        self.assertEqual(j.measure(*map(Path,ARGS)),PAIRED)


if __name__=="__main__":
    unittest.main()
