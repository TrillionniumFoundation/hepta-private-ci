"""Verify the published anonymous arithmetic; no SDK, accounts or task records needed."""
from collections import Counter
import json
from pathlib import Path
import unittest

from .bounds import summary


HERE = Path(__file__).resolve().parent


def load(filename):
    return json.loads((HERE/filename).read_text())


class Published(unittest.TestCase):
    def setUp(self):
        self.r = load("results.json")

    def test_budget(self):
        entry = load("lock.json")
        old = load("../transfer/lock.json")
        self.assertEqual(old, {k: entry[k] for k in old})
        self.assertEqual(151, entry["setup"]["entered"]+entry["training"]["entered"])
        self.assertEqual(entry["labels"], 74)
        self.assertEqual(entry["training_amount"], 2)
        self.assertEqual(entry["amounts_in_training"], 38)
        data = self.r
        self.assertEqual(data["sent"], 1 + sum(c["sent"] for c in data["wire"].values()))
        self.assertEqual(data["received"], 1 + sum(c["received"] for c in data["wire"].values()))
        self.assertEqual(len(data["wire"]), 14)
        for method in ("wire", "sdk", "paired", "groups"):
            self.assertEqual(set(data[method]), set(data["totals"]))
        for arm, row in data["totals"].items():
            fees = Counter(data["sdk"][arm])
            n = fees["tasks"]
            self.assertEqual(n, 64)
            self.assertEqual(n, row["tasks"])
            self.assertEqual(fees["permissions"], n)
            self.assertEqual(row["denied"], fees["denied"])
            self.assertEqual(row["declined"], fees["declined"])
            self.assertEqual(fees["approved"]+fees["denied"], fees["interruptions"])
            self.assertEqual(fees["interruptions"]+n, fees["model_calls"])
            self.assertEqual(row["entered"], fees["approved"])
            self.assertEqual(row["entered"], fees["entered"])
            self.assertEqual(row["entered"], sum(fees[x] for x in (
                "identities", "reads", "assistant_ops", "device_ops", "quote_steps", "reports", "questions")))
            self.assertEqual(fees["assistant_ops"], row["roaming"]+row["refueled"])
            self.assertEqual(fees["device_ops"], row["device_ops"])
            self.assertEqual(fees["quote_steps"], 3*(row["refueled"]+row["declined"]))
            self.assertEqual(row["units"], row["refueled"]*(1 if arm == "one" else 2))
            self.assertEqual(fees["suggested"], fees["assistant_ops"]+fees["blocked"]+fees["declined"])
            seen = n-fees["denied"]
            for x in ("identities", "reads", "reports"):
                self.assertEqual(seen, fees[x])
            self.assertEqual(fees["questions"], (1 if arm == "core" else 5)*seen)
            self.assertEqual(data["wire"][arm]["sent"], fees["entered"]+3*n+2*seen)
            self.assertEqual(data["wire"][arm]["received"], fees["entered"]+n+seen)

    def test_pairing(self):
        data = self.r
        primary = data["totals"]["ur"]["accepted"]
        self.assertEqual(data["service"]["tasks"], 6)
        self.assertEqual(data["service"]["denied"], 6)
        self.assertEqual(data["service"]["passed"], 0)
        self.assertEqual(data["service"]["actions"], 0)
        self.assertEqual(data["initial"]["tasks"], 64)
        for k, row in data["totals"].items():
            pair = data["paired"][k]
            self.assertEqual(sum(pair.values()), 64)
            self.assertEqual(pair["both"]+pair["only_arm"], row["accepted"])
            self.assertEqual(pair["both"]+pair["only_ur"], primary)
            self.assertEqual(row["assertions"], data["initial"]["assertions"])
            self.assertEqual(row["drift"], 0)
            self.assertLessEqual(row["accepted"], row["environment"])
            self.assertLessEqual(row["accepted"]+row["declined"]+row["denied"], 64)
            self.assertLessEqual(row["excellent"], row["connected"])
            self.assertLessEqual(row["connected"]-row["visible_but_failed"], row["environment"])
            if k != "deny":
                for a in ("actual", "proposal"):
                    self.assertEqual(row["environment"],
                                     row[a+"_hit"]-row[a+"_hit_failed"]+row[a+"_miss_passed"])
            group = data["groups"][k]
            self.assertEqual(group["groups"], 8)
            self.assertLessEqual(8*group["minimum"], row["accepted"])
            self.assertGreaterEqual(8*group["maximum"], row["accepted"])
            self.assertLessEqual(8*group["full"], row["accepted"])
            self.assertEqual(group["full"] == 8, row["accepted"] == 64)
        stop = data["totals"]["deny"]
        self.assertEqual(stop["entered"], 0)
        self.assertEqual(stop["environment"], data["initial"]["passed"])
        self.assertEqual(data["totals"]["decline"]["refueled"], 0)

    def test_code_size(self):
        bound = load("bounds.json")
        self.assertEqual(bound, summary())
        self.assertEqual([bound[str(i)]["min_deleted_all"] for i in range(3)], [64, 32, 0])
        for i in range(3):
            self.assertEqual(bound[str(i)]["exact"], 16*(1 << i))
            self.assertEqual(bound[str(i)]["strict"], min(64, 16*(1+(1 << i))))
        for bits, names in enumerate((("none", "both", "strict"), ("U", "R", "joint"), ("ur",))):
            for k in names:
                self.assertLessEqual(self.r["totals"][k]["proposal_hit"], bound[str(bits)]["exact"])

    def test_separate_signal_from_guard_and_amount(self):
        cases, host = self.r["totals"], self.r["sdk"]
        for arm in ("ur", "raw", "hand", "both", "joint", "none"):
            self.assertEqual(cases[arm]["accepted"], 64)
            self.assertEqual(cases[arm]["actual_hit"], 64)
            self.assertEqual(host[arm]["entered"], 880)
        bound = summary()
        for bits, arm in enumerate(("both", "joint", "ur")):
            self.assertEqual(cases[arm]["proposal_hit"], bound[str(bits)]["exact"])
            self.assertEqual(host[arm]["blocked"], bound[str(bits)]["min_deleted_all"])
        self.assertEqual(cases["strict"]["actual_hit"], bound["0"]["strict"])
        self.assertEqual(cases["one"]["excellent"], 64)
        self.assertEqual(cases["one"]["actual_hit"], 64)
        self.assertEqual(cases["one"]["accepted"], 32)
        self.assertEqual(cases["one"]["miss_assert_data_refueling_amount"], 32)
        self.assertEqual(cases["one"]["miss_assert_internet_speed"], 0)
        self.assertEqual(cases["one"]["miss_assert_mobile_data_status"], 0)
        self.assertEqual(cases["core"]["actual_hit_failed"], 64)
        self.assertEqual(cases["device"]["accepted"], 16)
        self.assertEqual(cases["decline"]["declined"], 32)
