from hashlib import sha256
import json
import unittest

from . import codec, study


class SourceEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.HERE/"results.json").read_bytes())

    def test_version_and_inputs(self):
        values = self.data
        for filename, expected in values["sources"].items():
            self.assertEqual(sha256((study.HERE/filename).read_bytes()).hexdigest(), expected)
        archived = json.loads((study.HERE.parent/"removal/factor/results.json").read_bytes())
        for key in ("release", "classes", "train", "test", "width"):
            self.assertEqual(values[key], archived[key])
        self.assertEqual(values["fixed"], archived["basis"])
        self.assertEqual(values["fixed"]+values["size"]*values["groups"], values["train"])
        self.assertEqual(values["seed"], 150516)
        self.assertTrue(all(item["num_threads"] == 1 for item in values["environment"]["threads"]))

    def test_wire_charges_and_recovery(self):
        for name, path in self.data["paths"].items():
            self.assertTrue(path["restored"] and path["replay_declined"])
            for key in ("join", "withdraw"):
                event = path[key]
                self.assertEqual(event["responses"], 16)
                self.assertEqual(event["records"], 16)
                self.assertEqual(event["stale_declined"], 16)
                self.assertEqual(event["received"], 16*codec.ACK.size)
                self.assertEqual(event["commands"], 16 if key == "join" else 18)
                self.assertLess(event["score_max"], 1e-7)
                self.assertEqual(event["action_changes"], 0)
            self.assertEqual(path["withdraw"]["sent"], (codec.HEADER.size+32)*18)
            before, after = path["crashes"]
            self.assertEqual((before["status"], after["status"]), (71, 72))
            self.assertFalse(before["already_committed"])
            self.assertTrue(after["already_committed"])
            self.assertEqual(before["before_reopen"]["auxiliary"], 1)
            self.assertEqual(after["before_reopen"]["auxiliary"], 0)
            residue = path["residue"]
            self.assertEqual(residue["initial"]["main"], 16)
            for field in ("max_retired_main", "max_retired_auxiliary", "retained_payloads",
                          "retained_tags"):
                self.assertEqual(residue[field], 0)
            self.assertEqual(residue["negative"], dict(main=16, tag_count=16))
            self.assertEqual(residue["final"]["bytes"], path["withdraw"]["peak_db_bytes"])
        self.assertGreater(self.data["paths"]["moments"]["join"]["sent"],
                           self.data["paths"]["rows"]["join"]["sent"])

    def test_support_bounds(self):
        profiles = self.data["risks"]
        self.assertEqual([r["size"] for r in profiles], [1, 8, 32, 128])
        for risk in profiles:
            n = risk["rows"]
            self.assertEqual(n, 512)
            self.assertEqual(risk["size"]*risk["groups"], n)
            self.assertEqual(risk["oracle_numerator"]/n, risk["oracle_bound"])
            self.assertLessEqual(risk["class_witness"], risk["constant_slot"])
            self.assertLessEqual(risk["constant_slot"], risk["oracle_numerator"])
            self.assertGreaterEqual(risk["union_witness"], max(risk["class_witness"],
                                                               risk["coordinate_witness"]))
            self.assertLessEqual(risk["union_witness"], risk["class_witness"]+risk["coordinate_witness"])
        self.assertEqual(profiles[2]["union_witness"], 453)
        self.assertEqual(profiles[2]["oracle_numerator"], 387)
