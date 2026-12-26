from unittest import TestCase
from unittest.mock import patch

from ..direct_bitstar.reference import Board,route
from ..direct_cache.codec import pack
from ..direct_cache.test_cache import RANDOM,fixture
from ..direct_cache.wire import DOWN,UP,Prior,source
from ..direct_process.test_process import sample
from ..transport.frames import HEADER
from .replay import Journal,wave
from .wire import HELD,LOSSES,POLICIES,accept,opening


class Session(TestCase):
    @classmethod
    def setUpClass(cls):
        history = [[] for _ in range(8)]
        boards = [Board(i,w,history,None,None) for i,w in enumerate(sample(),1)]
        cls.record = route(boards,0,"cycle",None)[0][1]
        cls.plan = boards[1].candidates[cls.record.root]
        cls.stable = Prior(1,source(cls.plan.links[0][1],DOWN,1,2).current)

    def test_declare(self):
        item = fixture(UP)
        for policy in POLICIES:
            for seq in (0,1,2,3,None):
                old = Prior(seq,RANDOM) if seq is not None else None
                msg = opening(item,policy,old)
                got,flag = accept(msg,1,2,policy)
                self.assertEqual(got,item.original())
                self.assertEqual(flag,seq==1 and policy in ("held","version"))
                for damaged in (b"",msg[:-1],msg+b"x"):
                    with self.assertRaises(ValueError):
                        accept(damaged,1,2,policy)
        msg = opening(item,"version",self.stable)
        with self.assertRaises(ValueError):
            accept(msg[:20]+bytes([2])+msg[21:],1,2,"version")
        with self.assertRaises(ValueError):
            accept(msg,1,2,"held")
        with self.assertRaises(ValueError):
            accept(opening(item,"held",self.stable),1,2,"absolute")
        first = fixture(UP,seq=1)
        with self.assertRaises(ValueError):
            accept(first.wrap(HELD,opening(first,"held",None)[20:]),1,1,"held")

    def test_held(self):
        v = self.stable.raw
        self.assertEqual(len(pack(v))-len(pack(v,v))-1,10)
        for loss in LOSSES:
            fees = {}
            for policy in POLICIES:
                log = Journal()
                new,data,_ = wave(self.plan,self.record,2,policy,loss,[self.stable]*8,log)
                self.assertTrue(log.confirmed)
                self.assertEqual(new,[Prior(2,self.stable.raw)]*8)
                self.assertEqual(data[4],0 if policy in ("absolute","wide") or loss=="root" else
                                 5 if policy in ("held","version") and loss=="before" else 7)
                self.assertEqual(data[6],2 if data[4]==7 and loss in ("after","before") else 0)
                fees[policy] = data[-1]
            self.assertEqual(fees["held"]+7,fees["version"])
            if loss!="after":
                self.assertLessEqual(fees["held"],fees["absolute"])

    def test_incomplete(self):
        log = Journal()
        with patch(__package__+".replay.audit") as verify:
            with self.assertRaises(ValueError):
                wave(self.plan,self.record,2,"held","after",[self.stable]*8,log,reply=lambda *args:b"")
            verify.assert_not_called()
        self.assertFalse(log.confirmed)
        self.assertGreater(log.upload,7*HEADER.size)
        self.assertEqual(log.delivery.request,[21])
        self.assertEqual(log.delivery.response,[0])
        self.assertEqual(log.delivery.total(),sum(log.delivery.primary)+21)
        self.assertEqual(len(log.delivery.primary),7)
        with patch("neuro_joint.relay.direct_cache.replay.acknowledge",side_effect=ValueError("echo")):
            log = Journal()
            with self.assertRaises(ValueError):
                wave(self.plan,self.record,2,"held","before",[self.stable]*8,log)
            self.assertFalse(log.confirmed)
