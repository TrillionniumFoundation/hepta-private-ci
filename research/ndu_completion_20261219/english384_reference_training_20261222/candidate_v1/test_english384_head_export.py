"""Eight future data-only checks; synthetic coefficient fixtures, never trained.
Not executed by this source package. No model, file I/O or runtime selection.
"""
import copy
import json
import struct
import unittest

from english384_head_export import IDENTITIES, PROVENANCE, Q, export_head


def hexword(value):
    return struct.pack("<d", value).hex()


def master(weights=None, bias=0.0):
    return {"schema": "hepta.english384.linear-master.v1", "role": "task",
            "weights_f64_le": list(weights) if weights is not None else [hexword(0.0)] * 384,
            "bias_f64_le": hexword(bias),
            "provenance": {name: "2" * 64 for name in PROVENANCE}}


def identities():
    return {name: "1" * 64 for name in IDENTITIES}


class ExportCases(unittest.TestCase):
    def test_zero_original_head_and_no_authority(self):
        raw, report = export_head(master(), identities(), "task-left")
        head, evidence = json.loads(raw), json.loads(report)
        self.assertEqual(head["schema"], "hepta.sequence-reader.head.v1")
        self.assertEqual(head["value_q24"], [0] * 384)
        self.assertEqual(head["local_q24"], head["value_q24"])
        self.assertIsNone(evidence["numeric_native_qualification"])
        self.assertFalse(evidence["training_provenance_admitted_here"])
        self.assertFalse(evidence["execution_authority"])

    def test_signed_binary64_half_even_boundaries(self):
        values = [2.0 ** -25, -(2.0 ** -25), 3 * 2.0 ** -25, -3 * 2.0 ** -25]
        weights = [hexword(value) for value in values] + [hexword(0.0)] * 380
        raw, report = export_head(master(weights), identities(), "task-left")
        self.assertEqual(json.loads(raw)["value_q24"][:4], [0, 0, 2, -2])
        evidence = json.loads(report)
        for error in evidence["weight_errors"]:
            self.assertLessEqual(abs(int(error["numerator"])) * (1 << 25),
                                 int(error["denominator"]))

    def test_negative_zero_master_retained_integer_zero(self):
        weights = [hexword(-0.0)] + [hexword(0.0)] * 383
        raw, report = export_head(master(weights, -0.0), identities(), "task-left")
        self.assertEqual(json.loads(raw)["value_q24"][0], 0)
        self.assertEqual(json.loads(report)["weights_f64_le"][0], "0000000000000080")
        self.assertEqual(json.loads(report)["bias_f64_le"], "0000000000000080")

    def test_all384_nonzero_coordinates_preserved(self):
        weights = [hexword((1 if j % 2 == 0 else -1) / 256) for j in range(384)]
        raw, report = export_head(master(weights), identities(), "task-right")
        head = json.loads(raw)
        self.assertEqual(head["value_q24"],
                         [Q // 256 if j % 2 == 0 else -(Q // 256) for j in range(384)])
        self.assertEqual(head["local_q24"], head["value_q24"])
        self.assertEqual(head["query_q24"], [0] * 384)
        self.assertEqual(head["key_q24"], [0] * 384)
        self.assertEqual(json.loads(report)["quantized_words"], 385)

    def test_each_nonfinite_master_rejected(self):
        for value in (float("nan"), float("inf"), -float("inf")):
            item = master()
            item["weights_f64_le"][0] = hexword(value)
            with self.assertRaises(ValueError):
                export_head(item, identities(), "task-left")

    def test_short_and_long_width_rejected(self):
        for count in (383, 385):
            with self.assertRaises(ValueError):
                export_head(master([hexword(0.0)] * count), identities(), "task-left")

    def test_coordinate_valid_but_exact_l2_invalid_rejected(self):
        item = master()
        item["weights_f64_le"][:2] = [hexword(0.125), hexword(0.125)]
        with self.assertRaises(ValueError):
            export_head(item, identities(), "task-left")

    def test_zero_identity_and_extra_master_field_rejected(self):
        ids = identities()
        ids["encoder_digest"] = "0" * 64
        with self.assertRaises(ValueError):
            export_head(master(), ids, "task-left")
        item = copy.deepcopy(master())
        item["self_granted_authority"] = True
        with self.assertRaises(ValueError):
            export_head(item, identities(), "task-left")


if __name__ == "__main__":
    unittest.main()
