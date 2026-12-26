from hashlib import sha256
from statistics import mean
from unittest import TestCase

from .freeze import ARMS,CONTROLS,HERE,PRIMARY,read
from .score import DRAWS,SEED
from .targets import BLOBS


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")

    def test_frozen(self):
        lock = read("frozen.json")
        self.assertEqual(lock,self.data["frozen"])
        for name,digest in lock["code"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),digest)
        original = read("../direct_plane/results.json")["panels"]
        old = read("../direct_residual/results.json")["panels"]
        self.assertEqual(lock["terminals"].keys(),original.keys())
        for k,m in lock["terminals"].items():
            self.assertEqual(set(m),set(ARMS))
            for name,r in m.items():
                source = original if name=="plain" else old
                rows = source[k][name]["waves"]
                self.assertEqual(r["model"],rows[-1]["model"])
                self.assertEqual(r["fee"],sum(w["fee"] for w in rows))

    def test_fixed(self):
        lock = self.data["frozen"]["terminals"]
        self.assertEqual(self.data["seed"],SEED)
        self.assertEqual(self.data["resamples"],DRAWS)
        self.assertEqual(self.data["fixed"].keys(),BLOBS.keys())
        success = True
        for k,y in self.data["fixed"].items():
            meta = self.data["metadata"][k]
            self.assertEqual(meta["oid"],BLOBS[k])
            self.assertEqual(meta["tasks"]*4,meta["episodes"])
            for a,b in (("rows","eligible"),("calls","eligible_calls")):
                self.assertEqual(y["description"][a],meta["counts"].get(b,0))
            self.assertEqual(y["paths"].keys(),lock.keys())
            self.assertEqual(y["constant"]["brier"],.25)
            for arm in ARMS:
                for p,z in y["paths"].items():
                    obs = z["metrics"][arm]
                    if not z["overlap"]["ignored_episodes"]:
                        self.assertEqual(obs["brier"],obs["filtered"]["brier"])
                    if lock[p][PRIMARY]["model"]==lock[p][arm]["model"]:
                        self.assertEqual(obs,z["metrics"][PRIMARY])
                self.assertAlmostEqual(mean(v["metrics"][arm]["brier"] for v in y["paths"].values()),
                                       y["overall"][arm]["brier"],places=14)
            for c in CONTROLS:
                t = y["contrasts"][c]
                delta = y["overall"][PRIMARY]["brier"]-y["overall"][c]["brier"]
                self.assertAlmostEqual(delta,t["delta"],places=14)
                self.assertLessEqual(t["interval"][0],t["interval"][1])
                self.assertLessEqual(t["path_wins"]+t["path_losses"],len(lock))
                success &= t["delta"]<0 and t["interval"][1]<0
        self.assertEqual(success,self.data["success"])

    def test_dynamic(self):
        match = self.data["match"]
        self.assertNotIn("failure",match)
        self.assertEqual(set(self.data["updated"]),{"pair","complement"})
        audit = read("audit.json")
        self.assertEqual(audit["source"],sha256((HERE/"results.json").read_bytes()).hexdigest())
        counts = audit["counts"]
        self.assertEqual(match["owner_max"],counts["task_max_rows"])  # Frozen field grouped by task.
        self.assertEqual(counts["owner_rows"],list(map(sum,zip(*counts["forward"],strict=True))))
        self.assertEqual(counts["owner_max_rows"],max(counts["owner_rows"]))
        self.assertEqual(match["used"],sum(counts["owner_rows"]))
        self.assertLessEqual(counts["owner_max_rows"],512)
        self.assertLessEqual(match["used"],match["matched"])
        for panel in self.data["updated"].values():
            self.assertNotIn("failure",panel)
            self.assertEqual(set(panel),{"forward","reverse"})
            for case in panel.values():
                self.assertEqual(set(case),set(ARMS))
                for key in ARMS:
                    waves = case[key]["waves"]
                    self.assertEqual(sum(w["events"] for w in waves),match["used"])
                    self.assertEqual(sum(w["tasks"] for w in waves),match["tasks"]-match["empty"])
                    balance = 0
                    for i,w in enumerate(waves):
                        self.assertEqual(w["unused"],i==3)
                        self.assertLessEqual(w["train"],0)
                        self.assertLessEqual(w["fee"],w["nominal"])
                        balance += w["credit"]-w["fee"]
                        self.assertEqual(w["balance"],balance)
                        self.assertGreaterEqual(balance,0)
                        if key!="plain":
                            self.assertEqual(w["bill"],case[PRIMARY]["waves"][i]["bill"])
                            if w["precise"]:
                                self.assertLessEqual(w["precise"][0],w["candidate"])
                                self.assertLessEqual(w["candidate"],w["precise"][1])
