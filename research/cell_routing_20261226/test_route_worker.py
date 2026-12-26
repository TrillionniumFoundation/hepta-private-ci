from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
import base64

from route_worker import ZERO,D,canonical,make,unpack,worker,request,shard,participants
from route_relay import receive,parents


class Transit(unittest.TestCase):
    def setUp(self):
        self.parts = [canonical([[[[[j,1]],j%2]]]) for j in range(4)]
        self.ids = [sha256(v).hexdigest() for v in self.parts]

    def test_frame(self):
        p = make(self.ids,"0",ZERO,[0]*D)
        self.assertEqual(unpack(self.ids,"0",ZERO,p),[0]*D)
        for offset in (0,4,36,40,71,103,107,len(p)-1):
            z = bytearray(p)
            z[offset] ^= 1
            with self.assertRaises(ValueError):
                unpack(self.ids,"0",ZERO,z)
        for path in ("00","1","23","033",""):
            with self.assertRaises(ValueError):
                unpack(self.ids,path,ZERO,p)
        with self.assertRaises(ValueError):
            unpack(self.ids,"0","ff"*32,p)

    def test_retry(self):
        packets = {str(i):make(self.ids,str(i),ZERO,[i]*D) for i in range(3)}
        r = request(3,self.ids,2,packets,parents(packets))
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            def apply(m):
                return worker(folder,self.parts[3],3,self.ids,m)
            value,seen = apply(r)
            self.assertFalse(seen)
            self.assertEqual(apply(r),(value,True))
            self.assertEqual(set(receive(3,self.ids,2,packets,value)),{"03","13","23"})
            for k in range(5):
                v = deepcopy(r)
                if k==0:
                    v["run"] = "other"
                if k==1:
                    v["rank"] = 0
                if k==2:
                    v["roots"][""] = "11"*32
                if k==3:
                    v["packets"]["0"] = v["packets"]["2"]
                if k==4:
                    b = make(self.ids,"0",ZERO,[8]*D)
                    v["packets"]["0"] = base64.b64encode(b).decode()
                with self.assertRaises(ValueError):
                    apply(v)
            self.assertEqual(apply(r),(value,True))

    def test_shapes(self):
        with self.assertRaises(ValueError):
            participants([self.ids[0]]*4)
        for b in ([],[[]],[[[[[2,2],[2,1]],1]]],[[[[[256,1]],1]]],[[[[],False]]]):
            with self.assertRaises(ValueError):
                shard(canonical(b))
