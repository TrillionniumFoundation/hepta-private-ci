from math import comb
from unittest import TestCase

from . import direct as d


class Report(TestCase):
    def test_raw(self):
        archive = d.json.loads((d.HERE/"verified.json").read_bytes())
        initial = d.json.loads((d.HERE/"results.json").read_bytes())
        self.assertEqual(archive["files"],d.identity())
        self.assertEqual(initial["files"],d.first.identity())
        raw = (d.HERE/"direct_counts.txt").read_bytes()
        self.assertEqual(d.digest(raw),archive["compiler"]["output"])
        self.assertEqual(len(raw.splitlines()),1026)
        for i,row in enumerate(raw.splitlines()):
            mode,j,zero,positive,hists,visits = map(int,row.split())
            self.assertEqual((mode,j),divmod(i,513))
            d.audit(512,j,zero,positive,hists,visits)
            state = initial["modes"][d.first.c.MODES[mode]]["slices"][j]
            self.assertEqual([zero,positive],state[:2])

    def test_bits(self):
        archive = d.json.loads((d.HERE/"verified.json").read_bytes())
        totals = []
        for mode in d.first.c.MODES:
            row = archive["counts"][mode]
            self.assertEqual(row["visits"]+row["zero"],comb(517,5))
            totals.append(row["zero"]+row["positive"])
        self.assertEqual([(n-1).bit_length() for n in totals],[46,47])
        self.assertEqual(sum(totals),archive["total"])
        self.assertEqual(archive["total"]-2**47,5516754991)
        self.assertEqual((archive["total"]-1).bit_length(),48)
