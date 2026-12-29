from pathlib import Path
import random
import tempfile
import unittest

from e2_shard import HEADER, MATRIX, WIDTH, N, Machine, reference_local
from e2_tile import fragment, WIDTHS
from hia_lower import build, digest


class Tile(unittest.TestCase):
    def test_invalid(self):
        for width in [0,3,43,42,-1,True,2.0]:
            with self.assertRaises(ValueError):
                fragment(width)

    def test_all_shapes(self):
        rng = random.Random(7032)
        vals = [-8.0,8.0,2**-1074,-2**-1022,-0.,1.0,-1.,0.25,0.75,-3.5,7.75]
        def sample():
            mass = rng.choice([1.,1/19,1/3,2**-1074,2**-1022])
            x = [rng.choice(vals) for _ in range(12)]
            y = [rng.choice(vals+[128.,-128.]) for _ in range(30)]
            return WIDTH.pack(mass,*x,1.,*y)
        data = b"".join(sample() for _ in range(N))
        target = reference_local(data)
        invalid = data[:-8]+b"\xff"*8
        with tempfile.TemporaryDirectory() as root:
            for w in WIDTHS:
                with self.subTest(width=w):
                    source = Path(root)/f"{w}.hepta"
                    source.write_bytes(fragment(w))
                    d = Path(root)/f"out{w}"
                    report = build(source,digest(source),d)
                    class Program(Machine):
                        image = report["objects"]["first"]
                    q = Program(d/"a.so")
                    self.assertEqual(q.local(data),target)
                    with self.assertRaises(ArithmeticError):
                        q.local(invalid)
                    with self.assertRaises(ArithmeticError):
                        q.local(data[:-8])
                    rc,_ = q.invoke(HEADER.pack(0)+data,MATRIX.size-1,MATRIX.size)
                    self.assertNotEqual(rc,0)
