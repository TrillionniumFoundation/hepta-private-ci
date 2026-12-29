import json
from pathlib import Path
import tempfile
import unittest
import numpy as np

from .codec import pack, unpack, digest
from .evaluate import scenarios
from .program import build
from .runtime import Reader
from .session import Cell
from .transfer import mixture, contexts


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        build("smoke",self.dir/"source")
        pack(self.dir/"source",self.dir/"packed")
        unpack(self.dir/"packed",self.dir/"restored")
        self.m = Reader(self.dir/"restored")
        self.addCleanup(self.m.close)
        self.c = Cell(self.m,self.m.identity,"fixture")
        self.events = scenarios()[1][-1,:12,:16].copy()

    def test_chunk_and_veto(self):
        self.events[3,12:] = 0
        whole = self.c.run(self.events,"fixture",0,0)
        self.assertEqual(whole["proposal"][3],0)
        c = Cell(self.m,self.m.identity,"fixture")
        a = c.run(self.events[:4],"fixture",0,0)
        b = c.run(self.events[4:],"fixture",4,0)
        self.assertEqual(whole["proposal"],a["proposal"]+b["proposal"])
        for k,v in whole["signals"].items():
            np.testing.assert_allclose(v,a["signals"][k]+b["signals"][k],atol=2e-5,rtol=0)

    def test_bad_events_do_not_move_cursor(self):
        for col,bad in [(0,2),(7,.1),(8,np.nan),(12,.999999)]:
            events = self.events.copy()
            events[0,col] = bad
            with self.assertRaises(ValueError):
                self.c.run(events,"fixture",0,0)
        for src,at,g in [("other",0,0),("fixture",1,0),("fixture",0,1)]:
            with self.assertRaises(ValueError):
                self.c.run(self.events,src,at,g)
        self.assertEqual((self.c.cursor,self.c.generation,self.c.state),(0,0,None))

    def test_edit_and_rollback(self):
        p = self.dir/"patch.npz"
        source = {k:self.m.pair("heads."+k)[0] for k in ("CTRL","ACT")}
        np.savez(p,**source,prices=np.ones(4),parent="other")
        with self.assertRaises(ValueError):
            self.c.adopt(0,p,digest(p))
        np.savez(p,**source,prices=np.ones(4),parent=self.m.identity)
        with self.assertRaises(ValueError):
            self.c.adopt(0,p,"wrong")
        self.c.adopt(0,p,digest(p))
        self.assertEqual(self.c.generation,1)
        with self.assertRaises(ValueError):
            self.c.adopt(0)
        self.c.adopt(1)
        self.assertEqual((self.c.policy,self.c.generation),("base",2))

    def test_mixture_is_causal(self):
        _, x, _, _ = contexts()
        inputs = x[:,:,:4].copy()
        models = [np.full_like(inputs,q) for q in (.10,.51,.91)]
        p = mixture(models, inputs)
        inputs[:,10:] *= -1
        m = mixture(models, inputs)
        np.testing.assert_array_equal(p[:,:10],m[:,:10])
        self.assertGreater(abs(m[:,10:]-p[:,10:]).max(),.01)

    def test_reconstruction_rejects_damaged_archive(self):
        target = self.dir/"mutated"
        path = self.dir/"packed"/"manifest.json"
        m = json.loads(path.read_text())
        m["tensors"][0]["payload_sha256"] = "a"*64
        path.write_text(json.dumps(m))
        with self.assertRaises(ArithmeticError):
            unpack(self.dir/"packed",target)
        self.assertFalse(target.exists())
