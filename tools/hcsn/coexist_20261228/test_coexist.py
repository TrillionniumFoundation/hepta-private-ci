"""Regression tests without corpora, compiler or checkpoint downloads."""
from types import SimpleNamespace
import unittest
import json
import numpy as np
from ..retain_20261228.field import D,Q,Physical
from ..retain_20261228.store import check,record,NONE
from .isolated import ROWS,FREE,Partition,Installed,readout,CONTRAST,synthetic
from .review import ROOT,coordinates,mapping,review


class Coexist(unittest.TestCase):
    def test_pair_index(self):
        np.testing.assert_array_equal(ROWS,coordinates())
        self.assertTrue((FREE[::2]==FREE[1::2]).all())
        self.assertEqual(FREE.sum(),870)

    def test_normalization(self):
        w,n = readout()
        self.assertEqual(n.tolist(),[[44,45,45,45],[64,64,64,64]])
        self.assertEqual(w.tobytes(),mapping().tobytes())
        self.assertTrue((w[:,ROWS]==0).all())
        for i in range(4):
            for j,scale in enumerate((.9,.1)):
                rows = np.arange(2*i+8*j,D,16)
                self.assertAlmostEqual(w[i,rows].astype(float).sum()*2*CONTRAST,scale,places=6)
                np.testing.assert_array_equal(w[i,rows],-w[i,rows+1])

    def test_span(self):
        probes = synthetic()
        np.testing.assert_array_equal(probes[:75],-probes[75:])
        covariance = probes[:75].astype(float)@probes[:75].T/D
        self.assertLess(abs(covariance-np.eye(75)).max(),1.e-7)

    def test_forbidden_rows(self):
        rng = np.random.default_rng(10)
        field = rng.integers(-Q//100,Q//100,size=(4,D),dtype="<i8")
        model = SimpleNamespace(origin=rng.normal(size=(D,D)).astype("<f4"))
        model.origin[ROWS[0]] = np.float32(-0.)
        combined = Partition(model,None).materialize(field)
        unrestricted = Physical(model,None).materialize(field)
        def drive(raw):
            return np.frombuffer(raw,dtype="<f4",offset=D*4*8).reshape(D,D)
        w = drive(combined)
        self.assertEqual(w[ROWS].tobytes(),model.origin[ROWS].tobytes())
        self.assertEqual(w[FREE].tobytes(),drive(unrestricted)[FREE].tobytes())
        self.assertNotEqual(w[ROWS].tobytes(),drive(unrestricted)[ROWS].tobytes())

    def test_tamper_dependency(self):
        m = Installed.__new__(Installed)
        m.cached = {"blocks.0.time.weight":np.zeros((D,D),"<f4"),
                    "blocks.0.time.bias":np.zeros(D,"<f4"),
                    "blocks.0.drive.bias":np.zeros(D,"<f4")}
        m.origin = m.selected = np.zeros((D,D),"<f4")
        m.frozen = m.protected()
        engine = Partition(m,None)
        raw = engine.initial()
        engine.select(raw)
        m.time[ROWS[-1],10] = 1.
        with self.assertRaises(ValueError):
            engine.select(raw)
        m.time.fill(0.)
        broken = bytearray(raw)
        broken[D*4*8] ^= 1
        with self.assertRaises(ValueError):
            engine.select(bytes(broken))

    def test_old_snapshot_rejected(self):
        m = SimpleNamespace(origin=np.zeros((D,D),"<f4"))
        engine = Partition(m,None)
        body = engine.initial()
        owner = [(0,NONE,16,16)]*3
        p = record(Physical.kind,"af"*32,0,owner,body)
        with self.assertRaises(ValueError):
            check(p,engine,"af"*32)
        p = record(engine.kind,"af"*32,0,owner,body)
        with self.assertRaises(ValueError):
            check(p,engine,"0f"*32)

    def test_archive(self):
        got = review(ROOT,None,None,None,None,None)
        self.assertEqual(got["checked"],57)
        saved = json.loads((ROOT/"result.json").read_bytes())
        stage = saved["checkpoints"][-1]["controls"]
        self.assertEqual(stage["patch_after_memory"]["legacy"]["slots"],240)
        self.assertEqual(stage["add_all_rows"]["edited_drive_words"],154*D)


if __name__=="__main__":
    unittest.main()
