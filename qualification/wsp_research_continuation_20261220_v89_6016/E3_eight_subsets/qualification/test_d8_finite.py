"""Finite source/data/interface qualification. No target runtime, network or graph execution."""
from pathlib import Path
from fractions import Fraction
import ast
import base64
import hashlib
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "wsp_E3_B_recovered_v89"
sys.path.insert(0, str(ROOT / "source"))
import validation_worker as worker
import worker_common as common
from candidate_words import validate_candidate

CONFIG = json.loads((ROOT / "CONFIG_D8_FROZEN.json").read_bytes())
ORIGINAL = base64.b64decode(CONFIG["inputs"]["ORIGINAL_2688.f32le"]["base64"], validate=True)
CANDIDATE = base64.b64decode(CONFIG["inputs"]["CANDIDATE_2688.f32le"]["base64"], validate=True)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def validator():
    # Constructor performs only scalar initialization. No output directory is written here.
    result = worker.Validator(CONFIG, ROOT / "qualification_unused_output", ROOT / "qualification_unused_work")
    result.input_raw = {name: base64.b64decode(item["base64"], validate=True)
                        for name, item in CONFIG["inputs"].items()}
    return result


class RecordedFiles:
    """In-memory normal-path interface fixture; never a model/artifact substitute."""
    def __init__(self):
        self.objects = {}
        self.events = []
    def json(self, name, value):
        self.objects[name] = value
    def append(self, name, value, **kwargs):
        self.events.append((name, value))


