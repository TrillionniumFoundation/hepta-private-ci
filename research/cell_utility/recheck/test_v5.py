import json
from pathlib import Path
from unittest import TestCase
from .v5_snapshot import NEW,HEAD


class Snapshot(TestCase):
    def test_link(self):
        def read(name):
            return json.loads((Path(__file__).parent/(name+".json")).read_bytes())
        p,q,a,b,r,s = map(read,("v4_snapshot","v5_snapshot","hepta_trees_25","hepta_trees_26",
                                "variants","variants_26"))
        self.assertEqual(q["previous"],HEAD)
        self.assertEqual(q["main"]["tree"],b["main"]["tree"])
        self.assertEqual(NEW,b["main"]["commit"])
        self.assertEqual(q["main"]["paths"],sum(b["main"]["leaves"].values()))
        self.assertEqual(q["main"]["paths"],p["main"]["paths"]+28)
        self.assertEqual(q["codex_rs"],p["codex_rs"])
        self.assertEqual(len(q["changed"]),31)
        self.assertEqual(sum(row["bytes"] for row in q["changed"].values()),q["checked_delta_bytes"])
        for before,after in ((a,r),(b,s)):
            self.assertEqual(before["snapshot"],after["snapshot"])
            self.assertEqual(sum(x["heads"] for x in after["combinations"]),before["snapshot"]["count"])
            self.assertEqual(len(after["packages"]),17)
        self.assertEqual(sum(v!=s["packages"][k] for k,v in r["packages"].items()),6)
        self.assertEqual(s["overall"]["blobs"]-r["overall"]["blobs"],40)
        self.assertEqual(r["packages"]["hepta-neuron"],s["packages"]["hepta-neuron"])
        for k,v in b["scope"].items():
            if k.startswith("codex-rs/hepta-neuron"):
                self.assertEqual(v["ids_sha256"],a["scope"][k]["ids_sha256"])
