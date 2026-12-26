from math import comb
from unittest import TestCase
import json
from ..direct_flight_cooperate.game import score
from .run import HERE,lock,FIXED,digest
from .experiment import COLUMNS
from .topology import MODES,FEATURES
from .report import aggregate


class Recorded(TestCase):
    def test_deployment(self):
        data = json.loads((HERE/"results.json").read_bytes())
        old = json.loads((FIXED/"results.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["fixed"],digest(old))
        for role in ("original","exchanged"):
            observed = data[role]["observed"]
            panels = observed["panels"]
            self.assertEqual(observed["fields"],list(COLUMNS))
            self.assertEqual(observed["features"],list(FEATURES))
            self.assertEqual(data[role]["physical"],old[role]["physical"])
            self.assertEqual(len(panels),17)
            prior = old[role]["observed"]["panels"]
            for panel,control in zip(panels,prior,strict=True):
                self.assertEqual(set(panel),set(MODES))
                self.assertEqual(len({item["peak"] for item in panel.values()}),1)
                base = control["methods"]["matched"]["records"]
                for mode,row in panel.items():
                    self.assertEqual(len(row["date"]),12)
                    self.assertEqual(row["date"][0],[0,0,384])
                    self.assertLessEqual(row["peak"],132)
                    for changed,hot,tie in row["date"]:
                        self.assertTrue(0<=changed<=hot<=384)
                        self.assertTrue(0<=tie<=384)
                        if not mode.endswith("_wrong"):
                            self.assertEqual(tie,384)
                    self.assertEqual(len(row["rollup"]),9)
                    for n,raw in enumerate(row["rollup"]):
                        v = dict(zip(COLUMNS,raw,strict=True))
                        rec = [r for m,r in enumerate(base) if m.bit_count()==n]
                        self.assertEqual(v["cases"],comb(8,n))
                        self.assertEqual(v["questions"],sum(r[3] for r in rec))
                        self.assertEqual(v["control_hit"],sum(score(r)[0] for r in rec))
                        self.assertEqual(v["control_net"],sum(score(r)[1] for r in rec))
                        self.assertEqual(v["hit"]-v["control_hit"],v["gain"]-v["lost"])
                        self.assertEqual(v["net"],1000*v["hit"]-v["wire"])
                        self.assertEqual(v["net8"],v["net"]-8*v["writes"])
                        self.assertEqual(v["net32"],v["net"]-32*v["writes"])
                        self.assertTrue(0<=v["changed"]<=v["picked"]<=v["questions"])
                        self.assertTrue(0<=v["wasted"]<=v["questions"])
                        self.assertLessEqual(v["wins"]+v["losses"],v["cases"])
                        if not mode.endswith("_wrong"):
                            self.assertEqual(v["tie"],v["questions"])
                    self.assertEqual(raw[1:5],list(score(row["full"])))
                    self.assertEqual(raw[5:9],row["full"][1:])
                    e = row["full"][0]
                    self.assertLess(e,1<<len(control["events"]))
                    self.assertEqual(raw[9],(base[-1][0]&~e).bit_count())
                    self.assertEqual(raw[10],(e&~base[-1][0]).bit_count())
                    self.assertEqual(raw[8],0)
                    self.assertEqual(row["details"][:4],[raw[7],*raw[-3:]])
                    edges,answers,replies = row["details"][4:]
                    self.assertTrue(0<=answers<=edges<=42)
                    self.assertTrue(answers<=replies<=raw[7])
            for mode in MODES:
                summary = aggregate(panels[1:],mode)
                self.assertEqual(summary["all"]["cases"],4096)
                self.assertEqual(summary["full"]["cases"],16)

    def test_clocks(self):
        for i,file in enumerate(("time.json","time_repeat.json")):
            t = json.loads((HERE/file).read_bytes())
            self.assertEqual(t["reverse"],i)
            for role in ("original","exchanged"):
                for mode in MODES:
                    clock = t[role]["rank"][mode]
                    self.assertEqual(len(clock),17)
                    for c in clock:
                        self.assertEqual(set(c),{"setup","plan","observe"})
                        for pair in c.values():
                            self.assertEqual(len(pair),2)
                            self.assertGreater(min(pair),0)
