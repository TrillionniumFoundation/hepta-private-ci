from hashlib import sha256
import os
import json
from pathlib import Path
from random import Random
import unittest

from block_confirm import build,layout
from block_develop import PINS,choose,fit,scalar
from block_rates import code
from signed_build import COMPILER,PROBE,REV,PIN
from block_trial import table_task
from context_reference import Context,reference
from massive_panel import digest

HERE=Path(__file__).resolve().parent


class Control(unittest.TestCase):
    def test_rates(self):
        for d in (4,8,16):
            row=json.loads((HERE/f"block_rate_{d}.json").read_bytes())
            self.assertEqual((row["compiler"],row["probe"],row["chain"],row["tool"]),
                             (COMPILER,PROBE,PIN,REV))
            self.assertEqual(code(d).count(b"move_minus_lr:u64 = const()"),2)
            if "BIN64" in os.environ:
                source=Path(os.environ["BIN64"]).read_bytes()
                self.assertEqual(sha256(source).hexdigest(),PIN)
                program=code(d)+(HERE/"signed_sum.hepta").read_bytes()
                program+=b"fn fp64_read("+source.split(b"\nfn fp64_read(",1)[1]
                self.assertEqual(sha256(program).hexdigest(),row["program"])
            self.assertEqual(row["native"]["artifact_sha256"],PINS[d])
            self.assertFalse(row["native"]["fallback_used"] or row["native"]["python_emitter_used"])
        for d in (-1,0,2,32):
            with self.assertRaises(ValueError):
                code(d)

    def test_reference(self):
        for i in range(24):
            for name in ("cp","random"):
                t=table_task(i,name)
                self.assertEqual(build(i,name),t)
                f=Context(8,4,t.w,t.lessons)
                self.assertEqual(scalar(f,32),reference(f))
        r=Random(18)
        f=Context(8,4,tuple(r.uniform(-4,4) for _ in range(96)),((0,0,4),))
        self.assertEqual(scalar(f,4),(3,None))

    def test_selection(self):
        doc=json.loads((HERE/"block_develop.json").read_bytes())
        z=layout()
        for metric,arms in doc["selection"].items():
            for arm,result in arms.items():
                self.assertEqual(choose(doc["cp"],arm,metric),result)
                if metric=="shrunk":
                    self.assertEqual(result,z[arm])
        for label in ("cp","random"):
            old=json.loads((HERE/f"block_{label}.json").read_bytes())
            self.assertEqual(sum(k["updates"] for k in doc[label]),3264)
            for item in doc[label]:
                self.assertFalse(item["failed"])
                if item["den"] in (0,32):
                    for p in item["points"]:
                        k=item["method"]+str(p["epochs"])
                        self.assertEqual(digest([r["values"][k]["state"] for r in old["records"]]),p["states"])
                        self.assertEqual(old["summary"][label]["results"][k]["hits"],p["fit"]["hits"])

    def test_shrink(self):
        self.assertEqual(fit([([1.,0.],1)])["alpha"],0.)
        self.assertEqual(fit([([1.,0.],0)])["alpha"],1.)
        self.assertEqual(fit([([1.,1.],0)])["alpha"],0.)
        z=fit([([1.,0.],y) for y in (0,0,0,1)])
        self.assertEqual(z["alpha"],.5)
        self.assertLess(z["shrunk"],z["projected"])


if __name__=="__main__":
    unittest.main()
