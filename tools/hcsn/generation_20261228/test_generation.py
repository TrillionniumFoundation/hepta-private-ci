from pathlib import Path
import tempfile
import unittest

import numpy as np

from . import birth,experiment,simulate,world


class Generation(unittest.TestCase):
    def setUp(self):
        self.physical = np.zeros(birth.SHAPE,dtype="<f4")
        self.coef = np.full(2,.25,"<f4")
        self.raw = birth.pack(self.physical,self.coef)
        self.x = np.array([[1,3,0,1,2,3,3]],dtype="i1")
        self.y = np.array([[1,1,0,1,1,0,0]],dtype="i1")
        self.basis = self.physical.copy()
        self.basis[0,:,0] = 1.
        self.basis[1,:,1] = 1.

    def test_freeze(self):
        self.assertEqual(experiment.frozen(),experiment.LOCK.read_bytes())
        seeds = [s for pair in experiment.PLAN for s in pair]+[experiment.FINAL[0]]
        self.assertEqual(len(set(seeds)),9)
        self.assertNotIn(941894,seeds)

    def test_input(self):
        self.assertEqual(birth.agreement(self.x,self.y),(6,2,3))
        with self.assertRaises(ValueError):
            birth.agreement(self.x,self.y.astype(float))
        self.y[0,2] = 1
        with self.assertRaises(ValueError):
            birth.agreement(self.x,self.y)

    def test_child(self):
        raw = birth.propose(self.raw,self.basis,self.x,self.y)
        self.assertEqual(raw,experiment.isolated(self.raw,self.basis,self.x,self.y))
        w,c = birth.unpack(raw)
        self.assertEqual(w.nbytes+8,birth.LENGTH)
        self.assertTrue(np.array_equal(w[0],w[1]))
        self.assertTrue(np.all(w[:,:,2:]==0))
        np.testing.assert_allclose(w[0,0,:2],[sum(c.astype(float))-.5,c[0]-.25])
        self.assertEqual(birth.propose(raw,self.basis,self.x*0,self.y*0),raw)

    def test_lineage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"proposal"
            identity = experiment.write(path,self.raw)
            self.assertEqual(experiment.restore(path,identity),self.raw)
            with self.assertRaises(FileExistsError):
                experiment.write(path,self.raw)
            path.write_bytes(self.raw[:-1]+b"X")
            with self.assertRaises(ValueError):
                birth.read(path,identity)
        with self.assertRaises(ValueError):
            birth.unpack(b"")
        self.physical[0,2,3] = np.nan
        with self.assertRaises(ValueError):
            birth.pack(self.physical,self.coef)

    def test_omission(self):
        v = np.array([0,0,0],dtype=object)
        for candidate,accept in [([5,-2,2],False),([5,-2,3],True),([5,0,0],False),
                                 ([0,0,0],False),([-1,-1,-1],False)]:
            self.assertIs(world.gate(v,np.array(candidate,dtype=object)),accept)
        with self.assertRaises(ValueError):
            world.gate(v,v.astype(float))

    def test_score(self):
        log = world.world(91,3)
        moves = np.zeros((3,48),dtype="i1")
        self.assertEqual(list(world.raw(log,moves)),[0,0,0])
        moves[log[3][:,:,0]] = 1
        actual = world.raw(log,moves)
        for i,row in enumerate(moves):
            val = sum((int(log[1][i,j,0])<<58)-int(float(log[2][i,j,0])*2**58)
                      for j,a in enumerate(row) if a)
            self.assertEqual(actual[i],val)
        moves[:] = 1
        with self.assertRaises(ValueError):
            world.raw(log,moves)

    def test_prefix(self):
        log = world.world(92,3)
        moves,_,_ = simulate.run(None,self.raw,log,"compact")
        p,h,c,l = [v.copy() for v in log]
        h[:,17:] = 1-h[:,17:]
        c[:,18:] = .43
        l[:,18:] = False
        p[:] = 0
        changed,_,_ = simulate.run(None,self.raw,(p,h,c,l),"compact")
        np.testing.assert_array_equal(moves[:,:18],changed[:,:18])
        self.assertFalse(changed[:,18:].any())
        unseen = moves[:,:,None]!=world.LANES
        h = log[1].copy()
        h[unseen] = 1-h[unseen]
        changed,_,_ = simulate.run(None,self.raw,(p,h,*log[2:]),"compact")
        np.testing.assert_array_equal(moves,changed)
