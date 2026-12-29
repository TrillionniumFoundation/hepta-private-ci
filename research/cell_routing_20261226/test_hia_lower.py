from pathlib import Path
import tempfile
import unittest

from hia_lower import E2, ROOT, build, lower
from e2_shard import Machine, HEADER, WIDTH, N, Y, reference_local
import test_e2_shard as original


class Translation(unittest.TestCase):
    def test_rejected(self):
        src = (ROOT/"e2_shard.hepta").read_text()
        for old,new in (("program.v8","program.v7"),("compare.ge","compare.bad"),
                        ("buffer.len(start_src)","buffer.len(start_worklen)"),
                        ("start_scratch:u64","start_scratch:u8"),
                        ("transfer_addr:u64","transfer_addr:u32"),
                        ("start_header:u64","start_header:bool"),
                        ("shape_code:u32","shape_code:u64"),
                        ("start_src:readbuf","start_src:mutbuf"),
                        ("done()","does_not_exist()"),
                        ('"function":"combine"','"function":"eliminate"'),
                        ("block done()","block shape()"),
                        ("shape_code:u32","shape_code:unknown")):
            with self.subTest(case=(old,new)), self.assertRaises(ValueError):
                lower(src.replace(old,new,1))
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            build(ROOT/"e2_shard.hepta","0"*64,Path(d)/"x")

    def test_repeat_build(self):
        with tempfile.TemporaryDirectory() as d:
            proof = build(ROOT/"e2_shard.hepta",E2,Path(d)/"x")
            self.assertEqual(proof["objects"]["first"],proof["objects"]["second"])
            for i in ("mulsd","divsd","addsd"):
                self.assertGreater(proof["instructions"][i],0)


class Hardware(original.ABI):
    __unittest_skip__ = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        out = Path(cls.tmp.name)/"test"
        proof = build(ROOT/"e2_shard.hepta",E2,out)
        class FreshMachine(Machine):
            image = proof["objects"]["first"]
        cls.kernel = FreshMachine(out/"a.so")
        cls.raw = WIDTH.pack(.001,*([-.5]*12),1.,*([.25]*Y))*N
        cls.local = HEADER.pack(0)+cls.raw
        cls.result = reference_local(cls.raw)
        cls.merged = HEADER.pack(1)+cls.result

    def test_subnormal(self):
        row = WIDTH.pack(2.**-1074,*([1.]*13),*([-1.]*Y))
        raw = row*N
        result = self.kernel.local(raw)
        self.assertNotEqual(result,bytes(len(result)))
        self.assertEqual(result,reference_local(raw))
