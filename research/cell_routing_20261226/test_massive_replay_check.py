"""Mutation tests for the portable replay and the strict byte mode."""
import json
import math
import unittest

from massive_replay_check import check, reference


class ReplayCheck(unittest.TestCase):
    def test_reference_is_exact(self):
        for name in ("match", "curvature"):
            self.assertTrue(check(name, json.loads(reference(name)), exact=True)["byte_equal"])

    def test_roundoff_is_visible(self):
        doc = json.loads(reference("match"))
        doc["gradient"]["mu"] = math.nextafter(doc["gradient"]["mu"], math.inf)
        self.assertEqual(check("match", doc)["changes"], {"gradient": 1})
        with self.assertRaisesRegex(ValueError, "byte replay"):
            check("match", doc, exact=True)

    def test_policy_data_and_types(self):
        for mutation in (lambda d: d["gradient"].update(steps=29.0),
                         lambda d: d["gradient"].update(steps=30),
                         lambda d: d.pop("chosen"),
                         lambda d: d.update(pairs="unrelated"),
                         lambda d: d["gradient"].update(rate=1.0),
                         lambda d: d["gradient"].update(mu=math.nan)):
            doc = json.loads(reference("match"))
            mutation(doc)
            with self.assertRaises(ValueError):
                check("match", doc)

    def test_packet_and_geometry(self):
        for mutation in (lambda d: d["frames"][0].pop(),
                         lambda d: d["scores"]["0"]["v"]["full"]["exact"].pop(),
                         lambda d: d["errors"]["8"]["3"].__setitem__(0, 0.0),
                         lambda d: d["bounds"]["3"]["quantized"].__setitem__(
                             0, math.nextafter(d["errors"]["8"]["3"][0], 0.0))):
            doc = json.loads(reference("curvature"))
            mutation(doc)
            with self.assertRaises(ValueError):
                check("curvature", doc)


if __name__ == "__main__":
    unittest.main()
