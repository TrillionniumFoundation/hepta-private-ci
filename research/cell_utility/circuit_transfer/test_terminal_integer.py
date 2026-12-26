import json
from pathlib import Path
import os
import tempfile
import unittest
import terminal_fast_run as run
from terminal_fast_hia import build, TOL, UNCERTAIN
from terminal_integer_run import blocks, invalid
from terminal_reference import real, value
from terminal_exact import FRAME, exact

HERE = Path(__file__).resolve().parent


class IntegerCheck(unittest.TestCase):
    def test_filter_cutoff(self):
        rows = list(run.edge_cases())
        self.assertEqual(len(rows),216)
        seen = set()
        for row,_ in rows:
            z = run.estimate(row)
            seen.add(z)
            a = run.predict(row)
            out = exact(FRAME.pack(*row))
            self.assertEqual(out,real(*map(value,row))[1])
            if a!=UNCERTAIN:
                self.assertEqual(a,out)
        self.assertTrue({0,TOL,run.S,-run.S,45*run.S,-45*run.S}<=seen)

    def test_two_environments(self):
        for run_name,n in [("terminal_integer",39095),("terminal_fast",39311)]:
            both = [json.loads((HERE/(run_name+tail+".json")).read_bytes()) for tail in ("","_rog")]
            first,second = both
            for name in ("groups","rejections","native"):
                self.assertEqual(first[name],second[name])
            self.assertEqual(first["rejections"],62)
            self.assertEqual(sum(g["n"] for g in first["groups"].values()),n)
            if run_name=="terminal_fast":
                self.assertEqual(first["diagnostic"],second["diagnostic"])
                self.assertEqual(sum(g["fallback"] for g in first["groups"].values()),12264)
                self.assertEqual(sum(g["error"] for g in first["groups"].values()),0)
            else:
                self.assertEqual(sum(g["integer_errors"] for g in first["groups"].values()),0)

    @unittest.skipUnless(all(os.getenv(k) for k in ("P641","CC_HIA","HIA")),"HIA")
    def test_native_edges(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = [Path(os.environ[k]) for k in ("HIA","CC_HIA","P641")]+[Path(tmp)]
            program,_ = build(*args)
            diagnostic,_ = build(*args,True)
            rows = [q for q,_ in run.edge_cases()]
            frames = [FRAME.pack(*q) for q in rows]
            self.assertEqual(invalid(program),62)
            self.assertEqual(blocks(program,frames,256),[exact(f) for f in frames])
            self.assertEqual(blocks(diagnostic,frames,256),[run.predict(q) for q in rows])
