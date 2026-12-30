"""CPU checks against two published Rust fixtures and independent arithmetic."""
import hashlib
from fractions import Fraction
import random
import unittest
if __package__:
    from . import hepta_q24 as h
else:
    import hepta_q24 as h

Q = h.Q
DIGEST = "ab" * 32
TEXT, IMAGE = "modality:text", "modality:image"
PROJECTORS = (h.Projector(TEXT, 2, (Q, 0), (0,)), h.Projector(IMAGE, 2, (Q // 2, 0), (0,)))
TEXT_DATA, IMAGE_DATA = (TEXT, [5 * Q, 6]), (IMAGE, [3 * Q, 4])


class ContractChecks(unittest.TestCase):
    def test_ordered_projection(self):
        # hepta-neuron/src/multimodal_stem_tests.rs:49-81
        got = h.project(1, PROJECTORS, [(IMAGE, [2 * Q, 4])])
        self.assertEqual(got["missing_mask"], 1)
        self.assertEqual(got["feature_vector_q24"], (0, Q, Q, 0))

    def test_source_order(self):
        # hepta-neuron/src/multimodal_stem_tests.rs:83-110
        a = h.project(1, PROJECTORS, [TEXT_DATA, IMAGE_DATA])
        b = h.project(1, PROJECTORS, [IMAGE_DATA, TEXT_DATA])
        self.assertEqual(a, b)
        self.assertEqual(b["feature_vector_q24"], (5 * Q, 3 * Q // 2, 0, 0))
        c = h.project(1, PROJECTORS[::-1], [TEXT_DATA, IMAGE_DATA])
        self.assertEqual(a["source_digest"], c["source_digest"])
        self.assertNotEqual(a["stem_digest"], c["stem_digest"])

    def test_missing_zero_distinct(self):
        a = h.project(1, PROJECTORS, [TEXT_DATA])
        b = h.project(1, PROJECTORS, [TEXT_DATA, (IMAGE, [0, 0])])
        self.assertEqual(a["feature_vector_q24"][:2], b["feature_vector_q24"][:2])
        self.assertNotEqual(a["feature_vector_q24"], b["feature_vector_q24"])

    def test_generation_source(self):
        a = h.project(1, PROJECTORS, [TEXT_DATA])
        with self.assertRaises(ValueError):
            h.project(2, PROJECTORS, [TEXT_DATA], expected_manifest=a["modality_manifest_digest"])
        with self.assertRaises(ValueError):
            h.project(1, PROJECTORS, [IMAGE_DATA], expected_source=a["source_digest"])
        for inputs in ([], [TEXT_DATA, TEXT_DATA], [(IMAGE, [1])], [("other", [1, 2])]):
            with self.assertRaises(ValueError):
                h.project(1, PROJECTORS, inputs)

    def test_q24_domains(self):
        v = [-Q, Q]
        raw = b"".join(x.to_bytes(8, "big", signed=True) for x in v)
        keys = h.feature_digests(v)
        self.assertEqual(len(set(keys.values())), 3)
        for k, prefix, width in (
                ("stem_feature_digest", b"hepta.inference.stem-feature-vector.v1", 4),
                ("neuron_input_digest", b"hepta.neuron.input-features.q24.v1", 8),
                ("shared_feature_digest", b"hepta.neuron.shared-encoder.feature.q24.v1", 8)):
            self.assertEqual(keys[k], hashlib.sha256(prefix + len(v).to_bytes(width, "big") + raw).hexdigest())

    def test_projection_and_rounding(self):
        self.assertEqual(h.quantize([0.5 / Q, -1.5 / Q, 2.5 / Q]), (0, -2, 2))
        self.assertEqual(h.Projector("a", 1, (1,), (0,)).evaluate([-1]), (0,))
        rng = random.Random(128)
        for _ in range(512):
            x, w = ([rng.randint(-Q, Q) for _ in range(3)] for _ in range(2))
            b = rng.randint(-Q, Q)
            ref = int(b + sum(Fraction(a * z, Q) for a, z in zip(x, w)))
            self.assertEqual(h.Projector("x", 3, w, [b]).evaluate(x), (ref,))
        with self.assertRaises(ValueError):
            h.Projector("x", 1, [h.LIMIT], [1]).evaluate([Q])

    def test_head(self):
        linear = h.Projector("c", 1, (Q, -Q, 0, Q), (0, 0, Q, 0))
        a = h.cell_head(1, DIGEST, linear, [Q], Q)
        self.assertEqual(a["action_logits_q24"], (Q, -Q))
        self.assertFalse(a["abstain"])
        self.assertTrue(h.cell_head(1, DIGEST, linear, [Q + 1], Q)["abstain"])
        with self.assertRaises(ValueError):
            h.cell_head(2, DIGEST, linear, [Q], Q, expected_head=a["head_digest"])
        with self.assertRaises(ValueError):
            h.cell_head(1, DIGEST, linear, [-1], Q)

    def test_invalid_words(self):
        for values in ([], [h.LIMIT+1], [-h.LIMIT-1], [0]*513, [True, 0], [0.0], ["0"]):
            with self.assertRaises(ValueError):
                h.feature_digests(values)
        for v in (9, -9, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                h.quantize([v])

    def test_representation(self):
        r = h.representation([Q], [Q - 1])
        self.assertNotIn("output_digest", r)
        a = h.representation([Q], [Q-1], runtime_semantic_digest=DIGEST)
        b = h.representation([Q], [Q-1], runtime_semantic_digest="0a"*32)
        self.assertNotEqual(a["output_digest"], b["output_digest"])
        for d, p in (([], []), ([0], [0, 0]), ([0]*257, [0]*257)):
            with self.assertRaises(ValueError):
                h.representation(d, p)

    def test_update_mask(self):
        self.assertNotEqual(h.mask_digest(["a", "b"]), h.mask_digest(["b", "a"]))
        for invalid in (["a", "a"], [" "], [], ["x"]*1025, ["a"*129], "mask"):
            with self.assertRaises(ValueError):
                h.mask_digest(invalid)

    def test_pipeline_versioned(self):
        args = (DIGEST,)*4
        d = h.pipeline_digest("stem", 1, 2, *args)
        self.assertNotEqual(d, h.pipeline_digest("stem", 2, 2, *args))
        self.assertNotEqual(d, h.pipeline_digest("stem", 1, 3, *args))
        self.assertNotEqual(d, h.pipeline_digest("stem", 1, 2, *args[:3], "01"*32))
        for g in (0, True, 2**64):
            with self.assertRaises(ValueError):
                h.pipeline_digest("stem", g, 2, *args)


if __name__ == "__main__":
    unittest.main()
