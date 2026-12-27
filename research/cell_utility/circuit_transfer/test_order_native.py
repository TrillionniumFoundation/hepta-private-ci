import json
import os
from pathlib import Path
import random
import statistics
import unittest
import order_byte as b

h = b.h
BASE = json.loads((h.HERE/"order_native.json").read_bytes())
SMALL = json.loads((h.HERE/"order_byte.json").read_bytes())
ENV = [os.environ.get(k) for k in ("HIA_ROOT","HIA_COMPILER","ORDER_ARCHIVE","ORDER_TELE")]


class NativeTests(unittest.TestCase):
    def test_reorder(self):
        rng = random.Random(117)
        for frame in (h.BLANK,bytes([255])*h.SIZE,h.encode([(0,3,3,31),(31,31,31),(31,0,0)]),
                      bytes(rng.getrandbits(8) for i in range(h.SIZE))):
            requests = [(i,1<<a|1<<c) for i in range(33) for a in range(32) for c in range(a,32)]
            for start in range(0,len(requests),512):
                batch = requests[start:start+512]
                q = h.query(frame,batch)
                n = len(batch)
                ref = h.reference(q,n)
                self.assertEqual(ref,b.numpy_call(q,n))
                self.assertEqual(ref,b.priority_call(b.short_frame(q,{}),n))

    def test_accounting(self):
        self.assertEqual({k:len(v) for k,v in BASE["folds"].items()},
                         {k:7 for k in BASE["folds"]})
        self.assertEqual(len(BASE["folds"]),20)
        self.assertEqual(sum(v["scores"][-1] for z in BASE["folds"].values() for v in z.values()),
                         SMALL["choices"])
        self.assertEqual(sum(z["7"]["scores"][1] for z in BASE["folds"].values()),344)
        self.assertEqual(SMALL["choices"],36407)
        self.assertEqual(SMALL["bytes"],[SMALL["frames"]*size+6*SMALL["choices"] for size in (4225,1057)])
        self.assertEqual(BASE["counts"]["predict_bytes"],SMALL["bytes"][0])
        for f in ("order_transition.hia","order_byte.hia"):
            expected = BASE if "transition" in f else SMALL
            self.assertEqual(h.sha256((h.HERE/f).read_bytes()).hexdigest(),expected["build"]["source"])
        clocks = list(json.loads((h.HERE/"order_native_clock.json").read_bytes()).values())
        clocks.append(json.loads((h.HERE/"order_byte_clock.json").read_bytes()))
        for a in clocks:
            self.assertEqual(a["median"],{k:statistics.median(v) for k,v in a["ns"].items()})

    @unittest.skipUnless(all(ENV),"native compiler and fixed inputs")
    def test_native(self):
        self.assertEqual(b.run(*map(Path,ENV))[0],SMALL)


if __name__=="__main__":
    unittest.main()
