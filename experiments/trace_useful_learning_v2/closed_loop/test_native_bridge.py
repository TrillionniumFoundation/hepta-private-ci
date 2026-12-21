"""Source identity and layout controls for the numerical replay bridge."""

import unittest

import native_bridge as bridge


def observation(step=0):
    return {"seed": 620190, "role": "base", "round": 0, "episode": 0, "step": step,
            "task_mask": 8, "position": 3, "recovery": 0, "action": 1, "label": 1,
            "next_position": 4, "next_recovery": 0}


class NativeBridgeTests(unittest.TestCase):
    def test_repacking_keeps_identity_and_source_binding_distinct(self):
        row = observation()
        first, first_manifest = bridge.encode_sources([({"raw_sha256": "a" * 64}, [row])])
        second, second_manifest = bridge.encode_sources([({"raw_sha256": "b" * 64}, [row])])
        self.assertEqual(first, second)
        self.assertNotEqual(first_manifest, second_manifest)
        with self.assertRaisesRegex(ValueError, "duplicate underlying source row"):
            bridge.encode_sources([({"raw_sha256": "a" * 64}, [row]),
                                   ({"raw_sha256": "b" * 64}, [row])])

    def test_recovery_observation_changes_encoded_input_not_identity(self):
        original = observation()
        changed = {**original, "recovery": 1}
        first, m1 = bridge.encode_sources([({"raw_sha256": "a" * 64}, [original])])
        second, m2 = bridge.encode_sources([({"raw_sha256": "b" * 64}, [changed])])
        self.assertEqual(first[0]["sample_id"], second[0]["sample_id"])
        self.assertNotEqual(first[0]["features_q24"], second[0]["features_q24"])
        self.assertNotEqual(m1[0]["source_row_digest"], m2[0]["source_row_digest"])
        with self.assertRaisesRegex(ValueError, "duplicate underlying source row"):
            bridge.encode_sources([({"raw_sha256": "a" * 64}, [original, changed])])

    def test_affine_native_layout_preserves_each_feature_action_score(self):
        prior = {"weights_q24": [[3, 11], [-7, 13], [19, -23], [29, 31], [37, -41], [43, 47]],
                 "generation": 2}
        rows, _ = bridge.encode_sources([({"raw_sha256": "a" * 64}, [observation()])])
        native = bridge.native_request(prior, rows)
        for feature in range(5):
            for action in range(2):
                native_score = native["prior_weights_q24"][action * 5 + feature] + native["prior_bias_q24"][action]
                self.assertEqual(native_score, prior["weights_q24"][feature][action] + prior["weights_q24"][-1][action])


if __name__ == "__main__":
    unittest.main()
