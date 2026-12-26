import json
import os
import struct
import subprocess
import unittest
from pathlib import Path

import numpy as np
from generator import Generator
from policy_tree import MENU, Tree
from recursive_value import Table, solve
from select_rule import sha

import lower
import service


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(os.environ["NINE_BUILD"])
        cls.binary, cls.gate = service.tools(cls.folder)
        cls.header = service.header(Generator("hepta", 17), 1)

    def test_credits(self):
        for j, item in enumerate(MENU):
            i = ((), (1,), (2,), (1, 2), (2, 1)).index(item.path)
            self.assertEqual(self.gate.call("credits", i, j), item.cost)
            with self.assertRaises(ValueError):
                self.gate.call("credits", (i + 1) % 5, j)
        for a, b in ((True, 0), (-1, 0), (255, 256), (0, 0.5), (2, 255)):
            with self.assertRaises(ValueError):
                self.gate.call("credits", a, b)
        record = json.loads((service.HERE / "build_v1.json").read_bytes())
        self.assertEqual(sha(self.folder / "credits.hia"), record["credits"]["source"])

    def test_owner_rejections(self):
        x = np.zeros(260, dtype="<f8")
        y = x.copy()
        y[-1] = 1.0
        bad = y.copy()
        bad[-2] = 1.0
        begin = self.header + x.tobytes()
        buy = struct.pack("<Bdd4B", 1, 0.0, 0.1, 0, 0, 0, 0)
        cases = [
            (self.header + bad.tobytes(), "observation domain"),
            (
                begin + struct.pack("<Bdd4B", 0, 0.0, 0.0, 0, 2, 0, 0),
                "source not granted",
            ),
            (begin + buy + y.tobytes(), "changed disclosure"),
            (begin + buy + x.tobytes() + bytes([1]), "invalid grant"),
            (
                begin
                + buy
                + x.tobytes()
                + struct.pack("<Bdd4B", 2, 0.0, 0.1, 0, 1, 0, 0)
                + x.tobytes()
                + struct.pack("<Bdd4B", 0, 0.0, 0.0, 3, 3, 3, 0),
                "over budget",
            ),
            (
                begin
                + buy
                + x.tobytes()
                + struct.pack("<Bdd4B", 2, 0.0, 0.1, 0, 1, 0, 0)
                + x.tobytes()
                + struct.pack("<Bdd4B", 0, 0.0, 0.0, 4, 0, 0, 0),
                "source not granted",
            ),
        ]
        for frame, msg in cases:
            r = subprocess.run(
                [self.binary], check=False, input=frame, capture_output=True, timeout=10
            )
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(msg, r.stderr.decode())

    def test_margin(self):
        mass = np.full((4, 4), 1 / 16)
        q = np.zeros((4, 4, 99))
        q[:, :, 1] = 8e-13
        tab = Table(mass, q)
        _, tree = solve(tab)
        self.assertEqual(tree, (Tree(1, False, (Tree(1),)),) * 4)
        with self.assertRaisesRegex(ArithmeticError, "owner margin disagreement"):
            lower.price_proof(lower.index(tree)[0], tab)

    def test_zero_bit(self):
        tree = Tree(1, False, (Tree(1),))
        nodes, tables = lower.index((tree,) * 4)
        self.assertEqual(len(nodes), 8)
        for row in tables["advance"][:4]:
            self.assertEqual(set(row), {1})
        for row in tables["advance"][4:]:
            self.assertFalse(row)


if __name__ == "__main__":
    unittest.main()
