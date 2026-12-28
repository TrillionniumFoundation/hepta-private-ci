"""Bin and validate deterministic bit patterns. No training record is produced."""
from hashlib import sha256
import json
from pathlib import Path
import unittest
import numpy as np

if __package__:
    from . import pack, summarize
else:
    import pack, summarize

HERE = Path(__file__).resolve().parent


class MockTensor:
    def __init__(self, x): self.x = x
    def detach(self): return self
    def cpu(self): return self
    def numpy(self): return self.x


def counter():
    ctx = dict(T=128,N=2,D=128,np=np)
    exec(compile((HERE/"events.py").read_text(),"events.py","exec"), ctx)
    return ctx["Events"]("lif")


class Checks(unittest.TestCase):
    def test_identity(self):
        saved = json.loads((HERE/"cpu.json").read_bytes())
        self.assertEqual(sha256(pack.payload()).hexdigest(), saved["worker_sha256"])

    def test_counters(self):
        a = np.ones((435,128,128), dtype=np.float32)
        b = np.zeros_like(a)
        b[:,1::2,0] = 1
        with counter() as c:
            for i in range(0,len(a),64):
                c.observe(MockTensor(a[i:i+64]))
                c.observe(MockTensor(b[i:i+64]))
        e = c.record()["events"]
        self.assertEqual(e["per_layer"],summarize.PER_LAYER)
        self.assertEqual(e["rates"],[1.,1./256])
        self.assertEqual(e["adjacent"],[435*127*128,0])
        self.assertEqual(e["silent"],[0,127])
        self.assertEqual(e["by_quarter"],[[435*32*128]*4,[435*16]*4])

    def test_bad_wire(self):
        with self.assertRaises(ValueError):
            counter().observe(MockTensor(np.full((3,128,128),.5)))

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            counter().record()


if __name__ == "__main__":
    unittest.main()
