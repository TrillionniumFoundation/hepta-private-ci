import tempfile
import unittest
from pathlib import Path
from .verify import git, parse, pinned, split

class Reject(unittest.TestCase):
    def test_pins(self):
        with tempfile.TemporaryDirectory() as a:
            d = Path(a)
            (d/"x").write_bytes(b"one")
            item = dict(filename="x",sha=git(b"one"))
            self.assertEqual(pinned(d,[item]),1)
            for bad in [[item,item], [dict(item,filename="../x")],[dict(item,sha=git(b"two"))]]:
                with self.assertRaises(ValueError):
                    pinned(d,bad)

    def test_parts(self):
        with tempfile.TemporaryDirectory() as a:
            d = Path(a)
            (d/"TRACKED_FILES.parts.json").write_text('{"parts":[{"path":"../x"}]}')
            with self.assertRaises(ValueError):
                split(d)

    def test_run(self):
        b = b" PASS [  0.2s] (  1/1) case\n Summary [  1s] 1 tests run: 1 passed, 7 skipped\n"
        r = dict(tests_run=1, passed=1, failed=0, skipped=7, new_historical_credit_tests_passed=0)
        self.assertEqual(parse(b,r), {b"case":b"PASS"})
        for changed in [b.replace(b"7 skipped",b"0 skipped"),b.replace(b"PASS",b"FAIL"),
                        b.replace(b"/1",b"/2"), b.splitlines(True)[0]+b.replace(b"PASS",b"FAIL")]:
            with self.assertRaises(ValueError):
                parse(changed,r)
