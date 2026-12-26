from itertools import product
from unittest import TestCase

from .route import join,accept,select,EMPTY,CONFLICT,global_routes
from .boundary import Clause
from ..scope.registry import MARK,Request


class Routing(TestCase):
    def test_laws(self):
        states = [EMPTY,*product((1,2),(0,1,2,CONFLICT))]
        for a,b,c in product(states,repeat=3):
            self.assertEqual(join(a,a),a)
            self.assertEqual(join(a,b),join(b,a))
            self.assertEqual(join(join(a,b),c),join(a,join(b,c)))
        self.assertEqual(select([(1,0),(1,1),(2,1)]),1)
        self.assertEqual(select([(1,0),(1,1)]),-1)
        self.assertEqual(select([(2,1),(2,0),(1,0)]),-1)
        self.assertEqual(accept(3,"prefix"),EMPTY)
        with self.assertRaises(ValueError):
            accept(-1,"literal")

    def test_examples(self):
        names = ["Lane","Green Lane"]
        gates = [Clause([Request(j,s+" ran","{} ran",s,"go",3,0)],
                        {(MARK,"ran"):frozenset({"go"})}) for j,s in enumerate(names)]
        queries = ["Lane ran","Green Lane ran","Teacher. Lane ran","Teacher Lane ran","Lane ran Lane"]
        self.assertEqual([gates[0].classify(s)[1] for s in queries],
                         ["literal","prefix","sentence","prefix","off"])
        self.assertEqual(global_routes(gates,queries),[(0,1),(32,1),(0,1),(-1,0),(-1,0)])

    def test_groups(self):
        try:
            import torch
        except ImportError:
            self.skipTest("requires Torch")
        from types import SimpleNamespace
        from unittest.mock import patch
        from .run import distributed
        def stub(net,panel,local_ids,new,cols,models,controls,how):
            on = local_ids>=0
            out = panel.original.clone()
            out[on,0] = new[local_ids[on]].float()
            return out,local_ids[on].float()+1,local_ids==2
        panel = SimpleNamespace(original=torch.zeros(6,2))
        ids = torch.tensor([35,-1,2,66,38,0])
        banks = [(None,)*5]*3
        with patch("neuron_write.context.run.apply",side_effect=stub):
            z,s,fail = distributed(None,panel,ids,banks,torch.arange(96))
        self.assertEqual(z[:,0].tolist(),[35,0,2,66,38,0])
        self.assertEqual(s.tolist(),[4,3,3,7,1])
        self.assertEqual(torch.where(fail)[0].tolist(),[2,3])
