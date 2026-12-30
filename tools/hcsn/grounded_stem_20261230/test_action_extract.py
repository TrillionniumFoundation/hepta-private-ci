import tempfile
import unittest
from pathlib import Path

import numpy as np
from . import physical_actions as a
from . import action_extract as ax


class FieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=a.r.program_for("smoke")
        w=dict(a.r.assigned(p,{},None))
        cls.w,cls.heads=a.write(w,p.config)
        cls.c=p.config

    def test_shape_and_role(self):
        z=ax.extract(self.w,self.heads,self.c)
        self.assertEqual(z.size,1263)
        model=ax.Compact(z)
        for i,r in enumerate(a.ROLES):
            d=14 if r=="android" else 18
            rows=np.eye(d,dtype=int).tolist()
            actual,_=model.predict(r,rows)
            expected,_=a.forward(self.w,self.heads,self.c,[(r,tuple(f)) for f in rows])
            self.assertEqual(actual.tolist(),list(expected.values()))
            self.assertEqual(actual.tolist(),a.MATRIX[i,:d].tolist())
        with self.assertRaises(ValueError):
            model.gram[0,0]=1

    def test_reject_interference(self):
        for name,index in [
                ("input_projection.weight",(-1,0)),("input_projection.bias",(0,)),
                ("blocks.0.time.weight",(0,0)),("blocks.0.gate.bias",(0,)),
                ("blocks.0.out.weight",(-1,9)),("blocks.1.out.weight",(-2,2)),
                ("blocks.1.out.bias",(-3,)),("heads.ACT.bias",(0,))]:
            w=self.w.copy()
            w[name]=w[name].copy()
            w[name][index]=.001
            with self.assertRaises(ValueError):
                ax.extract(w,self.heads,self.c)
        with self.assertRaises(ValueError):
            ax.extract(self.w,self.heads[::-1],self.c)

    def test_altered_file(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"fields.json"
            path.write_bytes((ax.HERE/"action_fields.json").read_bytes()+b" ")
            with self.assertRaises(ValueError):
                ax.open_model("0.1B",path=path)

    def test_live_weights_not_shadow_targets(self):
        z=ax.extract(self.w,self.heads,self.c)
        z[1024:1056]=0.
        y,_=ax.Compact(z).predict(a.ROLES[0],np.eye(18,dtype=int).tolist())
        self.assertEqual(y.tolist(),[0]*18)

if __name__=="__main__":
    unittest.main()
