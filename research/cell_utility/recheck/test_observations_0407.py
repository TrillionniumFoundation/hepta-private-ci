import json
from pathlib import Path
from unittest import TestCase
from .observations_0407 import REV


def read(key):
    return json.loads((Path(__file__).parent/(key+".json")).read_bytes())


class Followup(TestCase):
    def test_delta(self):
        v,w = read("variants_26"),read("variants_0407")
        a,b = read("hepta_trees_26"),read("hepta_trees_0407")
        self.assertEqual(v["snapshot"],a["snapshot"])
        self.assertEqual(w["snapshot"],b["snapshot"])
        self.assertEqual(a["main"],b["main"])
        self.assertEqual(b["distinct_blob_ids"]-a["distinct_blob_ids"],776)
        self.assertEqual(sum(p!=w["packages"][k] for k,p in v["packages"].items()),4)
        for key in ("joint","same_packages","observation_impl","main_definitions","combinations"):
            self.assertEqual(w[key],v[key])
        self.assertEqual(w["overall"]["defined"],v["overall"]["defined"])
        self.assertEqual(w["overall"]["blobs"],29838)
        self.assertEqual(w["overall"]["bytes"],537883091)

    def test_net(self):
        d = read("observations_0407")
        self.assertEqual(d["revision"],REV)
        table = d["acquisition"]
        self.assertEqual(d["acknowledged"],84)
        self.assertEqual(table["chosen"]["net"],table["parent"]["net"])
        self.assertEqual(table["chosen"]["net"]-table["never"]["net"],-4)
        self.assertEqual(d["reactive"]["first_flip"],228)
        self.assertEqual(d["batches"]["affinity"]["timely"],5)
        self.assertEqual(d["batches"]["both"]["timely"],3)
        for group in d["nlu"].values():
            models = group["models"]
            self.assertGreater(models["exact_safe"]["correct"],models["safe"]["correct"])
            self.assertGreater(models["safe"]["correct"],group["baseline"])
        self.assertFalse(d["external_consumption_verified"] or d["payments"])
