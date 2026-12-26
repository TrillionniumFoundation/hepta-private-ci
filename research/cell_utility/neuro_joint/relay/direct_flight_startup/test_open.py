from unittest import TestCase
from ..direct_flight.simulator import digest
from ..direct_flight_graph.wire import accept
from .codec import scatter,gather,upload,opened,confirm,downstream,restore,MODES,LIMIT
from .workers import launch,scenario

TAG = bytes.fromhex(digest(["startup","check"]))


class TestOpen(TestCase):
    def test_basis(self):
        for i in range(8):
            for word in (0,LIMIT-1,*(1<<i for i in range(48))):
                v = scatter(i,word)
                self.assertEqual(gather(i,v),word)
                if i:
                    for flag in (None,False,True):
                        raw = upload(i,TAG,v,flag)
                        self.assertEqual(opened(i,TAG,raw,flag is not None),(v,flag))
                        accept(raw,confirm(raw),7 if flag is None else 8+flag,i,0)
        self.assertEqual({m for m,_,_ in scenario(256)[1]},set(range(256)))

    def test_personal(self):
        shards = [scatter(i,LIMIT-2-i) for i in range(8)]
        for i in range(1,8):
            raw = downstream(i,TAG,shards)
            self.assertEqual(restore(i,TAG,raw,shards[i]),sum(shards))

    def test_order(self):
        values = [launch(mode,2,mode=="integrated")[0] for mode in MODES]
        self.assertEqual(len({r["receipt"] for r in values}),1)
        self.assertEqual([r["bytes"] for r in values],[3080,3094,2744,2758,2744])

    def test_wrong_contract(self):
        with self.assertRaises(ValueError):
            upload(2,TAG,scatter(3,123),True)
        with self.assertRaises(ValueError):
            scatter(3,LIMIT)
        raw = upload(2,TAG,0,True)
        for tag,payload,mode in ((TAG,raw,False),(TAG,raw[:-1],True),(bytes(32),raw,True)):
            with self.assertRaises(ValueError):
                opened(2,tag,payload,mode)
        with self.assertRaises(ValueError):
            accept(raw,confirm(upload(2,TAG,0,False)),9,2,0)

    def test_missing(self):
        with self.assertRaises((ValueError,EOFError,OSError)):
            launch("integrated",2,omitted=2)
