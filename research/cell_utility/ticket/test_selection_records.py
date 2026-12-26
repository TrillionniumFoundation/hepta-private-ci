from unittest import TestCase
import json
from .selection import gate,HERE,MODES,SEEDS


class Record(TestCase):
    def test_stages(self):
        def read(name):
            return json.loads((HERE/(name+".json")).read_bytes())
        ref,d,lock = map(read,("entry_score","selection_score","selection_lock"))
        for k in map(str,SEEDS):
            a = d[k]["scores"]
            b = ref[k]["scores"]
            self.assertEqual(set(a),set(MODES))
            self.assertFalse(d[k]["passed"])
            for m,x in a.items():
                self.assertEqual(gate({**b,"main":x}),d[k]["checks"][m])
                for group in ("all","legacy","novel"):
                    self.assertEqual(x["observed"][group]["complete"],x["feedback"][group]["complete"])
            y,p = a["swap_suffix"]["feedback"],b["main"]["feedback"]
            self.assertEqual(y["legacy"]["complete"],p["legacy"]["complete"])
            self.assertEqual(y["novel"]["complete"]-p["novel"]["complete"],53)
            self.assertEqual(p["all"]["false_calls"]-y["all"]["false_calls"],167)
            self.assertEqual(sum(y["false"]),58)
            self.assertEqual(a["main"]["feedback"]["legacy"]["complete"],
                             a["swap_entry"]["feedback"]["legacy"]["complete"])
            for m in ("direct","argmax"):
                self.assertEqual(a[m],d["41"]["scores"][m])
        self.assertLess(max(max(v["error"]) for v in lock["models"].values()),5e-11)
        self.assertEqual(len(lock["rebuild"]["primary_removals"]),6)
