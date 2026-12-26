"""Fully synthetic two-file interleavings. The relay alone owns control ingress."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import relay, study


class DualTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.choices = [[1, 2, 3], [5, 6, 7], [2, 1, 0]]

    def test_stale_control_and_early_action(self):
        for enabled in (False, True):
            result = relay.lost_link(self.root/str(enabled), self.choices, enabled)
            self.assertEqual(result["after_announced_acceptance"], not enabled)
            self.assertTrue(result["old_while_uninformed"])

    def test_all_handoffs(self):
        cases = [relay.points(self.root/str(i), self.choices, i) for i in range(5)]
        self.assertEqual([case["exchanges"] for case in cases], [2, 2, 1, 1, 0])
        result = relay.effects(self.root/"effects", self.choices)
        self.assertEqual((result["exits"], result["effects"]), (3, 1))

    def test_duplicate_delivery_and_wrong_control(self):
        with relay.linked(self.root/"pair", self.choices, True) as p:
            request = relay.offer("active")
            offer = p.reg(request)
            self.assertEqual(offer, p.reg(request))
            self.assertEqual(p.exe(offer), p.exe(offer))
            p.reg(dict(request, slot=1), True)
            p.exe(dict(offer, choice=6), True)
            p.exe(dict(relay.task(offer), actor=1), True)
            p.reg(dict(op="begin", old=2), True)
            control = p.reg(dict(op="begin", old=1))
            p.reg(dict(op="begin", old=1), True)
            p.exe(dict(control["dispatch"], new=8), True)
            p.complete(control)
            p.exe(offer, True)
            p.exe(relay.task(offer), True)
            relay.audit(p, "active", None)
            p.live(2)
            p.reg(dict(request, epoch=2), True)

    def test_evidence(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("full recording required")
        data = json.loads(path.read_bytes())
        for name, digest in data["sources"].items():
            self.assertEqual(study.c.digest((study.HERE/name).read_bytes()), digest)
        self.assertLess(data["memory"]["upper_bytes"], 700_000_000)
        self.assertEqual(len(data["handoff"]), 5)
        self.assertEqual(data["outcomes"]["effects"], 1)
        for tag in ("early", "confirmed"):
            metric = data[tag]["metrics"]
            self.assertEqual((metric["verified"], metric["wrong"]), (256, 0))
            self.assertEqual(metric["action_calls"], 768)
            self.assertEqual(metric["control_calls"], 24 if tag == "early" else 40)
            self.assertEqual(data[tag]["offline"]["after_announced_acceptance"], tag == "early")
            for stage in metric["timing"]:
                self.assertEqual(stage["stop_ms"] <= stage["acceptance_ms"], tag == "confirmed")