class TestD8Finite(unittest.TestCase):
    def test_01_frozen_closure_and_AST(self):
        freeze = json.loads((ROOT / "SOURCE_FREEZE.json").read_bytes())
        for item in freeze["files"]:
            path = ROOT / item["path"]
            self.assertEqual(pin(path.read_bytes()), {k: item[k] for k in ("bytes", "sha256")})
            if path.suffix == ".py": ast.parse(path.read_bytes(), filename=str(path))
        tree = ast.parse((ROOT / "CLOUD_PROGRAM_D8.py").read_bytes())
        self.assertEqual(ast.literal_eval(tree.body[0].value), CONFIG)
        self.assertEqual(ast.literal_eval(tree.body[1].value),
            {name: (ROOT / "source" / name).read_text() for name in CONFIG["worker_sources"]})

    def test_02_inputs_exact_B_and_no_new_payload(self):
        old = json.loads((BASE / "CONFIG_B_ACTUAL_BOUND_RECOVERED.json").read_bytes())
        self.assertEqual(CONFIG["inputs"], old["inputs"])
        self.assertEqual(CONFIG["public_objects"], old["public_objects"])
        self.assertEqual(CONFIG["dependency_versions"], old["dependency_versions"])
        for name, item in CONFIG["inputs"].items():
            self.assertEqual(pin(base64.b64decode(item["base64"], validate=True)),
                             {k: item[k] for k in ("bytes", "sha256")})
        self.assertEqual(CONFIG["protocol"]["requested_resource_contract_sha256"],
                         old["protocol"]["requested_resource_contract_sha256"])

    def test_03_actual_preflight_and_exact_original_binding(self):
        item = validator()
        item.candidate_preflight()
        self.assertEqual(item.candidate, CANDIDATE)
        self.assertEqual(item.budget["candidate_sha256"], worker.FULL_CANDIDATE_SHA)
        self.assertEqual(item.budget["numerical_changes"], 2688)
        self.assertEqual(item.binding["program_sha256"], worker.PROGRAM_SHA)
        self.assertIsNone(item.model)
        self.assertIsNone(item.torch)
        self.assertEqual(item.model_load_started, 0)

    def test_04_all_actual_masks_are_whole_original_or_candidate_slices(self):
        item = validator(); item.candidate_preflight()
        seen = []
        for mask in worker.MASKS:
            item.select_arm(mask)
            expected = b"".join((CANDIDATE if mask[i] == "1" else ORIGINAL)[i*3584:(i+1)*3584]
                                for i in range(3))
            self.assertEqual(item.arm_candidate, expected)
            self.assertEqual(item.arm_budget["word_changes"], 896 * mask.count("1"))
            self.assertEqual(item.arm_budget["numerical_changes"], 896 * mask.count("1"))
            self.assertTrue(item.arm_records[mask]["full_candidate_unchanged"])
            seen.append(item.arm_candidate)
            # This is solely fixture bookkeeping, never a statement of actual GPU restoration.
            item.restore_complete = True; item.completed_masks.append(mask)
        self.assertEqual(seen[0], ORIGINAL)
        self.assertEqual(seen[7], CANDIDATE)
        self.assertEqual(len(set(seen)), 8)
        self.assertEqual(item.candidate, CANDIDATE)

    def test_05_exact_norm_partitions_and_subset_admission(self):
        full = validate_candidate(ORIGINAL, CANDIDATE, common.ORIGINAL_SUPPORT_SHA)
        subtotal = [int(row["sum_squared_units"]) for row in full["per_slice"]]
        self.assertEqual(sum(subtotal), int(full["sum_squared_units"]))
        for mask in worker.MASKS:
            raw = b"".join((CANDIDATE if bit == "1" else ORIGINAL)[i*3584:(i+1)*3584]
                           for i, bit in enumerate(mask))
            budget = validate_candidate(ORIGINAL, raw, common.ORIGINAL_SUPPORT_SHA)
            self.assertEqual(int(budget["sum_squared_units"]),
                             sum(subtotal[i] for i, bit in enumerate(mask) if bit == "1"))
            self.assertLessEqual(int(budget["sum_squared_units"]), int(full["sum_squared_units"]))
            self.assertTrue(budget["admitted"])

    def test_06_independent_schedule_arithmetic(self):
        rows = 114; batches = len(range(0, rows, 32)); masks = len(worker.MASKS)
        conditions = masks * len(common.FORMATS) + 1
        sequences = conditions * rows
        ppl = masks * 24
        expected = {"forwards": conditions*batches*8+ppl, "rows": sequences*8+ppl,
            "input_slots": sequences*(32+7)+ppl*512,
            "mask_slots": sequences*sum(range(32,40)), "hashes": 1+2*masks+1}
        self.assertEqual(expected, common.BOUNDS["D"])
        self.assertEqual(expected, CONFIG["protocol"]["target_bounds"])
        b = CONFIG["protocol"]["operation_budget"]
        self.assertEqual(b["generation_batches"], 132)
        self.assertEqual(b["generation_rows"], 3762)
        self.assertEqual(b["tokenizer_call_sites"], 133)
        self.assertEqual(b["whole_parameter_hash_raw_bytes_if_complete"], 35570359296)
        self.assertEqual(b["support_host_read_bytes_if_complete"], 365568)

    def test_07_artifacts_and_finite_shard_boundaries(self):
        artifacts = CONFIG["artifacts"]
        self.assertEqual(len(artifacts), 32); self.assertEqual(len(set(artifacts)), 32)
        counts = [sum(row // 512 == shard for row in range(3762)) for shard in range(8)]
        self.assertEqual(counts, [512]*7 + [178])
        self.assertEqual(set(f"GENERATIONS_{i}.jsonl" for i in range(8)),
                         {x for x in artifacts if x.startswith("GENERATIONS_")})
        self.assertIn("MODEL_IDENTITIES.jsonl", artifacts)
        self.assertIn("RESTORATIONS.jsonl", artifacts)
        self.assertNotIn("TEACHER.jsonl", artifacts)
        self.assertLess(18*131072, 4*1024**2)
        self.assertGreater(512*12264, 4*1024**2)
        self.assertTrue(CONFIG["protocol"]["bounds"]["generation_shard_all_row_maxima_do_not_statically_fit_4MiB"])

    def test_08_actual_factorial_method_on_declared_synthetic_observations(self):
        item = validator()
        item.completed_masks = list(worker.MASKS)
        item.generation_rows = 3762
        item.generate_calls = item.generate_calls_returned = item.batch_decode_calls = 132
        item.ppl_calls = 192; item.tokenizer_calls = 133; item.full_hash_returned = 18
        for mask in worker.MASKS:
            g, u, d = map(int, mask)
            for template in common.FORMATS:
                item.generations[mask+"/"+template] = [{"row": i, "input": "fixture", "answers": ["fixture"],
                    "prompt": template, "input_ids": [1,2], "attention_mask": [1,1],
                    "correct": bool(g or u or d), "strict_firstline_exact": bool(g and u),
                    "strict_fullgeneration_exact": bool(g and u and d)} for i in range(114)]
            loss = 1 + g/4 + u/8 + d/16 + g*u/32 + g*u*d/64
            item.ppl_results[mask] = {"losses": [loss]*24, "perplexity": 2 + g/2 + u/4 + d/8}
        item.compute_factorial_diagnostics()
        expected_primary = {"001": 114, "010": 114, "011": -114,
                            "100": 114, "101": -114, "110": -114, "111": 114}
        for template in common.FORMATS:
            output = item.factorial["counts"][template]
            self.assertEqual(output["correct"]["mobius_coefficients"], expected_primary)
            self.assertEqual(output["strict_firstline_exact"]["mobius_coefficients"],
                {mask: 114 if mask == "110" else 0 for mask in worker.MASKS[1:]})
            self.assertEqual(output["strict_fullgeneration_exact"]["mobius_coefficients"],
                {mask: 114 if mask == "111" else 0 for mask in worker.MASKS[1:]})
        saved = item.factorial["saved_loss_and_PPL"]["mean_of_saved_window_losses"]["mobius_coefficients"]
        expected = {"001": Fraction(1,16), "010": Fraction(1,8), "011": Fraction(0),
            "100": Fraction(1,4), "101": Fraction(0), "110": Fraction(1,32), "111": Fraction(1,64)}
        for mask, value in expected.items():
            self.assertEqual(Fraction(int(saved[mask]["numerator"]), int(saved[mask]["denominator"])), value)
        self.assertIsNone(item.model)

    def test_09_actual_final_restore_checker_order_on_normal_fixture(self):
        item = validator()
        fields = {"input": "fixture", "answers": ["x"], "prompt": "fixture", "input_ids": [1],
            "attention_mask": [1], "generated_suffix_ids": [2], "decoded_raw": "x", "normalized": "x",
            "full_normalized": "x", "correct": True, "strict_firstline_exact": True,
            "strict_fullgeneration_exact": True}
        rows = [{"row": i, **fields} for i in range(114)]
        item.generations["000/train"] = rows
        item.restore_complete = True; item.limits.restoring = False
        item.before_identity = {"fixture": "identity"}
        events = []
        def evaluate(condition, template):
            self.assertFalse(item.limits.restoring)
            events.append(("evaluate", condition, template)); return [dict(x) for x in rows]
        def parameters(name):
            self.assertTrue(item.limits.restoring)
            events.append(("parameters", name)); return {"fixture": "identity"}
        def support():
            events.append(("support",)); return ORIGINAL
        item.evaluate = evaluate; item.parameters = parameters; item.current_support_bytes = support
        item.phase = lambda name, check=True: events.append(("phase", name, check))
        item.verify_restored_generations()
        self.assertEqual(events, [("evaluate", "restored", "train"),
            ("phase", "final_full_parameter_identity", False), ("parameters", "MODEL_FINAL.json"), ("support",)])
        self.assertEqual(item.restoration["regenerated_rows"], 114)

    def test_10_actual_execute_normal_order_with_no_model_interface_fixture(self):
        item = validator(); item.files = RecordedFiles()
        events = []
        original_preflight = item.candidate_preflight
        def preflight():
            events.append(("preflight",)); original_preflight()
        item.candidate_preflight = preflight
        item.prepare = lambda: events.append(("prepare",))
        item.load = lambda: events.append(("load_interface_fixture_no_model",))
        item.prepare_measurement_inputs = lambda: events.append(("inputs_interface_fixture",))
        def apply():
            events.append(("assign_interface_fixture", item.current_mask))
            item.edit_attempted = item.edit_complete = True
        def restore():
            events.append(("restore_interface_fixture", item.current_mask))
            item.restore_attempted = item.restore_complete = True
            item.restoration.update({"attempted": True, "completed": True})
        item.apply_candidate = apply; item.restore = restore
        item.evaluate = lambda mask, template: events.append(("generation_interface_fixture", mask, template))
        item.perplexity = lambda mask: events.append(("PPL_interface_fixture", mask))
        item.verify_restored_generations = lambda: events.append(("final_restore_interface_fixture",))
        item.compute_factorial_diagnostics = lambda: events.append(("factorial_interface_fixture",))
        item.close_runtime = lambda: events.append(("close_interface_fixture",))
        item.cost_record = lambda additional=None: {"operations": additional or {}}
        self.assertEqual(item.execute(), 0)
        expected = [("preflight",), ("prepare",), ("load_interface_fixture_no_model",), ("inputs_interface_fixture",)]
        for mask in worker.MASKS:
            expected += [("assign_interface_fixture", mask)]
            expected += [("generation_interface_fixture", mask, template) for template in common.FORMATS]
            expected += [("PPL_interface_fixture", mask), ("restore_interface_fixture", mask)]
        expected += [("final_restore_interface_fixture",), ("factorial_interface_fixture",), ("close_interface_fixture",)]
        self.assertEqual(events, expected)
        self.assertEqual(item.completed_masks, list(worker.MASKS))
        self.assertEqual([row[1]["mask"] for row in item.files.events if row[1]["event"] == "ARM_RESTORATION"], list(worker.MASKS))
        self.assertIsNone(item.model)
        self.assertIsNone(item.torch)

    def test_11_no_teacher_or_training_entry_and_no_hidden_model_import(self):
        self.assertFalse(hasattr(worker.Validator, "teacher_loss"))
        tree = ast.parse((ROOT / "source/validation_worker.py").read_bytes())
        attrs = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        self.assertTrue(attrs.isdisjoint({"backward", "optimizer", "optim", "solve", "lstsq", "step"}))
        self.assertNotIn("torch", sys.modules)
        self.assertNotIn("numpy", sys.modules)
        self.assertNotIn("transformers", sys.modules)

    def test_12_scope_chronology_and_zero_extra_research_calls(self):
        p = CONFIG["protocol"]
        self.assertTrue(p["chronology"]["this_protocol_declared_after_original_B_quality_was_observed"])
        self.assertTrue(p["chronology"]["declared_before_any_D8_target_calls"])
        self.assertEqual(p["arms"]["fixed_order"], list(worker.MASKS))
        self.assertTrue(p["arms"]["no_new_acceptance_gate_or_candidate_selection"])
        self.assertEqual(p["operation_budget"]["teacher_root_forwards"], 0)
        self.assertEqual(p["operation_budget"]["new_editor_calls"], 0)
        self.assertEqual(p["operation_budget"]["candidate_program_executions"], 0)
        self.assertEqual(p["bounds"]["provider_cloud_wall_seconds"], 600)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestD8Finite)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps({"schema": "wsp-D8-finite-qualification-result-v1", "tests": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors), "passed": result.wasSuccessful(),
        "new_target_editor_DAG_calls": 0, "target_runtime_imported": "torch" in sys.modules,
        "scope": "Pure source/data tests and normal-path in-memory interface fixtures. No Qwen, GPU, target correctness or service atomicity qualification."}))
    raise SystemExit(0 if result.wasSuccessful() else 2)
