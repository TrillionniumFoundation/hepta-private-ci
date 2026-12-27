from hashlib import sha256
from io import BytesIO
import unittest
import numpy as np
from .score import bundle, rebuild, key, read_labels, Tally, GROUP, MINOR, SIZE, WIDTH, winners


class TallyChecks(unittest.TestCase):
    def test_pack(self):
        original=np.arange(SIZE*2,dtype=np.int64).reshape(2,SIZE)-2000
        data=bundle(original)
        self.assertTrue(np.array_equal(rebuild(data),original))
        data["digest"]="0"*64
        with self.assertRaises(ValueError):
            rebuild(data)

    def test_counts(self):
        stream=BytesIO((b"\xff"*WIDTH+bytes(WIDTH))*3)
        scores=read_labels(stream,sha256(),[0,1,3])
        self.assertTrue(np.all(scores[0]==2) and not scores[1].any())

    def test_partial_bytes(self):
        raw=np.arange(6*WIDTH,dtype=np.uint8).tobytes()
        expected=np.unpackbits(np.frombuffer(raw,dtype=np.uint8),bitorder="little").reshape(3,2,SIZE)
        got=read_labels(BytesIO(raw),sha256(),[0,3,1])
        self.assertTrue(np.array_equal(got,4*expected[1].astype(np.int32)-expected[0]-expected[2]))

    def test_harm(self):
        raw=np.zeros(SIZE,dtype=np.int64)
        raw[GROUP[0]]=4
        tally=Tally()
        tally.append(4,raw)
        tally.append(1,-raw//4)
        out=winners(tally)
        self.assertEqual(out["raw"]["strict"],1)
        self.assertEqual(out["raw"]["passed"],0)
        self.assertEqual(out["macro"]["strict"],0)
