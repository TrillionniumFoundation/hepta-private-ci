"""Local receipt tests. No training, PRNG or model evaluation."""
import base64
from decimal import Decimal
import json
import lzma
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify as v


class Tests(unittest.TestCase):
    def setUp(self):
        self.raw = {h:(HERE / (h+".json")).read_bytes() for h in v.VERSIONS}
        self.unit = json.loads(self.raw["colab"])
        self.traces = self.unit["traces"]
        self.receipts = json.loads((HERE/"receipts.json").read_bytes())
        self.logs = self.receipts["executions"]

    def test_complete(self):
        data = v.audit()
        self.assertEqual(v.formatted(data), (HERE/"verified.json").read_bytes())
        summary = data["shared_trajectory"]
        self.assertEqual(summary["unique_transitions"],480)
        self.assertEqual([sum(r[k] for r in summary["by_trace"]) for k in
                          ("half_ties","clipped","cost_increases")], [239,0,246])
        self.assertEqual([r["gradient_mismatches"] for r in data["old_vs_new_ticks"].values()], [480,480])

    def test_tie_and_projection(self):
        cases = [(0,1,0), (1,1,0), (-1,1,-2), (-2,-1,-2), (1,-1,2), (-1,-3,0),
                 (-3*v.S,3,-3*v.S), (3*v.S,-7,3*v.S)]
        for t,g,new in cases:
            self.assertEqual(v.next_tick(t,g)[0],new)

    def test_incomplete(self):
        self.traces[1]["cost_ticks"].pop()
        self.assertRaisesRegex(ValueError, "cost_ticks", v.summarize,self.traces)

    def test_wrong_order(self):
        self.traces.reverse()
        self.assertRaisesRegex(ValueError,"seed and mode", v.summarize,self.traces)

    def test_type(self):
        self.traces[2]["full"] = 1
        self.assertRaisesRegex(ValueError,"seed and mode", v.summarize,self.traces)

    def test_integer_only(self):
        self.traces[1]["gradient_ticks"][10] = True
        self.assertRaisesRegex(ValueError,"gradient_ticks", v.summarize,self.traces)

    def test_invalid_rounding(self):
        self.traces[4]["states"][42] += 1
        self.assertRaisesRegex(ValueError,"transition 4 42",v.summarize,self.traces)

    def test_wrong_tape(self):
        self.traces[1]["tape"] = self.traces[3]["tape"]
        self.assertRaisesRegex(ValueError,"within-seed",v.summarize,self.traces)

    def test_header(self):
        self.unit["production"] = 0
        self.assertRaisesRegex(ValueError,"header",v.validate_wire,v.enc(self.unit),"3.13.18")

    def test_traces_digest(self):
        self.traces[0]["cost_ticks"][1] += 1
        self.assertRaisesRegex(ValueError,"trace integrity",v.validate_wire,v.enc(self.unit),"3.13.18")

    def test_cross_machine(self):
        self.traces[0]["cost_ticks"][1] += 1
        self.unit["traces_sha256"] = v.sha(v.enc(self.traces))
        self.raw["colab"] = v.enc(self.unit)
        self.assertRaisesRegex(ValueError,"cross-machine",v.compare,self.raw)

    def test_outer_success_only(self):
        self.logs["rog-s180receipt"]["output"] = ""
        self.assertRaisesRegex(ValueError,"cloud inspect",v.logs,self.receipts,self.raw,self.traces)

    def test_terminal_and_collect_must_agree(self):
        x = self.logs["rog-s180receipt"]
        x["output"] = x["output"].replace("22622", "22621", 1)
        self.assertRaisesRegex(ValueError,"cloud inspect",v.logs,self.receipts,self.raw,self.traces)

    def test_summary_must_match(self):
        x = self.logs["desktop-s180desk"]
        x["output"] = x["output"].replace("281311","281312",1)
        self.assertRaisesRegex(ValueError,"local output",v.logs,self.receipts,self.raw,self.traces)

    def test_prior_dispatch(self):
        x = self.logs["rog-s180ticks"]
        x["output"] = x["output"].replace("NO_READY_ACCOUNT","PLANNED")
        self.assertRaisesRegex(ValueError,"dispatch",v.logs,self.receipts,self.raw,self.traces)

    def test_legacy_seed_alignment(self):
        raw = lzma.decompress(base64.b64decode((HERE/"old.xz64").read_bytes()))
        doc = json.loads(json.loads(raw)["local"],parse_float=Decimal)
        runs = doc["training"]["runs"]
        expected = v.compare_old(doc,self.traces)
        runs.reverse()
        self.assertEqual(v.compare_old(doc,self.traces),expected)
        runs[1] = runs[0]
        self.assertRaisesRegex(ValueError,"legacy unique pairs",v.compare_old,doc,self.traces)


if __name__ == "__main__":
    unittest.main()
