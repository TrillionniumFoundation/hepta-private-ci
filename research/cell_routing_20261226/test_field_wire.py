from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from field_message import message,extend
from field_pack import encode
from field_planes import Native,build,outcomes
from field_fit import sparse
from field_wire import deserialize,doc,Round,SIZE
from prefix import HERE
from test_argument import example


class Wire(unittest.TestCase):
    def test_sparse(self):
        good = [[0,1,0],[34,0,1],[SIZE-1,2,3]]
        encode = lambda r:np.array(r,dtype="<u4").tobytes()
        np.testing.assert_array_equal(deserialize(encode(good)),good)
        for raw in (b"",encode(good)+b"1",encode([[SIZE,0,1]]),encode(good[::-1]),
                    encode([good[1]]*2),encode([[79,10000001,0]]),encode([[2,0,0]])):
            with self.assertRaises(ValueError):
                deserialize(raw)

    def test_identity(self):
        refs = deepcopy(doc("field_receipts"))
        a,b = [np.array([0,j,2],dtype="<u4").tobytes() for j in (1,2)]
        for v,p in zip(refs[0]["program"]["runs"],(a,b),strict=True):
            v.update(size=len(p),digest=sha256(p).hexdigest())
        q = Round(refs)
        s = refs[0]["source"]
        self.assertTrue(q.accept(0,0,s,a))
        self.assertFalse(q.accept(0,0,s,a))
        for args in ((0,1,s,b),(0,1,s,a),(0,0,s,a+b),(4,0,s,a),(0,2,s,a),(0,0,"",a),
                     (1,0,s,a),(0,False,s,a)):
            with self.assertRaises(ValueError):
                q.accept(*args)
        self.assertEqual(q.accepted,{0:a})
        refs[1]["source"] = s
        with self.assertRaises(ValueError):
            Round(refs)

    def test_peer(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            exe,lib,inp,out = [path/k for k in ("peer","lib.so","in","out")]
            build(lib)
            native = Native(lib)
            subprocess.run(["g++","-std=c++17","-O3","-Wall","-Wextra","-Werror",str(HERE/"field_planes.cc"),
                            str(HERE/"field_peer.cc"),"-o",str(exe)],check=True)
            d,_ = example()
            e = extend(d,message(d.x,d.bound),"both")
            target = sparse(native.count(native.keys(e.x),outcomes(d)))
            good,_ = encode(d,np.packbits(d.x,axis=1,bitorder="little"),np.zeros(len(d.target),int),
                            np.arange(len(d.target)),0)
            def go(raw,a=0,b=0):
                inp.write_bytes(raw)
                return subprocess.run([str(exe),str(inp),str(out),str(a),str(b)],capture_output=True).returncode
            for j in (0,1):
                self.assertEqual(go(good,0,j),0)
                self.assertEqual(sha256(out.read_bytes()).hexdigest(),target["body"])
            for off,v in ((0,0),(4,3),(8,0),(16,97),(272,1),(274,0),(275,75),(276,0),(283,0)):
                changed = bytearray(good)
                changed[off] = v
                self.assertNotEqual(go(changed),0)
            for bad in (good[:-1],good+b"x",b""):
                self.assertNotEqual(go(bad),0)
            self.assertNotEqual(go(good,1),0)
            self.assertNotEqual(go(good,0,2),0)


if __name__=="__main__":
    unittest.main()
