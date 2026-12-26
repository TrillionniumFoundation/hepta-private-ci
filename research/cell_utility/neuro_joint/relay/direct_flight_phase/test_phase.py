from io import BytesIO
from unittest import TestCase
from ..direct_flight_meter.codec import SUPPORT
from ..direct_flight_hintcode.codec import frame
from ..direct_flight_farecode.codec import CODES
from .command import Pending,issue,receipt,response,END
from .run import EDGES,run,HERE
from .stream import item


class Stream(TestCase):
    def test_data(self):
        one = (0,1,0,3000,5,120)
        two = (383,0,3,30,0,25)
        for up in (True,False):
            for n in (0,1,2,3,4,9,384):
                prices = {k:100+k for k in range(n)}
                for partial in ([one],[two],[],*([ [one,two] ] if not up else [])):
                    for answers in ([{}, {383:150}] if up and n<384 else [{}]):
                        raw,_ = frame(143,EDGES,True,up,partial,answers,prices,8)
                        stream = BytesIO(raw+b"X")
                        out = item(2,143,up,"partial",EDGES,lambda m:stream.read(min(m,1)))
                        self.assertEqual(out,("data",tuple(partial),answers,prices,8))
                        self.assertEqual(stream.read(),b"X")
                        for seq,packet in ((143,raw[:-1]),(142,raw)):
                            with self.assertRaises(ValueError):
                                item(2,seq,up,"partial",EDGES,BytesIO(packet).read)

    def test_prices(self):
        for name,g in CODES.items():
            for count in range(9):
                prices = {i:g.project(i,80) for i in range(count)}
                if name=="escape" and count:
                    prices[count-1] = 65535
                raw = g.prefix(prices)+SUPPORT.encode(1,0)
                self.assertEqual(item(2,1,True,name,EDGES,BytesIO(raw).read),("data",(),{},prices,0))

    def test_price_octets(self):
        for c in CODES.values():
            for raw in (bytes([255])*40,bytes([254])+bytes([255])*39):
                with self.assertRaises(ValueError):
                    c.receive(11,BytesIO(raw).read)

    def test_events(self):
        raw = issue(1,1,"invite",0,383,90)
        for t,p in ((1,raw[:-1]),(2,raw),(1,END),(144,END),(1,b"\xff\xef\x00")):
            with self.assertRaises(ValueError):
                item(1,t,False,"partial",EDGES,BytesIO(p).read)
        with self.assertRaises(ValueError):
            item(1,144,True,"partial",EDGES,BytesIO(END).read)
        with self.assertRaises(ValueError):
            item(1,144,True,"partial",EDGES,BytesIO(SUPPORT.encode(144,0)).read,True)
        with self.assertRaises(ValueError):
            receipt(1,b"\x00\x02")
        with self.assertRaises(ValueError):
            response(1,b"\x00\x01\x02")

    def test_pending(self):
        p = Pending(1,1,1)
        with self.assertRaises(ValueError):
            p.complete()
        p.take(("decision",1,0))
        with self.assertRaises(ValueError):
            p.complete()
        p.finish_reply(1)
        with self.assertRaises(ValueError):
            p.take(("decision",1,1))
        p.take(("invite",0,7,71))
        p.finish_reply(0,0)
        with self.assertRaises(ValueError):
            p.take(("invite",0,7,71))
        with self.assertRaises(ValueError):
            p.take(("result",0,0))
        p.take(("invite",3,383,0))
        p.finish_reply(3,1)
        with self.assertRaises(ValueError):
            p.complete()
        p.take(("result",3,0))
        p.finish_reply(3)
        with self.assertRaises(ValueError):
            p.take(("result",3,0))
        p.complete()
        with self.assertRaises(ValueError):
            p.complete()

    def test_published(self):
        import json
        self.assertEqual(run(),json.loads((HERE/"results.json").read_bytes()))
