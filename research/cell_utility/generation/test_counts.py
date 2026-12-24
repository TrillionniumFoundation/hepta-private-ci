import struct
import unittest
import numpy as np

from .data import END,project,dialogues
from .counts import MODEL,Pool,update,encode,receive,independent


class Counts(unittest.TestCase):
    def test_causal(self):
        a = project([[(1,b"ab"),(3,b"")],[(4,b"x")]])
        b = project([[(1,b"ax"),(3,b"")],[(4,b"y")]])
        for x,y in zip(a.ids,b.ids):
            self.assertTrue(np.array_equal(x[[0,1,3,4]],y[[0,1,3,4]]))
            if x is not a.ids[-1]:
                self.assertEqual(x[0],x[3])
        self.assertEqual(a.answer.tolist(),[97,98,END,END,120,END])
        self.assertEqual(a.ids[1].tolist(),[257,98,99,257,257,121])
        self.assertEqual(a.decoy[0],a.ids[4][4])
        self.assertEqual(a.decoy[3],a.ids[4][4])

    def test_no_metadata(self):
        item = dict(turns=[dict(speaker="USER",utterance="visible"),dict(
                    speaker="SYSTEM",utterance="Å",frames=["ignored"])])
        a = dialogues([item])
        item["turns"][1]["frames"] = ["different"]
        self.assertEqual(a,dialogues([item]))
        self.assertEqual(a[0][0][1],b"\xc3\x85")

    def test_account(self):
        a = project([[(1,b"ab"),(3,b"ab")],[(4,b"x")]])
        one,two = (np.zeros(MODEL,dtype=np.int64) for _ in range(2))
        update(one,a)
        independent(two,a)
        self.assertTrue(np.array_equal(one,two))
        raw = encode(0,one)
        p = Pool()
        p.add(0,raw)
        with self.assertRaises(ValueError):
            p.add(0,raw)
        with self.assertRaises(ValueError):
            receive(raw,1)
        for bad in [raw[:-1],raw+b"x",raw[:20]+raw[12:20]+raw[28:],
                    raw[:16]+struct.pack("<I",9999)+raw[20:]]:
            with self.assertRaises(ValueError):
                receive(bad,0)
        self.assertTrue(np.array_equal(p.current,one))
        p.remove(0)
        self.assertEqual(p.current.sum(),0)
