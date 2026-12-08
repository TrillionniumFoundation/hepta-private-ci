"""Public ABI checks; all environment bodies are old originals, no dispatch."""

from copy import deepcopy
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from .common import canonical, sha
from .public_process import copy_public, profile, validate_copy
from .stage_child import REQUEST, execute
from .stage_identity import SCHEMA, identity
from .test_stage_belief import ROOT, original, raw


def payload(mode="migrate", prior=None, count=9, window_count=1):
    records, windows, _ = original()
    if prior is None:
        with tarfile.open(ROOT / "execution-v1-full.tar.gz", "r:gz") as archive:
            encoded = archive.extractfile("artifacts/ARTIFACT-09.json").read()
        if sha(encoded) != "1a8f51349d7171ba23ef486eee302dadb4e74734c5505de6a83a549c21c05361":
            raise ValueError("actual nine-source prior changed")
        prior = json.loads(encoded)
    return dict(schema=REQUEST, operation_id="stage_child_abi_test", mode=mode, expected_identity=identity(),
        prior_artifact=prior, prior_artifact_sha256=sha(raw(prior)),
        sources=[dict(body_utf8=r.decode("ascii"), body_sha256=sha(r)) for r in records[:count]],
        stage_windows=windows[:window_count])


def run(value):
    encoded = raw(value)
    return execute(encoded, sha(encoded))


class StageChildTests(unittest.TestCase):
    def test_actual_nine_to_fourteen_full_artifact_chain_and_cost(self):
        initial = payload()
        first = run(initial)
        second = run(payload("continue", first["artifact"], 14, 2))
        request = payload("restore", second["artifact"], 14, 2)
        request["stage_windows"] = second["artifact"]["checkpoint"]["stage_windows"]
        third = run(request)
        self.assertEqual(third["artifact"], second["artifact"])
        self.assertEqual(third["artifact_sha256"], second["artifact_sha256"])
        self.assertEqual([v["arithmetic_function_evaluations"] for v in (first, second, third)], [104, 152, 80])
        self.assertEqual([v["checkpoint_recomputations"] for v in (first, second, third)], [2, 2, 1])
        for value, counts in zip((first, second, third), ((9, 1, 5), (14, 2, 6), (14, 2, 6)), strict=True):
            state = value["artifact"]["checkpoint"]
            self.assertEqual((len(state["sources"]), len(state["stage_windows"]), state["derived"]["functional_facts"]), counts)
            self.assertEqual(state["derived"]["contexts"][0]["compatible_bijections"], 24)
            self.assertEqual(value["actual_source_read_manifest"], [dict(source_id=json.loads(e["body_utf8"])["source_id"],
                body_sha256=e["body_sha256"], bytes=len(e["body_utf8"])) for e in (initial["sources"] if counts[0] == 9 else request["sources"])])
        self.assertEqual((third["native_authority"], third["qualified_risk"], third["adoption_status"]), (False, None, "NO_ADOPTION"))

    def test_explicit_prior_epoch_and_whole_artifact_pin_cannot_be_bypassed(self):
        cases = []
        value = payload(); value["prior_artifact_sha256"] = "0"*64; cases.append(value)
        value = payload(); value["mode"] = "continue"; cases.append(value)
        value = payload(); value["prior_artifact"]["checkpoint"]["derived"]["functional_facts"] = 99
        value["prior_artifact_sha256"] = sha(raw(value["prior_artifact"])); cases.append(value)
        value = payload(); value["prior_artifact"]["identity"]["scope"] = "caller native authority"
        value["prior_artifact_sha256"] = sha(raw(value["prior_artifact"])); cases.append(value)
        first = run(payload())
        cases.append(payload("migrate", first["artifact"]))
        for value in cases:
            with self.subTest(mode=value["mode"]), self.assertRaises(ValueError):
                run(value)

    def test_complete_public_source_sets_and_strict_request_ingress(self):
        first = run(payload())
        cases = []
        value = payload("restore", first["artifact"]); value["sources"] = value["sources"][:-1]; cases.append(value)
        value = payload("restore", first["artifact"]); value["stage_windows"] = []; cases.append(value)
        value = payload(); value["private_mapping"] = "forbidden"; cases.append(value)
        value = payload(); value["sources"][0]["body_sha256"] = "0"*64; cases.append(value)
        value = payload(); value["expected_identity"]["runtime"]["unicode_version"] = "changed"; cases.append(value)
        for value in cases:
            with self.subTest(mode=value["mode"]), self.assertRaises(ValueError):
                run(value)
        encoded = raw(payload())
        with self.assertRaises(ValueError):
            execute(encoded, "0"*64)
        with self.assertRaises(ValueError):
            execute(encoded+b"\n", sha(encoded+b"\n"))

    def test_only_registered_ten_or_legacy_seven_file_copy_is_allowed(self):
        with tempfile.TemporaryDirectory(prefix="hepta-stage-copy-", dir="/tmp") as name:
            root = Path(name)
            new = copy_public(root / "stage", SCHEMA)
            old = copy_public(root / "legacy")
            self.assertEqual((len(validate_copy(root / "stage", new)), len(validate_copy(root / "legacy", old))), (10, 7))
            (root / "stage/experiments/stateful_tool_loop_v2/private_owner.py").write_text("private = True\n")
            with self.assertRaises(ValueError):
                validate_copy(root / "stage", new)
            with self.assertRaises(ValueError):
                validate_copy(root / "legacy", new)
        with self.assertRaises(ValueError):
            profile("caller-selected-entrypoint")

    def test_identity_change_during_derivation_cannot_publish_artifact(self):
        value = payload()
        before = value["expected_identity"]
        after = deepcopy(before)
        after["project_module_sha256"]["stage_belief.py"] = "0"*64
        with patch("experiments.stateful_tool_loop_v2.stage_child.identity", side_effect=[before, after]):
            with self.assertRaisesRegex(ValueError, "changed while processing"):
                run(value)


if __name__ == "__main__":
    unittest.main()
