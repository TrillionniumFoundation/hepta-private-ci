import unittest

from . import pack


class Wire(unittest.TestCase):
    def test_mask(self):
        key = (41,4,3,2,1,b"x")
        other = (41,4,3,2,1,b"y")
        rows = [[(key,v)]*8 for v in (True,True,False)]
        data = ([(0,0,0),(14,1,1),(5,2,2)],rows)
        body,size = pack.model(data,0,[(0,key,[0,1,0,0,1,1,0,0],""),
                                     (1,other,[0]*8,"")])
        self.assertEqual(size,6)
        self.assertEqual(body[7],0)
        self.assertEqual(body[63],1)
        self.assertEqual(body[119],0)
        self.assertEqual(body[-3],0)
        self.assertEqual(body[-2:],bytes([50,0]))

    def test_panel(self):
        self.assertEqual(pack.PANEL.size,10)
        self.assertEqual(pack.TAG,b"HED1")
