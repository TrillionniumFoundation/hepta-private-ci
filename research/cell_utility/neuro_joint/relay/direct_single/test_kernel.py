from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from ..direct_bitstar.reference import Board,route
from ..direct_cache.wire import DOWN,UP
from ..direct_process.test_process import sample
from .build import compile_c
from .checks import compare
from ..direct_absolute.replay import messages,receive
from .replay import METHODS,connections,exercise,prepare,wave


class Packets(TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as tmp:
            cls.c,_,_ = compile_c(Path(tmp)/"kernel.so")
        hist = [[] for _ in range(8)]
        boards = [Board(t,w,hist,None,None) for t,w in enumerate(sample(),1)]
        cls.record = route(boards,0,"price",None)[0][1]
        cls.plan = boards[1].candidates[cls.record.root]

    def test_native(self):
        tests = compare(dict(c=self.c))
        self.assertEqual(tests["bits"],list(range(8)))
        self.assertEqual(tests["modes"],list(range(4)))
        self.assertEqual(tests["ties"],32)
        self.assertEqual(tests["illegal"],31)

    def test_reuse(self):
        with connections() as ports:
            for d in (UP,DOWN):
                case = prepare(self.plan,d,2)
                for name in METHODS:
                    kernel = Mock(wraps=self.c) if name!="raw" else None
                    costs,_ = exercise(ports,d,2,case,name,kernel)
                    if kernel:
                        expected = 1 if d==DOWN and name.endswith("_once") else 7
                        self.assertEqual(kernel.encode.call_count,expected)
                        self.assertEqual(kernel.decode.call_count,7)
                    self.assertEqual(len(costs),7)

    def test_framing(self):
        for d in (UP,DOWN):
            case = prepare(self.plan,d,2)
            data = messages(case.sources,d,"c_once",self.c)[0]
            for x in (b"",data[:-1],data+b"\0"):
                with self.assertRaises(ValueError):
                    receive(x,d,1,2,self.c)
            for di,slot,seq in [(1-d,1,2),(d,1,1),(d,2,2)]:
                with self.assertRaises(ValueError):
                    receive(data,di,slot,seq,self.c)

    def test_wave(self):
        with connections() as ports:
            costs,clock = wave(ports,2,self.plan,self.record,0,dict(hia=self.c,c=self.c,c0=self.c,h0=self.c))
            self.assertEqual(840+sum(map(sum,costs["raw"])),sum(self.record.bill.values()))
            self.assertEqual(set(clock["trials"]),set(METHODS))
