"""Offline tests. Synthetic votes below are never written out as study outcomes."""
from copy import deepcopy
import hashlib
import json
import unittest

import numpy as np

import audit
import blind
from corpus import ROOT, facts, inputs
from event import features, order, rounded
from inspect_media import inspect, visible
import score
from slots import allocate, parse, patch, template


class Contract(unittest.TestCase):
    def test_inputs(self):
        self.assertEqual(len({r["place"] for r in inputs()}), 60)
        self.assertEqual(hashlib.sha256((ROOT / "inputs.json").read_bytes()).hexdigest(),
                         "77d0e4d9876f6ea2b8ed329aa3a7a22e4ae27a25ab6478272e1ef8be0d5c3501")
        for row in inputs():
            s, n = facts(row)
            self.assertEqual(n * (1 if s == "rose" else -1), audit.signed(row))
            self.assertTrue(all(parse(row, template(row))))
        self.assertEqual(facts(dict(values=["8", "9"])), ("rose", 13))

    def test_speech_and_counterexamples(self):
        r = inputs()[0]
        s = "Greece's population rose by four percent from nineteen ninety five to two thousand five."
        self.assertTrue(all(parse(r, s)))
        for a, b in [("Greece", "Germany"), ("population", "fertility"), ("rose", "fell"),
                     ("rose", "did not rise"), ("four", "fourteen"), ("four", "4.3"),
                     ("four", "-4"), ("nineteen ninety five", "2005"), ("by", "to")]:
            self.assertFalse(all(parse(r, s.replace(a, b))))
        self.assertFalse(all(parse(r, s + " Another 12 people.")))
        self.assertFalse(all(parse(r, s + " It fell too.")))
        self.assertEqual(patch(r, "invalid"), template(r))

    def test_ocr(self):
        r = inputs()[0]
        text = "Greece ROSE 4% Population / people 1995 10,727,927 2005 11,113,448"
        self.assertTrue(visible(r, text))
        self.assertFalse(visible(r, text.replace("10,727,927", "10,727,928")))
        self.assertFalse(visible(r, text.replace("1995", "1990")))

    def test_assign(self):
        batch = inputs()[:6]
        correct = list(map(template, batch))
        self.assertEqual(allocate(batch, correct), [0] * 6)
        self.assertEqual(allocate(batch, ["bad"] * 6), [1, 1, 1, 0, 0, 0])
        self.assertEqual(allocate(batch, ["bad"] * 6, 0), [0] * 6)
        with self.assertRaises(ValueError):
            allocate(batch, correct, 7)

    def test_bound(self):
        check = audit.run()
        self.assertEqual(check, json.loads((ROOT / "audit.json").read_text()))
        for p, mask in check["full_match"].items():
            self.assertEqual(mask, [all(parse(r, s)) for r, s in zip(inputs(), score.lines(p), strict=True)])
        for b in check["batches"]:
            self.assertEqual(b["patch"]["actual"], b["perfect_repair_bound"])
            self.assertLessEqual(b["edit"]["actual"], b["edit"]["hindsight"])
            self.assertLessEqual(b["edit"]["hindsight"], b["perfect_repair_bound"])
        self.assertAlmostEqual(score.ce(1.), 0)
        self.assertAlmostEqual(score.ce(0.), 1)

    def test_event(self):
        raw = np.array([[3., 5.], [4., 1.]])
        for mode in ("event", "smooth", "linear"):
            self.assertTrue(np.array_equal(features(raw, mode, 27), features(raw * 8, mode, 27)))
        np.testing.assert_array_equal(rounded(np.array([-.125, .125])), [-13, 13])
        self.assertEqual(order(np.ones((5, 12))), [0, 1, 2, 6, 7, 8])

    def test_complete_delivery(self):
        receipt = score.records("edit_media.jsonl")[9]
        again = inspect(inputs()[9], ROOT / "example")
        self.assertEqual(again["hashes"], receipt["hashes"])
        self.assertEqual(again["read"], [True, True])
        self.assertTrue(again["sync"] and again["geometry"])
        self.assertFalse(all(parse(inputs()[9], score.records("edit_asr.jsonl")[10][2])))

    def test_repaired_readback(self):
        import repairs
        data = repairs.evaluate()
        self.assertEqual(data, json.loads((ROOT / "repairs.json").read_text()))
        self.assertEqual(data["changed_audio"], [2])
        self.assertEqual(data["extra_places"], [4])
        path = ROOT / "example" / "location.mp4"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         score.records("location_media.jsonl")[9]["hashes"]["motion.mp4"])

    def test_receipts_and_results(self):
        recovered = score.run()
        self.assertEqual(recovered, json.loads((ROOT / "results.json").read_text()))
        self.assertEqual(len(recovered["qwen"]["selected"]), 28)
        self.assertEqual(len(recovered["event"]["selected"]), 30)


class BlindTest(unittest.TestCase):
    def setUp(self):
        self.key = {"nonce": "fixture", "panels": {str(j): blind.split(inputs()) for j in range(3)}}
        self.public = {"commit": blind.commit(self.key), "reviewers": {}}
        self.packets = []
        for k, items in self.key["panels"].items():
            self.assertEqual(sum(v[1] == "A" for v in items.values()), 30)
            self.public["reviewers"][k] = dict.fromkeys(items)
            answers = {code: dict.fromkeys(blind.QUESTIONS, v[1]) for code, v in items.items()}
            self.packets.append({"panel": k, "votes": answers})

    def test_unmask_and_tamper(self):
        packet = blind.freeze(self.public, self.packets)
        digest = blind.commit(packet)
        result = blind.reveal(packet, digest, self.key)
        self.assertEqual(result["results"]["overall"]["edit"], 180)
        key = deepcopy(self.key)
        key["nonce"] = "changed"
        with self.assertRaises(ValueError):
            blind.reveal(packet, digest, key)
        packet["responses"].clear()
        with self.assertRaises(ValueError):
            blind.reveal(packet, digest, self.key)

    def test_invalid(self):
        for packets in (self.packets[:2], self.packets + self.packets[:1]):
            with self.assertRaises(ValueError):
                blind.freeze(self.public, packets)
        key = next(iter(self.packets[0]["votes"]))
        self.packets[0]["votes"][key]["facts"] = "invalid"
        with self.assertRaises(ValueError):
            blind.freeze(self.public, self.packets)
        self.packets[0]["votes"].pop(key)
        with self.assertRaises(ValueError):
            blind.freeze(self.public, self.packets)


if __name__ == "__main__":
    unittest.main()
