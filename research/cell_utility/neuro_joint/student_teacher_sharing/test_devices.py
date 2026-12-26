from unittest import TestCase

from . import devices as d


class Device(TestCase):
    def test_budget(self):
        good = d.Block((110,)*126,1,3,2,92)
        self.assertEqual(d.Block.unpack(good.pack(),1),good)
        for sample in (d.Block((111,)*126,1,3,2,92),d.Block((110,)*126,1,3,8,86)):
            with self.assertRaises(ArithmeticError):
                d.Block.unpack(sample.pack(),1)

    def test_permissions(self):
        worlds = list(d.t.s.stream(d.t.DEV,"original",0,8))
        raw = {x:d.i.F(d.i.p.TOTAL,len(set(worlds))) for x in worlds}
        study = d.i.build(raw)
        _,policy = d.op.solve(study,"binary")
        sample = d.snapshot(worlds,(8,),(study,policy))
        d.Block.unpack(sample,8)
        with d.session([0],d.t.DEV,(study,policy)) as service:
            service.require([0],"repeat",d.GRANT,d.NO)
            service.require([0],"withdraw",d.WITHDRAW,d.OK)
            service.require([0],"closed",d.COLLECT,d.NO)
