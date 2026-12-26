from unittest import TestCase
from ..direct_flight_half.test_half import EDGES
from ..direct_flight_meter.codec import SUPPORT
from .quick import CODECS


class Fast(TestCase):
    def test_both(self):
        keys = tuple(range(32))
        row = (0,0,3,300,35,100)
        for parts,reply,up in (((),{},True),((),{},False),((row,),{},True),
                              ((row,),{37:3},True),((row,),{},False)):
            for n in range(33):
                for v in (0,65535):
                    prices = {k:v for k in keys[:n]}
                    for delta in (0,1,1<<383):
                        original = {}
                        for name,(send,read) in CODECS.items():
                            raw = send(1,EDGES,up,parts,reply,prices,delta,keys)
                            self.assertEqual(read(1,EDGES,up,raw,keys),(parts,reply,prices,delta))
                            key = name.split("_")[0]
                            self.assertEqual(raw,original.setdefault(key,raw))
                            if name.endswith("fast"):
                                for bad in (b"",raw[:-1],raw+b"\x00"):
                                    with self.assertRaises(ValueError):
                                        read(1,EDGES,up,bad,keys)

    def test_invalid(self):
        for name in ("literal_fast","ordinal_fast"):
            send,read = CODECS[name]
            for t in (0,-1,12,144,145):
                with self.assertRaises(ValueError):
                    send(t,EDGES,True,(),{},{},0,range(32))
                with self.assertRaises(ValueError):
                    read(t,EDGES,True,SUPPORT.encode(1,0),range(32))
            with self.assertRaises(ValueError):
                send(1,EDGES,True,(),{},{1:65536},0,range(32))
            with self.assertRaises(ValueError):
                read(1,EDGES,True,b"\xff",range(32))
            with self.assertRaises(ValueError):
                send(1,EDGES,True,(),{1:3},{1:3},0,range(32))
