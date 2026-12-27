"""Recheck the released aggregates without importing the SDK or running a model."""
from json import loads
from pathlib import Path
from unittest import TestCase


class Totals(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = loads(Path(__file__).with_name("results.json").read_text(encoding="utf-8"))
        cls.out = cls.record["trial"]

    def test_all_cuts(self):
        # Seven events, six possible internal cuts. Each cut occurs in half the partitions.
        count = 2**6
        cuts = 6*(count//2)
        fresh = 2*7*count
        # Each noninitial block overlaps by one, then every block is sent twice, on both paths.
        supplied = 2*2*(7*count + cuts)
        self.assertEqual(self.out["partitions"], dict(
            duplicate=count, observed=count, packets=2*2*(count+cuts), supplied=supplied,
            retry_items=supplied-fresh, unique_items=fresh, shadow_hints=count+2*(count//2)))
        self.assertEqual(self.out["cases"]["shadow"]["right"], 3)
        self.assertEqual(self.out["cases"]["contrary"]["right"], 1)
        self.assertEqual(sum(v.get("hints", 0) for v in self.out["cases"].values()), 6)

    def test_outcomes(self):
        cases = self.out["cases"]
        expected = dict(teacher="learned", repeat="duplicate", shadow="observed", contrary="observed",
                        decline="denied", terminal_refusal="denied", stop_observation="stopped",
                        withdraw="denied", immediate="cancelled", after_turn="cancelled")
        self.assertEqual({k: v["status"] for k, v in cases.items()}, expected)
        cancelled = [v for v in cases.values() if v["status"] == "cancelled"]
        full = len(cases)-len(cancelled)
        self.assertEqual(self.out["aggregate"], dict(
            runners=len(cases), model_turns=3*full+len(cancelled), overlapping=len(cases),
            old_version_refusal=1, tool_started=3*full+sum(v["started"] for v in cancelled),
            tool_completed=3*full+sum(v["finished"] for v in cancelled)))
        self.assertEqual(cases["after_turn"]["finished"], 2)
        for v in cancelled:
            self.assertEqual(v["started"], 2)
            self.assertTrue(0 <= v["finished"] <= v["started"])
        self.assertEqual([self.out[k] for k in ("learned", "action_rows", "seen", "ending_rows", "active")],
                         [1, 3, 1, 0, 0])
        self.assertEqual(self.record["regression"]["legacy"], dict(sdk="0.28.0", tests=13, skipped=0))
        self.assertEqual(self.record["regression"]["stream"], dict(sdk="0.30.0", tests=7, skipped=0))
        self.assertEqual(len(self.record["measurements"]), 2)
        for sample in self.record["measurements"]:
            self.assertGreater(min(sample["cpu_ns"], sample["elapsed_ns"]), 0)
