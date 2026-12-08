"""Input isolation using the old actual receipts; zero new environment calls."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock

from . import boundary_io as io, owner_admission as owner, public_exposure as public
from .store import canonical


ORIGINAL = io.QUALIFICATION / "execution-v1"


def original_source(worker=1, offset=0):
    plan = json.loads((ORIGINAL / "PLAN.json").read_bytes())
    attempt = json.loads((ORIGINAL / f"worker-{worker}/CALL-{offset}-ATTEMPT.json").read_bytes())
    response = json.loads((ORIGINAL / f"worker-{worker}/CALL-{offset}-RESPONSE.json").read_bytes())["tool_response"]
    request = json.loads(attempt["request_utf8"])
    context = dict(deployment_id="public_fixture", revision="rev_a", context_id="a"*64,
        tokens=plan["public_info"]["tokens"], profile=public.PROFILE)
    return owner.eligible(request, response, context, "b"*64, "c"*64, "d"*64), request, response


class PublicExposureTests(unittest.TestCase):
    def test_private_field_injection_rejected_at_every_boundary(self):
        source, _, _ = original_source()
        for path, field in (((), "original_plan"), (("context",), "environment_commitment"),
                (("request",), "raw_sha256"), (("observation",), "receipt"),
                (("observation", "outcome"), "after_world_sha256")):
            contaminated = copy.deepcopy(source)
            target = contaminated
            for key in path:
                target = target[key]
            target[field] = "private_oracle"
            with self.assertRaises(ValueError):
                public.parse((canonical(contaminated)+"\n").encode())

    def test_private_hash_and_mapping_changes_cannot_enter_projection(self):
        source, request, response = original_source()
        private_alternative = copy.deepcopy(response)
        private_alternative["current_world_sha256"] = "f"*64
        private_alternative["prior_receipt_sha256"] = "e"*64
        private_alternative["receipt"].update(before_world_sha256="1"*64, after_world_sha256="2"*64,
            environment_commitment="3"*64, private_mapping={"k0": "square"}, future_plan="unseen future labels")
        request["environment_commitment"] = "4"*64
        projected = owner.eligible(request, private_alternative, source["context"], source["world_id"], source["episode_id"], source["source_id"])
        self.assertEqual(projected, source)

    def test_noncanonical_bytes_and_typed_probe_substitutions_are_rejected(self):
        source, _, _ = original_source()
        encoded = (canonical(source)+"\n").encode()
        with self.assertRaises(ValueError):
            public.parse(encoded.replace(b'{', b'{"schema":"duplicate",', 1))
        for field, value in (("input", True), ("staged_value", 12.0)):
            modified = copy.deepcopy(source)
            modified["observation"]["outcome"][field] = value
            with self.assertRaises(ValueError):
                public.validate(modified)

    def test_missing_response_remains_unknown_without_a_value(self):
        source, _, _ = original_source()
        source["observation"] = dict(resolution="unresolved", outcome=dict(status="UNKNOWN", reason="missing_response"))
        self.assertEqual(public.parse((canonical(source)+"\n").encode()), source)
        source["observation"]["outcome"]["staged_value"] = 12
        with self.assertRaises(ValueError):
            public.validate(source)

    def test_actual_wrong_revision_rejection_is_not_a_foreign_value(self):
        source, _, _ = original_source(3, 5)
        self.assertEqual(source["observation"]["outcome"], dict(status="REJECTED", reason="environment_identity_mismatch"))
        source["observation"]["outcome"] = dict(status="OBSERVED", value=26, version=1, staged_value=None, staged_base=None)
        with self.assertRaisesRegex(ValueError, "cross the declared context"):
            public.validate(source)

    def test_changed_original_index_stops_before_allocating_or_exporting(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "READONLY-INDEX.json").write_text("{}")
            output = root / "not-created"
            with mock.patch.object(owner.secrets, "token_hex", side_effect=AssertionError("must not allocate")):
                with self.assertRaisesRegex(ValueError, "published original fixture"):
                    owner.export_frozen_fixture(root, output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PublicExposureTests))
    receipt = dict(schema="hepta.policy-eligible-tool-admission-units.v1", successful=result.wasSuccessful(),
        tests_run=result.testsRun, failures=[(str(test), text) for test, text in result.failures],
        errors=[(str(test), text) for test, text in result.errors], source_identity=io.identity(),
        original_receipts_reused=True, extra_tool_api_calls=0, extra_worker_processes=0, independent_science_n=0,
        cpu_ns=time.process_time_ns()-cpu, wall_ns=time.perf_counter_ns()-wall)
    with Path(sys.argv[1]).open("x") as stream:
        stream.write(canonical(receipt)+"\n")
    sys.exit(0 if result.wasSuccessful() else 1)
