"""LM19-01 vector-shape regressions; no historical research run is replayed.

The small file/ZIP fixture uses the real frozen residual gate and exact DP helper.
It deliberately has one world/two states, so the original 177/76,984 completion
gate must still reject it. Tests inspect validation and saved per-world behavior,
never claim that this fixture qualifies a research candidate.
"""
from contextlib import redirect_stdout
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile


HERE = Path(__file__).resolve().parent
HELPERS = HERE.parents[1] / "wsp_root_exposure_20261221_0b80" / "residual_all177" / "source"
HELPER_PINS = {
    "value_core.py": "2f0127f8c9207a15047ec1a46fb6ecefcede8eab64f24c9f616bb2d701c0e82f",
    "residual_gate_core.py": "7ca98afac33fc20e39a53af476539de1221eb50927dc3a6af79976b0067da95f",
}
SPEC = importlib.util.spec_from_file_location("lm19_evaluator", HERE / "evaluate.py")
EVALUATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EVALUATOR)


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def byte_pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class EvaluationVectorShapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for name, expected in HELPER_PINS.items():
            raw = (HELPERS / name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected:
                raise AssertionError("the real frozen helper changed: " + name)

    def run_small_world(self, e6_values=("0", "0"), r3_values=("0", "0"), declared_states=2):
        with tempfile.TemporaryDirectory(prefix="lm19-shape-") as temporary:
            root = Path(temporary)
            output = root / "output"
            prefix = "000_fixture"
            old_bulk = root / "previous"
            old_case = old_bulk / prefix
            old_case.mkdir(parents=True)
            x_path = old_case / "X85.f64le.gz"
            x_path.write_bytes(gzip.compress(struct.pack("<170d", *([0.0] * 170)), mtime=0))
            masks = [[True, False, False, False, False, False] for _ in range(2)]
            law = {
                "posterior": [0.5, 0.5],
                "terminal_rewards": [[1, 0, 0, 0, 0, 0], [-1, 0, 0, 0, 0, 0]],
                "edges": [[[], [], []], [[], [], []]],
                "probability_sum_error_max": 0,
            }
            world = {
                "states": [{"tick": 0}, {"tick": 0}],
                "masks": masks,
                "raw_laws": {name: law for name in ("independent", "learned")},
            }
            world_raw = gzip.compress(json_bytes(world), mtime=0)
            world_archive = root / "worlds.zip"
            with zipfile.ZipFile(world_archive, "x") as archive:
                archive.writestr("world.json.gz", world_raw)
            parent_archive = root / "parents.zip"
            forward_raw = struct.pack("<100d", *([0.0] * 100))
            parent_actions = b"\x00\x00"
            e6 = {}
            r3 = {}
            with zipfile.ZipFile(parent_archive, "x") as archive:
                archive.writestr("forward.f64le", forward_raw)
                archive.writestr("actions.u8", parent_actions)
                for name in ("independent", "learned"):
                    raw = gzip.compress(json_bytes({"values_exact": list(e6_values)}), mtime=0)
                    entry = "e6_" + name + ".json.gz"
                    archive.writestr(entry, raw)
                    e6[name] = {"entry": entry, "pin": byte_pin(raw)}
                    raw = gzip.compress(json_bytes({"values_exact": list(r3_values)}), mtime=0)
                    path = root / ("r3_" + name + ".json.gz")
                    path.write_bytes(raw)
                    r3[name] = {"path": str(path), "pin": byte_pin(raw)}
            case = {
                "ordinal": 0, "case_id": "fixture", "states": declared_states,
                "source_group": "unit", "stratum": "unit", "cohort": "unit",
                "world_entry": "world.json.gz", "world_pin": byte_pin(world_raw),
                "e6_forward_entry": "forward.f64le", "e6_forward_pin": byte_pin(forward_raw),
                "e6_actions_entry": "actions.u8", "e6_actions_pin": byte_pin(parent_actions),
                "e6_values": e6, "r3_values": r3,
            }
            index = root / "INDEX.json"
            index.write_bytes(json_bytes({"cases": [case]}))
            flags = root / "FLAGS.u8"
            flags.write_bytes(b"\x00\x00")
            parameters = root / "PARAMETERS.f64le"
            parameters.write_bytes(struct.pack("<87d", *([0.0] * 86 + [1.0])))
            previous = root / "PREVIOUS.json"
            previous.write_bytes(json_bytes([{"path": str(x_path), **byte_pin(x_path.read_bytes())}]))
            protocol = {
                "output": str(output), "gate_core": str(HELPERS / "residual_gate_core.py"),
                "value_core": str(HELPERS / "value_core.py"),
                "parameters": {"fixture": str(parameters)}, "index": str(index),
                "flags": str(flags), "previous_outputs": str(previous),
                "previous_bulk": str(old_bulk),
                "world_archive": str(world_archive), "e6_archive": str(parent_archive),
            }
            inputs = [HERE / "evaluate.py", index, flags, parameters, previous, world_archive,
                      parent_archive, x_path, *(HELPERS / name for name in HELPER_PINS)]
            inputs.extend(Path(row["path"]) for row in r3.values())
            protocol["inputs"] = {str(path): byte_pin(path.read_bytes()) for path in inputs}
            (root / "EVALUATION_PROTOCOL.json").write_bytes(json_bytes(protocol))
            loaded = {}
            original_loader = EVALUATOR.module

            def observed_loader(path, name):
                value = original_loader(path, name)
                loaded[name] = value
                return value

            EVALUATOR.COUNTS.clear()
            with patch.object(EVALUATOR, "ROOT", root), patch.object(
                EVALUATOR, "module", observed_loader
            ), redirect_stdout(io.StringIO()):
                exit_code = EVALUATOR.main()
            result = json.loads((output / "RESULT.json").read_bytes())
            summary_path = output / prefix / "SUMMARY.json"
            summary = json.loads(summary_path.read_bytes()) if summary_path.exists() else None
            return {
                "exit_code": exit_code, "result": result, "summary": summary,
                "gate_calls": EVALUATOR.COUNTS.get("residual_forward_calls", 0),
                "backward_passes": loaded["value_core"].COUNTS.get("combined_backward_passes", 0),
            }

    def test_valid_full_vector_preserves_exact_result_and_two_argument_api(self):
        values = [F(1, 2), F(-1, 4), F(7, 6)]
        reference = [F(1, 3), F(0), F(2, 3)]
        expected = {
            "root_delta_exact": "1/6", "root_delta_display": float(F(1, 6)),
            "negative_states": 1, "positive_states": 2, "zero_states": 0,
            "minimum_display": -0.25, "negative_state_indices": [1],
        }
        self.assertEqual(EVALUATOR.compare(values, reference), expected)
        self.assertEqual(EVALUATOR.compare(values, reference, 3), expected)

    def test_complete_reference_reports_tail_regression(self):
        result = EVALUATOR.compare([F(1), F(-1)], [F(0), F(0)])
        self.assertEqual(result["root_delta_exact"], "1")
        self.assertEqual(result["negative_states"], 1)
        self.assertEqual(result["negative_state_indices"], [1])

    def test_truncated_reference_rejects_instead_of_hiding_tail_loss(self):
        with self.assertRaisesRegex(ValueError, "comparison state vector length mismatch"):
            EVALUATOR.compare([F(1), F(-1)], [F(0)])

    def test_longer_reference_is_not_silently_truncated(self):
        with self.assertRaisesRegex(ValueError, "comparison state vector length mismatch"):
            EVALUATOR.compare([F(1)], [F(0), F(0)])

    def test_short_candidate_is_not_silently_truncated(self):
        with self.assertRaisesRegex(ValueError, "comparison state vector length mismatch"):
            EVALUATOR.compare([F(1)], [F(0), F(-1)])

    def test_empty_vectors_are_rejected_as_invalid_comparison(self):
        for values, reference in (([], []), ([], [F(0)]), ([F(0)], [])):
            with self.subTest(values=values, reference=reference):
                with self.assertRaisesRegex(ValueError, "comparison state vector length mismatch"):
                    EVALUATOR.compare(values, reference)

    def test_equal_short_vectors_do_not_satisfy_actual_state_count(self):
        with self.assertRaisesRegex(ValueError, "comparison state vector length mismatch"):
            EVALUATOR.compare([F(1)], [F(0)], 2)

    def test_equal_long_vectors_do_not_satisfy_actual_state_count(self):
        with self.assertRaisesRegex(ValueError, "comparison state vector length mismatch"):
            EVALUATOR.compare([F(1), F(2)], [F(0), F(0)], 1)

    def test_declared_state_count_is_a_positive_nonboolean_integer(self):
        for count in (0, -1, True, 1.0):
            with self.subTest(count=count):
                with self.assertRaisesRegex(ValueError, "comparison state vector length mismatch"):
                    EVALUATOR.compare([F(1)], [F(0)], count)

    def test_single_state_is_a_complete_vector(self):
        result = EVALUATOR.compare([F(2, 3)], [F(1, 3)], 1)
        self.assertEqual(result["root_delta_exact"], "1/3")
        self.assertEqual((result["positive_states"], result["negative_states"], result["zero_states"]), (1, 0, 0))
        self.assertEqual(result["negative_state_indices"], [])

    def assert_reference_rejected_before_world_summary(self, observed):
        self.assertEqual(observed["exit_code"], 1)
        self.assertFalse(observed["result"]["completed"])
        self.assertEqual(observed["result"]["error"]["type"], "ValueError")
        self.assertEqual(observed["result"]["error"]["message"], "comparison state vector length mismatch")
        self.assertIsNone(observed["summary"])
        self.assertEqual(observed["gate_calls"], 2)
        self.assertEqual(observed["backward_passes"], 1)

    def test_main_rejects_short_e6_reference_after_real_gate_and_dp(self):
        self.assert_reference_rejected_before_world_summary(
            self.run_small_world(e6_values=("0",))
        )

    def test_main_rejects_short_r3_reference_after_real_gate_and_dp(self):
        self.assert_reference_rejected_before_world_summary(
            self.run_small_world(r3_values=("0",))
        )

    def test_main_rejects_case_count_that_differs_from_actual_world(self):
        observed = self.run_small_world(declared_states=1)
        self.assertEqual(observed["exit_code"], 1)
        self.assertEqual(observed["result"]["error"]["message"], "complete world state count")
        self.assertIsNone(observed["summary"])
        self.assertEqual(observed["gate_calls"], 0)
        self.assertEqual(observed["backward_passes"], 0)

    def test_valid_small_world_retains_all_states_and_original_full_run_gate(self):
        observed = self.run_small_world()
        self.assertEqual(observed["exit_code"], 1)
        self.assertFalse(observed["result"]["completed"])
        self.assertEqual(observed["result"]["error"]["message"], "complete evaluation")
        self.assertEqual(observed["gate_calls"], 2)
        self.assertEqual(observed["backward_passes"], 2)
        for law in ("independent", "learned"):
            comparisons = observed["summary"]["arms"]["fixture"]["laws"][law]["comparisons"]
            for baseline in ("e6", "r3"):
                with self.subTest(law=law, baseline=baseline):
                    row = comparisons[baseline]
                    self.assertEqual(row["root_delta_exact"], "1")
                    self.assertEqual(row["negative_states"], 1)
                    self.assertEqual(row["positive_states"], 1)
                    self.assertEqual(row["zero_states"], 0)
                    self.assertEqual(row["negative_state_indices"], [1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
