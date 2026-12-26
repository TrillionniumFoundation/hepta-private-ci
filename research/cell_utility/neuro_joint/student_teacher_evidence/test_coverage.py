from math import comb
from unittest import TestCase

from . import rust as r


class Archive(TestCase):
    def test_archive(self):
        locked = r.json.loads((r.HERE/"coverage.json").read_bytes())
        self.assertEqual(locked["files"],r.source.identity())
        self.assertEqual(locked["coverage"]["states"],comb(517,5)-1)
        self.assertEqual(locked["records"]*512,sum(locked["histogram"].values()))
        self.assertEqual(locked["records"],12288)
        for bits in r.s.SCALES:
            self.assertEqual(r.json.loads(r.json.dumps(r.s.create(bits).profile())),locked["values"][str(bits)])

    def test_witnesses(self):
        report = r.json.loads((r.HERE/"coverage.json").read_bytes())["coverage"]
        for mode,layers in report["counts"].items():
            for bits,row in layers.items():
                self.assertLessEqual(row["fallback"],row["potential"])
                self.assertEqual(row["errors_exact"],int(bits)>=24)
                self.assertEqual(bool(row["fallback"]),"fallback" in row["examples"])
                for case,h in row["examples"].items():
                    self.assertTrue(all(not n or i in report["alphabet"][mode] for i,n in enumerate(h)))
                    layer = r.s.create(int(bits))
                    exact = layer.exact(h)
                    score = sum(v*w for v,w in zip(h,layer.down,strict=True))
                    closest = sum(v*w for v,w in zip(h,layer.nearest,strict=True))
                    relation = dict(fallback=score<=layer.threshold<score+sum(h),
                                    false_positive=closest>=layer.rounded and not exact,
                                    false_negative=closest<layer.rounded and exact,
                                    floor_positive=score>=layer.threshold and not exact,
                                    floor_negative=score<layer.threshold and exact)
                    self.assertTrue(relation[case])
