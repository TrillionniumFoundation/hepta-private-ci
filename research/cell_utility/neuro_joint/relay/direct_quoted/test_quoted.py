from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from ..direct_bids.bids import BASE,RESPONSE
from ..direct_bids.test_bids import message
from ..direct_process.test_process import sample
from ..direct_schur.project import DIRECTION
from ..model import check
from ..transport.client import pair
from ..transport.frames import HEADER,transmit
from .reference import expected
from .stream import Declined,Group,Quoted


def endpoints(stack,credit):
    roots,peers = [],[]
    for i in range(1,8):
        a,b = pair()
        stack.callback(a.close)
        stack.callback(b.close)
        roots.append(Quoted(a,i,1,1,True))
        remote = Quoted(b,i,1,1,False,credit)
        packet = message(i,1)
        *_,kind,_,n,_ = HEADER.unpack_from(packet)
        remote.send(kind,packet[HEADER.size:],n)
        peers.append(remote)
    return roots,peers


class Quote(TestCase):
    def test_prepaid(self):
        with ExitStack() as stack:
            roots,peers = endpoints(stack,BASE)
            group = Group(roots,0)
            with self.assertRaises(Declined) as failure:
                for ch in group:
                    ch.take()
            bill = failure.exception.args[0]
            self.assertFalse(bill["take"])
            self.assertEqual(bill["fees"]["decision"],7*RESPONSE)
            self.assertGreater(bill["draw"],0)
            for ch in peers:
                with self.assertRaises(Declined):
                    ch.take()
                with self.assertRaises(ValueError):
                    ch.export()
            with self.assertRaises(ValueError):
                group.export()

    def test_grant_and_missing_receipt(self):
        with ExitStack() as stack:
            roots,peers = endpoints(stack,1000)
            group = Group(roots,0)
            for i,ch in enumerate(group,1):
                self.assertEqual(ch.take(),message(i,1))
            self.assertTrue(group.record["take"])
            for ch in group:
                ch.send(DIRECTION,bytes(144))
            for root,peer in zip(roots,peers,strict=True):
                peer.take()
                self.assertEqual(peer.offer.credit,root.offer.credit)
                self.assertEqual(peer.log.digest(),root.log.digest())
                with self.assertRaises(ValueError):
                    root.export()
            with self.assertRaises(ValueError):
                group.export()

    def test_version(self):
        a,b = pair()
        with a,b:
            root = Quoted(a,1,2,1,True)
            raw = message(1,1)
            transmit(b,1,1,HEADER.unpack_from(raw)[3],1,2,raw[HEADER.size:])
            with self.assertRaises(ValueError):
                root.take()

    def test_reference(self):
        proofs = expected(sample())
        for panel in proofs:
            for old,bill,credit in panel:
                self.assertEqual(sum(credit),old.ledger[0])
                self.assertEqual(bill["charged"],old.ledger[2]-8)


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
        proofs = expected(waves)
        with Cluster(records) as cluster:
            for root in (0,6):
                result,_ = measure(cluster,waves,proofs[root],1,root,1)
                print(root,result)
            check(cluster.version==64,"smoke")
        print(cluster.cost)


if __name__=="__main__":
    smoke()
