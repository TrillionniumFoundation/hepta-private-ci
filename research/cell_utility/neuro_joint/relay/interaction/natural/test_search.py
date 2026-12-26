from unittest import TestCase

import numpy as np

from ...corpus import Corpus
from ..contrasts import REACH
from ..probes import design
from .scoring import replay
from .search import EYE,direct,folds,masks,moments,project,reduce_system,risk
from .wire import orient


class Search(TestCase):
    def setUp(self):
        rng = np.random.default_rng(991)
        counts = rng.integers(1,12,60)
        ids = np.repeat(np.arange(60),counts)
        self.data = Corpus(rng.normal(size=(len(ids),320)),rng.integers(0,2,len(ids)),ids,
                           np.arange(60)%2,np.array([]),{})

    def test_fold_roles(self):
        a,b = folds(self.data)
        ids = self.data.ids
        self.assertFalse(set(ids[a])&set(ids[b]))
        self.assertEqual(set(ids[a])|set(ids[b]),set(np.flatnonzero(self.data.half==0)))

    def test_block_elimination(self):
        a,b = folds(self.data)
        x,y = self.data.x,self.data.y
        basis = project(x[a],y[a])
        train = moments(self.data,a,basis,False)
        test = moments(self.data,b,basis,True)
        reduced = reduce_system(train,test)
        features = design(x[b],basis)
        ids = self.data.ids[b]
        for mask in (np.zeros(28,bool),EYE[3],REACH[1735],np.ones(28,bool)):
            w,_ = direct(train,mask)
            error = (features@w-y[b])**2
            macro = np.mean([error[ids==j].mean() for j in np.unique(ids)])
            self.assertAlmostEqual(risk(reduced,mask),float(macro),places=10)
        with self.assertRaises(ValueError):
            moments(self.data,np.delete(b,np.flatnonzero(np.diff(ids)==0)[0]),basis,True)

    def test_orientation(self):
        for mask in REACH:
            runs,stats = orient(mask)
            self.assertEqual(len(runs),16)
            self.assertEqual(stats["maximum"],2)
        groups = masks(dict(exact=1,worst=33,marginal=52),np.arange(28),42)
        for key,mask in groups.items():
            _,log = orient(mask)
            load = np.add(log["sends"],log["receives"])
            self.assertEqual(log["maximum"],(int(load.max())+1)//2)
            if key.startswith("top"):
                self.assertEqual(mask.sum(),int(key[3:]))

    def test_wire(self):
        x,y = self.data.x,self.data.y
        basis = project(x,y)
        train = moments(self.data,np.arange(len(y)),basis,False)
        models = dict(local=basis[0],offset=basis[1])
        graphs = {}
        for j,mask in enumerate((EYE[4],REACH[2],np.ones(28,bool))):
            models[str(j)] = direct(train,mask)[0]
            graphs[str(j)] = dict(edges=orient(mask)[0])
        _,errors = replay(x,models,graphs)
        self.assertLess(max(errors.values()),1e-5)
        graphs['1']['edges'].pop()
        self.assertGreater(replay(x,models,graphs)[1]['1'],1e-5)
