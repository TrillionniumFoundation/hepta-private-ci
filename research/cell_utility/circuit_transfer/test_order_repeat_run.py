"""Freeze accounting and rerun the held-out public order experiment when available."""
import json
import os
from pathlib import Path
import unittest
import order_repeat_run as r

DATA = json.loads(Path(__file__).with_name("order_repeat.json").read_text())
CLOCK = json.loads(Path(__file__).with_name("order_repeat_clock.json").read_text())
FOLDER = os.environ.get("ORDER_ARCHIVE")


class RepeatReplay(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(r.aggregate(DATA["folds"]),DATA["summary"])
        for fold in DATA["folds"].values():
            whole, = [v for k,v in fold["parts"].items() if len(k)==3]
            self.assertEqual(whole[:5],fold["model"]["conditional"]["all"])
            for m in fold["model"].values():
                for a,b,key in (("new","known","all"),("repeat","distinct","all"),
                                ("repeat_new","distinct_new","new")):
                    self.assertEqual(r.reduce_rows((m[a],m[b])),m[key])
                n,total,first,same,length = m["all"]
                self.assertTrue(total<=first<=n and first<=same<=length)
        self.assertEqual(DATA["summary"]["both"]["edges"],[24,37,11,-7,7])
        self.assertEqual(DATA["summary"]["both"]["models"]["conditional"]["all"],[171,112,161,650,958])

    def test_clock(self):
        self.assertEqual(set(DATA["folds"]),set(CLOCK["cpu_ns"]))
        for method,time in CLOCK["total"].items():
            self.assertEqual(r.reduce_rows(c[method] for c in CLOCK["cpu_ns"].values()),time)

    @unittest.skipUnless(FOLDER,"public archives")
    def test_replay(self):
        self.assertEqual(r.report(Path(FOLDER))[0],DATA)


if __name__=="__main__":
    unittest.main()
