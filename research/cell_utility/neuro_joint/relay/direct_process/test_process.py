from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from ..direct_history.wire import ACK,ZIPPED
from ..direct_schur.project import DIRECTION,INSTALL,TERMS
from ..direct_stream.test_stream import synthetic
from ..model import check
from ..transport.client import pair
from ..transport.frames import transmit
from .protocol import Link,admit,schedule
from .reference import replay


def sample():
    waves = synthetic()
    result = []
    for j,wave in enumerate(waves):
        base = waves[1+j%2*2]
        result.append([(x,y,np.full(len(y),8*j+i)) for i,(x,y,_) in enumerate(base)])
    return result


def before_ack(link):
    link.mark(ZIPPED,2,bytes(154))
    link.mark(DIRECTION,1,bytes(144))
    link.mark(TERMS,1,bytes(27))
    link.mark(INSTALL,1,bytes(23))


class Protocol(TestCase):
    def test_frames(self):
        a,b = pair()
        with a,b:
            link = Link(b,1,2,2,True)
            transmit(a,1,2,ZIPPED,1,10,bytes(200))
            with self.assertRaises(ValueError):
                link.take()
            with self.assertRaises(ValueError):
                link.mark(DIRECTION,1,bytes(144))
        a,b = pair()
        with a,b:
            link = Link(b,1,2,2,True)
            a.sendall(b"abc")
            a.close()
            with self.assertRaises(EOFError):
                link.take()

    def test_missing(self):
        a,b = pair()
        with a,b:
            link = Link(b,1,2,2,True)
            before_ack(link)
            with self.assertRaises(ValueError):
                link.export()
            transmit(a,2,2,ACK,1,1,b"\x00")
            with self.assertRaises(ValueError):
                link.take()
            a.close()
            with self.assertRaises(EOFError):
                link.take()
            with self.assertRaises(ValueError):
                link.export()

    def test_budget(self):
        with self.assertRaises(ValueError):
            admit(0,100,100)
        with self.assertRaises(ValueError):
            schedule(synthetic()[0],1,0)
        bill,_ = schedule(sample()[0],1,0)
        self.assertEqual(bill[3],bill[0]-bill[2])

    def test_feedback(self):
        waves = sample()
        other = waves.copy()
        other[0] = [(x,1-y,ids) for x,y,ids in waves[0]]
        a,b = replay(waves),replay(other)
        for x,y in zip(a,b,strict=True):
            self.assertEqual(x[0].answers,y[0].answers)
            self.assertNotEqual(x[1].answers,y[1].answers)


def smoke():
    from ..direct_native.build import compile_c
    from ..direct_word.word import assemble
    from .client import Cluster
    from .run import measure
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        _,_,h,_ = assemble(folder/"inline.so",True)
        c,_ = compile_c(folder/"c.so")
        records = [(name,str(folder/(name+".so")),v["image"]) for name,v in (("inline",h),("c",c))]
        waves = sample()
        expected = replay(waves)
        with Cluster(records) as cluster:
            for root in (0,6):
                result,_ = measure(cluster,waves,expected[root],1,root,1)
                print(root,result)
            check(cluster.version==64,"smoke")
        print(cluster.cost)


if __name__=="__main__":
    smoke()
