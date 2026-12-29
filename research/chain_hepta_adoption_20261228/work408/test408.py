"""Standard-library positive tests on the four frozen synthetic snapshots."""
from concurrent.futures import ThreadPoolExecutor
from itertools import permutations
from pathlib import Path
from threading import Event
import ast
import json
import runpy
import sys
import unittest

HERE = Path(__file__).resolve().parent
PATH = Path(sys.argv.pop(1)) if len(sys.argv) > 1 else HERE / "archive404.hrs"
PINS = json.loads((HERE/"pins408.json").read_bytes())
P = runpy.run_path(str(HERE/"replay408.py"))
R, args = P["Reader"], P["args"](PINS)
DATA = PATH.read_bytes()


def read(offset, n):
    return DATA[offset:offset+n]


class Local(unittest.TestCase):
    def test_39_syntax(self):
        for n in ("reader408.py", "replay408.py", "test408.py"):
            ast.parse((HERE/n).read_text(encoding="utf-8"), feature_version=9)

    def test_random_access(self):
        for n, charge in enumerate((1383, 1772, 2090, 2899), 1):
            r = R(read, *args)
            a = r.load(n)
            self.assertEqual(a.read_bytes, charge)
            self.assertEqual(P["evidence"](a, PINS), PINS["frames"][n-1])
            self.assertIsNone(r.current())

    def test_all_orders(self):
        for seq in permutations((1, 2, 3, 4)):
            r = R(read, *args)
            snapshots = [r.switch(n) for n in seq]
            for i, view in zip(seq, snapshots):
                self.assertEqual(view.sequence, i)
                P["evidence"](view, PINS)
            self.assertIs(r.current(), snapshots[-1])

    def test_retained_while_loading(self):
        # Hold an incoming frame in the callback while a separate reader keeps using frame 2.
        arrived, resume = Event(), Event()

        def delayed(offset, n):
            if (offset, n) == (1772, 318):
                arrived.set()
                self.assertTrue(resume.wait(5))
            return read(offset, n)

        r = R(delayed, *args)
        old = r.switch(2)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(r.switch, 3)
            try:
                self.assertTrue(arrived.wait(5))
                self.assertIs(r.current(), old)
                P["evidence"](old, PINS)
            finally:
                resume.set()
            new = pending.result(timeout=5)
        self.assertIs(r.current(), new)
        self.assertEqual(old.frame[285:-32], new.frame[285:-32])
        self.assertEqual(P["compare"](old, new), dict(start=2, end=3, rows=0, hidden=73, visible=52))
        P["evidence"](old, PINS)
        P["evidence"](new, PINS)


if __name__ == "__main__":
    unittest.main()
