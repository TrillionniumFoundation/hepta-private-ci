from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .suite import parse,report


def emit(path,keys,missing=()):
    suffix = f" (skipped={len(missing)})" if missing else ""
    lines = [f"test_{k} (x.Y.test_{k}) ... "+("skipped 'no data'" if k in missing else "ok")
             for k in keys]
    path.write_text("\n".join(lines+[f"Ran {len(keys)} tests in 0.1s","","OK"+suffix,""]))


class Coverage(TestCase):
    def test_hia_required_if_absent(self):
        with TemporaryDirectory() as base:
            a,b,c,d = [Path(base)/k for k in "abcd"]
            emit(a,"1234","234")
            emit(b,"12")
            emit(c,"23")
            emit(d,"14")
            with self.assertRaisesRegex(ValueError,"unresolved"):
                report(a,b,c)
            q = report(a,b,c,d)
            self.assertEqual(q["separately_covered"],3)
            self.assertEqual(q["runs"]["hia"]["supplemental_names"],["test_4 (x.Y.test_4)"])
            emit(d,"14","1")
            with self.assertRaisesRegex(ValueError,"supplement"):
                report(a,b,c,d)
            emit(b,"124")
            self.assertEqual(report(a,b,c)["missing"],0)

    def test_duplicate_or_broken_log(self):
        with TemporaryDirectory() as base:
            p = Path(base)/"main"
            emit(p,"33")
            with self.assertRaisesRegex(ValueError,"duplicate"):
                parse(p)
            emit(p,"32")
            p.write_text(p.read_text()[:-3]+"FAILED\n")
            with self.assertRaisesRegex(ValueError,"incomplete"):
                parse(p)

    def test_isolated_compilers(self):
        with TemporaryDirectory() as root:
            a,b,c,d,e = [Path(root)/k for k in "abcde"]
            emit(a,"12345","2345")
            for i,f in enumerate([b,c,d,e],2):
                emit(f,"1"+str(i))
            with self.assertRaisesRegex(ValueError,"unresolved"):
                report(a,b,c,d)
            self.assertEqual(report(a,b,c,d,e)["runs"]["pinned"]["supplemental_names"],
                             ["test_5 (x.Y.test_5)"])
            emit(e,"15","5")
            with self.assertRaisesRegex(ValueError,"supplement"):
                report(a,b,c,d,e)
