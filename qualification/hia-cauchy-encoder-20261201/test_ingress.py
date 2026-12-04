"""Finite arithmetic and ingress controls; no HIA/Rust accuracy experiment."""
import copy
import json
from pathlib import Path
import unittest
import ingress as m

HERE = Path(__file__).resolve().parent


class IngressControls(unittest.TestCase):
    def setUp(self):
        self.raw = (HERE / "encoder.json").read_bytes()
        self.encoder = m.admit_encoder(self.raw, m.sha(self.raw))
        self.document = json.loads(self.raw)

    def test_exact_cancellation_and_rounding(self):
        for scale in (1, 2, 1007, 2547, 16384):
            for distance in (0, 1, 2, 15, 16, 1024, 16383, 16384):
                original = m.Q * (scale * m.FACTOR) // ((scale + distance) * m.FACTOR)
                reduced = m.Q * scale // (scale + distance)
                self.assertEqual(original, reduced)
                self.assertLessEqual(reduced * (scale + distance), m.Q * scale)
                self.assertGreater((reduced + 1) * (scale + distance), m.Q * scale)
        first = list(self.encoder.centers[:64])
        self.assertEqual(sum((x-y)**2 for x,y in zip(first, first, strict=True)), 0)

    def test_canonical_encoder_refusals(self):
        with self.assertRaisesRegex(ValueError, "fixed encoder"):
            m.admit_encoder(self.raw, "0"*64)
        noncanonical = self.raw + b" "
        with self.assertRaisesRegex(ValueError, "canonical encoder"):
            m.admit_encoder(noncanonical, m.sha(noncanonical))
        for fault in ("profile", "width", "center-count", "center-grid", "center-digest", "median"):
            with self.subTest(fault=fault):
                obj = copy.deepcopy(self.document)
                if fault == "profile":
                    obj["rounding"] = "nearest"
                elif fault == "width":
                    obj["input_width"] = True
                elif fault == "center-count":
                    obj["centers"].pop()
                elif fault == "center-grid":
                    obj["centers"][0]["features_q24"][0] += 1
                elif fault == "center-digest":
                    obj["centers"][0]["input_digest"][0] ^= 1
                else:
                    obj["scale_squared_q48"] += m.FACTOR
                raw = json.dumps(obj, separators=(",", ":")).encode()
                with self.assertRaises(ValueError):
                    m.admit_encoder(raw, m.sha(raw))

    def test_input_identity_and_lattice_refusals(self):
        words = [v*m.GRID for v in self.encoder.centers[:64]]
        original = m.request(self.encoder, words)
        self.assertEqual(m.admit_input(self.encoder, original), self.encoder.centers[:64])
        for fault in ("encoder", "generation", "layout", "digest", "nongrid", "negative", "high", "width"):
            with self.subTest(fault=fault):
                changed = copy.deepcopy(original)
                if fault in ("encoder", "layout"):
                    changed[{"encoder":"encoder_digest","layout":"layout_sha256"}[fault]] = "0"*64
                elif fault == "generation":
                    changed["generation"] = 3
                elif fault == "digest":
                    changed["input_digest"] = "0"*64
                else:
                    if fault == "width":
                        changed["features_q24"].pop()
                    else:
                        changed["features_q24"][0] = {"nongrid":1,"negative":-m.GRID,"high":m.Q+m.GRID}[fault]
                    changed["input_digest"] = m.digest_vector(changed["features_q24"]).hex()
                with self.assertRaises(ValueError):
                    m.admit_input(self.encoder, changed)


if __name__ == "__main__":
    unittest.main()

