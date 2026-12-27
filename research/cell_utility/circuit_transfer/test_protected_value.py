from fractions import Fraction as Q
from pathlib import Path
import json
import os
import tempfile
import unittest
import numpy as np
import protected_value as h

c = h.c
root = h.m.HOME


class Edit(unittest.TestCase):
    def test_symmetric_and_factor(self):
        rng = np.random.default_rng(215)
        x = rng.normal(size=(17,64))
        old = rng.normal(size=(20,64))
        old[3] = old[1]
        y = rng.integers(0,60,17)
        p = rng.normal(size=(64,60))*.05
        cache = c.cache(old)
        q = np.vstack((x,old,rng.normal(size=(512,64))))
        answers = []
        for mode,method in c.OPS:
            model = c.build(x,y,p,cache,mode,method)
            answers.append(c.scores(q,model,mode))
            np.testing.assert_allclose(c.scores(old,model,mode),old@(2*p),atol=1e-9,rtol=0)
        for a in answers[1:]:
            np.testing.assert_allclose(a,answers[0],atol=1e-9,rtol=0)

    def test_times(self):
        doc = json.loads((root/"compile_edit.json").read_bytes())
        self.assertEqual(doc["median_ns"],c.summarize(doc["ns"]))
        for k,v in doc["ns"].items():
            self.assertEqual(len(v),10)
            for cache,warm,cold,query,total,one in v:
                self.assertEqual(cold,cache+warm)
                self.assertEqual(total,cold+query)
                self.assertGreater(min(cache,warm,query,one),0)
            self.assertLess(doc["shapes"][k]["score_error"],1e-8)

    def test_panels(self):
        data = json.loads((root/"protected_value.json").read_bytes())
        self.assertEqual(data["cost"],h.guarantees(data["rows"]))
        for name,row in data["rows"].items():
            self.assertEqual(len(row["edges"]),12)
            for key,record in row["edges"].items():
                a,b = key.split(">")
                self.assertEqual(record["gain"],[q-p for p,q in zip(row["scores"][a],row["scores"][b])])
                self.assertEqual(sum(record["gain"][4:]),record["wins"][1]-record["losses"][1])
        for j,z in enumerate(data["cost"]["common"]):
            x = list(map(Q,z["share_per_thousand"]))
            self.assertEqual(sum(x),Q(z["budget_per_thousand"]))
            candidates = []
            for row in data["rows"].values():
                for i,hits in row["scores"].items():
                    delta = sum(hits[4:])-sum(row["scores"]["0"][4:])
                    rate = Q(1000*max(0,delta),row["fresh_size"])
                    if (7^int(i)).bit_count()<=j:
                        candidates.append(rate)
                    if i not in ("0","7"):
                        self.assertGreaterEqual(h.alloc.amount(x,int(i)),Q(z["fraction"])*rate)
            self.assertEqual(min(candidates),sum(x))

    @unittest.skipUnless(os.getenv("TV199"),"fixed panel inputs")
    def test_external(self):
        with tempfile.TemporaryDirectory() as d:
            seal = Path(d)/"predictions"
            args = [Path(os.environ[k]) for k in ("MENU183","MENU191","TV199")]
            r = h.report(*args,seal)
            self.assertEqual(r["digest"],h.m.digest(json.loads(seal.read_bytes())))
            ref = json.loads((root/"protected_value.json").read_bytes())
            for name in ("digest","rows","cost","sizes"):
                self.assertEqual(r[name],ref[name])
