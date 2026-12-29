"""Direct ABI regression, asymmetric rounding, mutations, and separation of generations."""
import json
import tempfile
import unittest
from pathlib import Path

from .native import F,H,T,U,Controller,need,pack,reference,sha,trunc
from .qualify import corners,service_set
from .bindings import verify,run


class TestTemporal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.h=Controller(cls.tmp.name)
        cls.root=Path(__file__).resolve().parents[3]/"research"
        cls.sample=cls.root/"hcsn_int01_v2_20261229"

    def test_lengths(self):
        a=service_set(self.h)
        self.assertEqual(a["status_counts"],{0:79,1:12,2:5,3:4,4:3,5:1})
        self.assertEqual(a["other_length_pairs"],1680)

    def test_high_carry(self):
        a=corners(self.h)
        self.assertEqual((a["cases"],a["at_max_bits"]),(4543,96))

    def test_endpoint(self):
        for d in (-H,0,H):
            for e in (1,U):
                self.assertEqual(self.h.checked(d*F,d,T,e),(d*F,d))

    def test_remainder(self):
        for x,d,t,e in ((-1,0,1,1),(-3,0,2,3),(-F,0,T,1),(-F-1,1,U>>30,U)):
            a,b=self.h.checked(x,d,t,e)
            self.assertEqual((-a,-b),self.h.checked(-x,-d,t,e))
        self.assertEqual(self.h.checked(-1,0,1,1),(0,0))

    def test_raw(self):
        self.assertEqual(self.h.bytes(pack(-H*F,H,T,U))[0],0)
        for src,n in ((bytes(41),24),(bytes(40),41),(bytes(40),-1),(bytearray(40),24)):
            self.assertRaises(ValueError,self.h.bytes,src,n)

    def test_priority(self):
        for x,d,t,e,status in [(H*F+1,H+1,0,0,2),(0,H+1,0,0,3),(0,0,0,0,4),(0,0,T,0,5)]:
            self.assertEqual(self.h.bytes(pack(x,d,t,e)),(status,b"\xa5"*24))

    def test_abi(self):
        data=run(self.sample)
        self.assertEqual(data,json.loads((self.root/"hcsn_temporal_hia_20261229/CELL.json").read_bytes()))
        rows=data["long"]["profiles"].values()
        self.assertEqual(sum(x["one_projection_changes"] for x in rows),256)
        self.assertEqual(sum(x["chained_projection_changes"] for x in rows),420)

    def test_mutations(self):
        data=(self.sample/"LONG_ABI.jsonl").read_bytes().splitlines()
        for key in ["generation","index","lane","input_hex","output_hex"]:
            x=json.loads(data[16])
            if key.endswith("hex"):
                b=bytearray.fromhex(x[key])
                b[14]^=1
                x[key]=b.hex()
            else:
                x[key]+=1
            bad=data.copy()
            bad[16]=json.dumps(x).encode()
            self.assertRaises(ValueError,verify,self.h,b"\n".join(bad),("0.1B",),16)
        self.assertRaises(ValueError,verify,self.h,b"\n".join(data[:-1]),("0.1B",),16)


if __name__=="__main__":
    unittest.main()
