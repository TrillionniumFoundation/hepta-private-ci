from unittest import TestCase

from ..direct_bids.bids import BASE,FIXED,MAXIMUM,RESPONSE
from ..direct_bids.test_bids import message
from ..direct_history.wire import RAW
from ..direct_shards.wire import COUNT,frame
from ..direct_stream.test_stream import synthetic
from .protocol import HIGH,LOW,MINI,SURCHARGE,authorize,frontier,inspect,offer,transfer
from .replay import panel


def bids(n):
    packets = [message(i,1) for i in range(1,8)]
    result = []
    for node,raw in enumerate(packets,1):
        credit = len(raw)-int(node<=n)
        initial = offer(node,1,credit,len(raw),LOW,False,raw)
        result.append(inspect(node,1,initial,LOW))
    return result,packets


class Hybrid(TestCase):
    def test_frontier(self):
        for n in range(8):
            data,raw = bids(n)
            fee = sum(map(len,raw))+n*SURCHARGE+sum(FIXED.values())
            limit = fee-sum(b.credit for b in data)
            ok = authorize(limit,LOW,data)
            self.assertTrue(ok["take"])
            self.assertEqual(ok["short"],n)
            self.assertEqual(ok["balance"],0)
            self.assertEqual(transfer(1,ok,data,raw),raw)
            denied = authorize(limit-1,LOW,data)
            self.assertFalse(denied["take"])
            self.assertEqual(transfer(1,denied,data,raw),[])
            self.assertEqual(denied["fees"]["denial"],7*RESPONSE)
            self.assertEqual(denied["fees"]["grant"]+denied["fees"]["missing"],0)
            with self.assertRaises(ValueError):
                transfer(1,ok,data,[raw[0][:-1],*raw[1:]])

    def test_exhaustion(self):
        raw = frame(RAW,1,1,COUNT.pack(1)+bytes(340+144),bits=4,seq=1)
        self.assertEqual(len(raw),MAXIMUM)
        for r,n in ((LOW,BASE),(HIGH,MAXIMUM)):
            msg = offer(1,1,BASE,len(raw),r,False,raw)
            self.assertEqual(len(msg),n)
            a = inspect(1,1,msg,r)
            record = authorize(0,r,[a]*7)
            self.assertEqual(record["draw"],7*r)
            self.assertFalse(record["take"])

    def test_malformed(self):
        for n in (1,168,509,512):
            with self.assertRaises(ValueError):
                inspect(1,1,frame(MINI,1,n,COUNT.pack(24),seq=1),LOW)
        raw = message(1,1)
        c = offer(1,1,BASE,len(raw),LOW,False,raw)
        for blob in (c[:-1],c+b"\x00",frame(MINI,1,300,COUNT.pack(23),seq=1)):
            with self.assertRaises(ValueError):
                inspect(1,1,blob,LOW)
        with self.assertRaises(ValueError):
            inspect(1,2,c,LOW)
        with self.assertRaises(ValueError):
            inspect(1,1,c,LOW-1)

    def test_profile(self):
        levels = [22,28,100,505,21,4,-8]
        records = [(90,levels),(300,levels),(500,levels),(600,levels)]
        test = frontier(records)
        self.assertEqual(test["feasible"],28)
        self.assertEqual(test["uniform"],505)
        self.assertEqual(test["personal"],22+28+100+505+3*21)
        self.assertEqual(test["low_margin"],-120)
        self.assertIsNone(frontier([(-1,levels),*records[1:]])["feasible"])

    def test_late(self):
        data = synthetic()
        results,_ = panel([data[1],data[3],data[1],data[0]],None)
        for v in results:
            self.assertEqual(v["reference"],v["methods"]["complete"]["digest"])
        retired,_ = panel(data,None)
        self.assertTrue(any(row["methods"]["mixed"]["ledger"][0]["short"] for row in retired))
