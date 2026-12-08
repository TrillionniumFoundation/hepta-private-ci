import copy
import json
import unittest
from unittest.mock import patch

from .public_child import ARTIFACT, REQUEST, execute
from .public_child_identity import identity, sha
from .store import canonical
from .test_public_belief import PUBLIC


def raw_request(sources, mode="fit", prior=None):
    value = dict(schema=REQUEST, operation_id="public_child_unit", mode=mode, expected_identity=identity(),
        prior_artifact=prior, sources=[dict(body_utf8=s.decode(), body_sha256=sha(s)) for s in sources])
    return (canonical(value)+"\n").encode()


def run(raw):
    return execute(raw, sha(raw))


class PublicChildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = [p.read_bytes() for p in sorted(PUBLIC.glob("source-*.json"))]

    def test_actual_body_learning_continuation_and_restore_account_all_derivation(self):
        first = run(raw_request(self.sources[:2]))
        second = run(raw_request(self.sources, "continue", first["artifact"]))
        third = run(raw_request(self.sources, "restore", second["artifact"]))
        self.assertEqual([r["artifact"]["checkpoint"]["derived"]["contexts"][0]["compatible_bijections"]
            for r in (first, second, third)], [720, 24, 24])
        self.assertEqual([r["arithmetic_function_evaluations"] for r in (first, second, third)], [16, 48, 32])
        self.assertEqual(third["artifact"], second["artifact"])
        self.assertEqual([r["source_set_changed"] for r in (first, second, third)], [True, True, False])
        self.assertEqual([len(r["actual_read_manifest"]) for r in (first, second, third)], [2, 20, 20])

    def test_private_field_rejected_before_model_or_identity_reads(self):
        value = json.loads(raw_request(self.sources[:1]))
        body = json.loads(value["sources"][0]["body_utf8"])
        body["owner_world_sha256"] = "a"*64
        raw = (canonical(body)+"\n").encode()
        value["sources"][0] = dict(body_utf8=raw.decode(), body_sha256=sha(raw))
        raw = (canonical(value)+"\n").encode()
        with patch("experiments.stateful_tool_dev1.public_child.identity", side_effect=AssertionError("must not reach fingerprint")):
            with self.assertRaises(ValueError):
                run(raw)

    def test_prior_cannot_reintroduce_a_source_absent_from_actual_current_body_set(self):
        prior = run(raw_request(self.sources[:2]))["artifact"]
        with self.assertRaisesRegex(ValueError, "complete current source admission"):
            run(raw_request(self.sources[1:], "continue", prior))
        with self.assertRaisesRegex(ValueError, "exactly the retained"):
            run(raw_request(self.sources, "restore", prior))

    def test_expected_input_source_and_prior_derived_identity_are_checked(self):
        raw = raw_request(self.sources[:2])
        with self.assertRaises(ValueError):
            execute(raw, "0"*64)
        value = json.loads(raw)
        value["expected_identity"]["runtime"]["optimize"] = 91
        with self.assertRaisesRegex(ValueError, "implementation or declared runtime"):
            run((canonical(value)+"\n").encode())
        prior = run(raw)["artifact"]
        bad = copy.deepcopy(prior)
        bad["checkpoint"]["derived"]["contexts"][0]["compatible_bijections"] = 1
        with self.assertRaisesRegex(ValueError, "derived state changed"):
            run(raw_request(self.sources[:2], "restore", bad))
        self.assertEqual(prior["schema"], ARTIFACT)

    def test_actual_current_source_digest_duplicate_and_post_operation_identity(self):
        value = json.loads(raw_request(self.sources[:1]))
        value["sources"][0]["body_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            run((canonical(value)+"\n").encode())
        with self.assertRaisesRegex(ValueError, "duplicate source copy"):
            run(raw_request([self.sources[0]]*2))
        raw = raw_request(self.sources[:1])
        actual = identity()
        changed = copy.deepcopy(actual)
        changed["project_module_sha256"]["public_belief.py"] = "0"*64
        with patch("experiments.stateful_tool_dev1.public_child.identity", side_effect=[actual, changed]):
            with self.assertRaisesRegex(ValueError, "changed during"):
                run(raw)


if __name__ == "__main__":
    unittest.main()
