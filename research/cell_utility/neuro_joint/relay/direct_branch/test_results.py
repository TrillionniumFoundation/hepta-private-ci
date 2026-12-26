from hashlib import sha256
from unittest import TestCase

from .count import BRANCHES,REGIMES
from .report import ARM,CONTROLS,HERE,IMAGES,read


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")
        cls.groups = cls.data["panels"]

    def test_binding(self):
        s = self.data["source"]
        self.assertEqual(s,read("source.json"))
        for k,v in s["code"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(s["tests"]["valid"],50)
        self.assertEqual(s["tests"]["invalid"],33)
        self.assertEqual(len(s["tests"]["core_steps"]),6)
        self.assertEqual(len(s["images"]["hia"]["image"]),64)
        prior = read("../direct_affine/results.json")["panels"]
        self.assertEqual(self.groups.keys(),prior.keys())
        for k,v in self.groups.items():
            self.assertEqual(v["split"],prior[k]["split"])
            for ctrl in ("plain","full","guard","local"):
                self.assertEqual(v["controls"][ctrl],prior[k]["scores"][ctrl])

    def test_counts(self):
        modes = {x+"_"+y for x in BRANCHES for y in REGIMES}
        for p in self.groups.values():
            split = p["split"]
            self.assertEqual(set(p["records"]),modes)
            for name,v in p["records"].items():
                self.assertEqual(v["ledger"],dict(upload=196,returned=196,ack=147))
                self.assertEqual([sum(row) for row in v["support"]],split["owner"])
                self.assertEqual(sum(t[1]+t[3] for t in v["support"]),split["calls"])
                self.assertEqual(len(v["local"]),8)
                self.assertTrue(all(0<=z<=1 for z in v["shared"]))
                if name.endswith("_event"):
                    self.assertEqual(v["calls"],8)
                    self.assertEqual(v["drift"],0.)
                else:
                    self.assertEqual(v["calls"],split["support"])
                    self.assertEqual(v["support"],p["records"][name[:-4]+"event"]["support"])
            for k,v in p["scores"].items():
                self.assertEqual(sum(v["branch"]),split["evaluation"]["rows"])
                if k.startswith("constant"):
                    self.assertEqual(v["branch"][1],0)
                for way in ("shared","local"):
                    z = v[way]
                    self.assertTrue(0<=z["miss"]<=split["evaluation"]["calls"])
                    self.assertTrue(0<=z["false"]<=split["evaluation"]["rows"]-split["evaluation"]["calls"])
                    if not split["evaluation"]["ignored_episodes"]:
                        self.assertEqual(z["brier"],z["clean_brier"])
                        self.assertEqual(z["hit"],z["clean_hit"])

    def test_contrasts(self):
        result = True
        for p in self.groups.values():
            for k in CONTROLS:
                target = p["scores"]["last_event"]["shared"] if k=="last_event" else p["controls"][
                    "guard" if k=="calibration" else "prevalence"]
                t = p["compared"][k]
                result &= t["interval"][1]<0
                self.assertAlmostEqual(t["delta"],p["scores"][ARM]["shared"]["brier"]-target["brier"],places=13)
                self.assertLessEqual(t["wins"]+t["losses"],50)
        self.assertEqual(result,self.data["success"])

    def test_clock(self):
        for name in ("timing.json","timing_repeat.json"):
            c = read(name)
            self.assertEqual(c["panels"].keys(),self.groups.keys())
            for k,r in c["panels"].items():
                self.assertEqual(r["times"].keys(),self.groups[k]["records"].keys())
                for group in r["times"].values():
                    self.assertEqual(set(group),set(IMAGES))
                    for wall,cpu,kernel,a,b in group.values():
                        self.assertTrue(wall>=kernel>0 and min(cpu,a,b)>0)
