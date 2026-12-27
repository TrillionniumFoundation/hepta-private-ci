import json
from pathlib import Path
import unittest
from hashlib import sha256

import numpy as np
import score_worker as w
import sparse_score as s


def wave(cell,epoch,state):
    q = np.zeros((s.SIZE,60),dtype="i8")
    p = np.zeros((64,60),dtype="i8")
    p[-1,:] = -200
    q[0,cell*15+7] = 1
    q[0,cell*15+8] = 1
    ix = np.flatnonzero(s.owners(4)==cell)
    tag = s.version(p,q,state,epoch,4)
    matrix = s.META.pack(tag,state,cell,epoch)+p[:,ix].T.astype("<i4").tobytes()+q[:,ix].T.astype("<i4").tobytes()
    v = [-2]+[0]*62+[31]
    packet = s.REQUEST.pack(tag,101,cell,*v)
    d = dict(model=w.encode(matrix),version=tag.hex(),model_sha256=sha256(matrix).hexdigest(),
             requests={"8":w.encode(packet),"12":w.encode(b"")})
    return d,packet,s.accept(packet,tag,cell,ix,p[:,ix],q[:,ix])


class CellCheck(unittest.TestCase):
    def setUp(self):
        self.first,self.packet,self.reference = wave(2,1,7)
        self.next,_,_ = wave(2,2,3)
        self.doc = dict(cell=2,waves=[self.first,self.next])

    def test_signed_tie(self):
        result = w.process(self.doc)
        report = result["waves"][0]["levels"]
        self.assertTrue(result["stale_rejected"])
        self.assertEqual(0,report["12"]["n"])
        self.assertEqual(self.reference,w.decode(report["8"]["replies"],s.REPLY.size))
        *_,j,score = s.REPLY.unpack(self.reference)
        self.assertEqual(j,37)
        self.assertLess(score,0)

    def test_reject_mixed(self):
        self.next["requests"]["8"] = self.first["requests"]["8"]
        with self.assertRaises(ValueError):
            w.process(self.doc)

    def test_out_of_order_or_incomplete(self):
        for v in (self.packet+self.packet,self.packet[:-1]):
            self.first["requests"]["8"] = w.encode(v)
            with self.assertRaises(ValueError):
                w.process(self.doc)

    def test_reject_other_model(self):
        self.first.update(wave(0,1,7)[0])
        with self.assertRaises(ValueError):
            w.process(self.doc)

    def test_counts(self):
        here = Path(__file__).resolve().parent
        data = json.loads((here/"score_cells.json").read_bytes())
        full = json.loads((here/"sparse_score.json").read_bytes())
        self.assertEqual(data["application_model_total"],4*w.LENGTH)
        for epoch,state in (("1","7"),("2","3")):
            group = data["waves"][epoch]
            expected = full["states"][state]
            self.assertEqual(str(group["state"]),state)
            if epoch=="1":
                self.assertEqual(group["version"],expected["identity"])
            else:
                self.assertNotEqual(group["version"],expected["identity"])
            a = group["by_level"]
            self.assertEqual(a["8"]["actions"],a["12"]["actions"])
            for b,obs in a.items():
                v = expected["values"][b]
                self.assertEqual([c["n"] for c in obs["responses"]],v["loads"]["4"])
                self.assertEqual(sum(v["loads"]["4"]),obs["edges"])
                self.assertEqual(obs["wire"],obs["edges"]*(s.REQUEST.size+s.REPLY.size))
                self.assertEqual(obs["with_install"],v["index"]+obs["wire"]+w.LENGTH*4)
                self.assertEqual(obs["local"],v["local"])
                self.assertEqual(obs["cases"],full["test"])


if __name__=="__main__":
    unittest.main()
