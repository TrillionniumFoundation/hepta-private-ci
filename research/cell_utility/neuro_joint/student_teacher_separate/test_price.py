from unittest import TestCase
from . import price as p


class Budget(TestCase):
    def test_width(self):
        cfg=p.settings(16,1024,5,{75:4,90:p.g.OFF},bytes(142))
        self.assertEqual(len(cfg),166)
        self.assertEqual(cfg[:4],bytes([8,5,16,0]))
        self.assertEqual(int.from_bytes(cfg[16:24],"little"),p.g.OFF)

    def test_ranges(self):
        row=dict(cuts=[0,p.g.OFF],power=[[1,7,0,0,3],[0,p.g.R,0,0,0]])
        found=p.summary({1:dict(application={1:{2:row}})})
        self.assertEqual(found,dict(positive=1,permitted=1,nonzero=1,not_certain=1,points=2))
