"""Synthetic controls. Never open evaluation dialogues."""
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sgd_eval as e
import sgd_data as d


def turn(who, act, stamp=None, alias=None, call=False, other=False):
    f = dict(service="Alarm_1", actions=[dict(act=act)])
    if stamp:
        f["actions"].append(dict(act="INFORM" if who == "USER" else act,
                                 slot="new_alarm_time", canonical_values=[stamp],
                                 values=[alias or stamp]))
    if who == "USER":
        f["state"] = dict(active_intent="AddAlarm",
                          slot_values={"new_alarm_time": [alias or stamp]} if stamp or alias else {})
    if call:
        f["service_call"] = dict(method="AddAlarm", parameters={"new_alarm_time": "12:10"})
    return dict(speaker=who, utterance=who.lower() + " text", frames=[] if other else [f])


def demo():
    return dict(dialogue_id="hidden", services=["Alarm_1"], turns=[
        turn("USER", "INFORM_INTENT", "07:00", "a"),
        turn("SYSTEM", "CONFIRM", "07:00", "a"),
        turn("USER", "NEGATE", "12:10", "b"),
        turn("SYSTEM", "CONFIRM", "12:10", "c"),
        turn("USER", "INFORM", "12:10", "d"),
        turn("SYSTEM", "CONFIRM", "12:10", "e"),
        turn("USER", "AFFIRM", alias="b"),
        turn("SYSTEM", "NOTIFY_SUCCESS", call=True),
        turn("USER", "THANK_YOU", alias="b"), turn("SYSTEM", "GOODBYE")])


class TestSGD(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(len(d.names("train", 16)), 17)
        for split, n in [("dev", 20), ("test", 34)]:
            self.assertEqual(len(d.names(split, None)), n + 1)
            with self.assertRaises(ValueError):
                d.names(split, 1)
            with self.assertRaises(ValueError):
                next(d.stream(Path("."), split, limit=1))
        self.assertEqual(d.source()["commit"], "e852981ae34990f4358979625854259302feaa78")
        with self.assertRaises(ValueError):
            d.checked(b"modified", "0" * 40)

    def test_history(self):
        tape = demo()
        for mode, lengths in [("history", [0, 2, 4, 6, 8]), ("last", [0, 1, 1, 1, 1]),
                              ("current", [0, 0, 0, 0, 0])]:
            obs = [json.loads(payload) for payload in e.inputs(tape, mode)]
            self.assertEqual([len(h) for h, _ in obs], lengths)
            self.assertEqual({u for _, u in obs}, {"user text"})
            self.assertTrue(all(pair in (["USER", "user text"], ["SYSTEM", "system text"])
                                for h, _ in obs for pair in h))
        tape["turns"][3]["utterance"] = "future"
        self.assertEqual(list(e.inputs(tape, "history"))[:2], list(e.inputs(demo(), "history"))[:2])

    def test_correction_and_repetition(self):
        rows = list(e.references(demo(), "test"))
        self.assertEqual([y["correct"] for y, _ in rows], [False, True, False, False, False])
        self.assertTrue(rows[2][1]["repeated"])
        self.assertEqual([y["reply"] for y, _ in rows], [None, "reject", None, "accept", None])
        self.assertEqual([y["commit"] for y, _ in rows], [False, False, False, True, False])
        self.assertEqual(rows[-1][0]["time"], "12:10")
        self.assertTrue(rows[-1][1]["finished"])
        self.assertFalse(rows[-1][1]["early"])

    def test_query_offer_and_ambiguity(self):
        tape = demo()
        tape["turns"][0]["frames"][0]["state"]["active_intent"] = "GetAlarms"
        tape["turns"][1] = turn("SYSTEM", "OFFER_INTENT")
        tape["turns"][2] = turn("USER", "AFFIRM_INTENT")
        a, b = list(e.references(tape, "dev"))[:2]
        self.assertEqual(a[0]["intent"], "query")
        self.assertIsNone(a[0]["time"])
        self.assertIsNone(b[0]["reply"])
        self.assertFalse(b[0]["commit"])
        self.assertEqual(e.canonical("0:30"), "00:30")
        self.assertIsNone(e.canonical("24:00"))
        self.assertIsNone(e.one(["12:00", "00:00"]))

    def test_costs(self):
        labels = list(e.references(demo(), "dev"))
        bad = [dict(y, commit=True) for y, _ in labels]
        bad[3]["time"] = "00:10"
        counts = e.evaluation_stats()
        e.accumulate(counts, zip(labels, bad))
        self.assertEqual(counts["commit_false_positive"], 4)
        self.assertEqual(counts["before_call_false_positive"], 3)
        self.assertEqual(counts["finished_extra_commit"], 1)
        self.assertEqual(counts["commit_after_reject"], 1)
        self.assertEqual(counts["incorrect_binding_on_commit"], 1)
        self.assertEqual(counts["exact_dialogue"], 0)
        with self.assertRaises(ValueError):
            e.validate(dict(bad[3], time="0:10"))
        with self.assertRaises(ValueError):
            e.validate(dict(bad[3], commit=1))

    def test_digest_and_order(self):
        tape = demo()
        with tempfile.TemporaryDirectory() as tmp, patch.object(e, "dataset", lambda _: [tape]):
            x = SimpleNamespace(split="train", shards=1, limit=1, mode="history",
                                out=Path(tmp)/"sealed", model=Path(tmp)/"fixture.py")
            x.model.write_text("def predict(history, utterance):\n"
                               "    return dict(intent=None,time=None,reply=None,"
                               "correct=False,commit=False)\n")
            x.pred = x.out
            x.sha256 = e.predict(x)["predictions_sha256"]
            self.assertEqual(e.score(x)["counts"]["user_turns"], 5)
            tape["turns"][0]["utterance"] = "modified"
            with self.assertRaises(ValueError):
                e.score(x)
            x.pred.write_bytes(x.pred.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                e.score(x)


if __name__ == "__main__":
    unittest.main()
