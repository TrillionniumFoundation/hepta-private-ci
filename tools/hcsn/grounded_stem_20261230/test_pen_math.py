"""Synthetic parser, stream and decision tests. No MathWriting samples are used."""
import hashlib
import io
import tarfile
import unittest

import numpy as np

if __package__:
    from . import pen_math as p
else:
    import pen_math as p


def sample(label):
    return (f'<ink xmlns="http://www.w3.org/2003/InkML"><annotation type="normalizedLabel">6</annotation>'
            f'<annotation type="label">{label}</annotation><traceFormat><channel name="T"/>'
            '<channel name="Y"/><channel name="X"/></traceFormat><trace>0 1 -1, 2 2 0, 4 3 1</trace>'
            '<trace>5 3 1, 6 4 2</trace></ink>').encode()


class Math(unittest.TestCase):
    def test_frozen(self):
        self.assertEqual(p.verify(),"d6117349793de919a42bc45d05c8b3d1370c18aaa536c8328f6037160a968d47")

    def test_axis_and_label(self):
        y, xy = p.ink(sample("5"))
        self.assertEqual(y,"5")
        self.assertEqual(xy[:2],bytes([0,100]))
        self.assertEqual(xy[-2:],bytes([100,0]))
        for other in ("a","55","٣","1+1"):
            self.assertIsNone(p.ink(sample(other)))
        self.assertIsNone(p.ink(b'<ink><annotation type="label">9</annotation></ink>')[1])

    def test_stream_members_and_hash(self):
        out = io.BytesIO()
        with tarfile.open(mode="w:gz",fileobj=out) as tf:
            for name,label in (("symbols/01.inkml","9"),("train/10.inkml","3"),
                                ("symbols/02.inkml","ab"),("symbols/03.inkml","1")):
                blob = sample(label)
                item = tarfile.TarInfo("test/"+name)
                item.size = len(blob)
                tf.addfile(item,io.BytesIO(blob))
        raw = out.getvalue()
        parts = (raw[i:i+7] for i in range(0,len(raw),7))
        source = p.ReadStream(parts)
        with io.BufferedReader(source) as f:
            count, rows = p.archive(f)
        self.assertEqual(count,3)
        self.assertEqual([c for c,_ in rows],["9","1"])
        self.assertEqual(source.total,len(raw))
        self.assertEqual(source.hash.hexdigest(),hashlib.sha256(raw).hexdigest())

    def test_promotion_requires_retention(self):
        pred = {k:np.array([1,0,0]) for k in ("h0","same","static_field","dtw0","dtw_same","plain4")}
        gold = np.array([1,2,3])
        pred[p.o.PRIMARY] = np.array([0,2,3])
        self.assertFalse(p.evaluate(pred,gold)[1])
        pred[p.o.PRIMARY] = gold.copy()
        self.assertTrue(p.evaluate(pred,gold)[1])
        pred["dtw0"] = gold.copy()
        self.assertFalse(p.evaluate(pred,gold)[1])


if __name__=="__main__":
    unittest.main()
