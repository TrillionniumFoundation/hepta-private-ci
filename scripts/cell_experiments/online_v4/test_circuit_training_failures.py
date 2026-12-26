"""Preserve partial work through the original local graph and append entry.

These callbacks are authored engineering controls. They do not execute neural
models, establish learning gains, or grant production training authority.
"""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .. import coding_sft
from . import circuit_bundle as circuit, circuit_router
from .circuit_contract import Budget, CellSpec, Graph, digest
from .test_circuit_bundle import training_task
from .test_circuit_bundle_online import fixture_materials, scripted_provider


class LocalGraphFailureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.out = self.root / "graph"
        self.record = training_task(1101, "train")
        self.graph = Graph("connected", ("first", "second"), ("answer",))
        self.cells = {
            name: CellSpec(name, digest(name), "b" * 64, "c" * 64, "d" * 64)
            for name in self.graph.path
        }
        self.budget = Budget(2, 24, 1, 128)
        self.calls = []

    def output(self, cell):
        return {
            "loaded_model_digest": self.cells[cell].model_digest,
            "answer": "1",
            "input_tokens": 1,
            "output_tokens": 1,
            "elapsed_seconds": 0.001,
        }

    def generate(self, cell, request):
        slot = len(self.calls)
        location = self.out / f"node-{slot}"
        self.assertEqual(json.loads((location / "REQUEST.json").read_bytes()), request)
        intent = json.loads((location / "INTENT.json").read_bytes())
        self.assertEqual(
            (intent["slot"], intent["cell_id"], intent["request_digest"]),
            (slot, cell, digest(request)),
        )
        self.calls.append((cell, deepcopy(request)))
        return self.output(cell)

    def run_graph(self, generate=None, verify=None):
        return circuit.training_graph(
            self.record,
            self.graph,
            self.cells,
            self.budget,
            generate or self.generate,
            verify or (lambda *_: {"success": True}),
            self.out,
        )

    def failure(self):
        self.assertFalse((self.out / "RESULT.json").exists())
        failure = json.loads((self.out / "FAILED.json").read_bytes())
        self.assertEqual(failure["record_digest"], digest(self.record))
        self.assertFalse(failure["cost_complete"])
        self.assertFalse(failure["automatic_retry"])
        return failure

    def test_second_failure_retains_first_output_and_unknown_attempt(self):
        error = RuntimeError("authored second Cell failure")

        def fail(cell, request):
            output = self.generate(cell, request)
            if cell == "second":
                raise error
            return output

        with self.assertRaises(RuntimeError) as caught:
            self.run_graph(generate=fail)
        self.assertIs(caught.exception, error)
        failure = self.failure()
        self.assertEqual(
            failure["progress"],
            {
                "model_calls_attempted": 2,
                "model_outputs_returned": 1,
                "model_outputs_retained": 1,
                "verifier_calls_attempted": 0,
                "verifier_results_returned": 0,
                "verifier_results_retained": 0,
            },
        )
        self.assertEqual(failure["model_outcomes_unknown"], 1)
        self.assertEqual(failure["verifier_outcomes_unknown"], 0)
        self.assertIn(
            "RuntimeError: authored second Cell failure", failure["traceback"]
        )
        self.assertEqual(
            json.loads((self.out / "node-0/OUTPUT.json").read_bytes()),
            self.output("first"),
        )
        self.assertFalse((self.out / "node-1/OUTPUT.json").exists())
        self.assertEqual(set(self.calls[0][1]), {"input", "messages"})

    def test_budget_rejection_retains_the_actual_invalid_return(self):
        def overrun(cell, request):
            output = self.generate(cell, request)
            if cell == "second":
                output["output_tokens"] = 2
            return output

        with self.assertRaisesRegex(ValueError, "actual token count"):
            self.run_graph(generate=overrun)
        failure = self.failure()
        self.assertEqual(failure["model_outcomes_unknown"], 0)
        self.assertEqual(failure["progress"]["model_outputs_retained"], 2)
        self.assertEqual(failure["progress"]["verifier_calls_attempted"], 0)
        self.assertEqual(
            json.loads((self.out / "node-1/OUTPUT.json").read_bytes())["output_tokens"],
            2,
        )

    def test_verifier_failure_retains_both_outputs_and_unknown_verification(self):
        def verify(record, answer):
            intent = json.loads((self.out / "VERIFICATION_INTENT.json").read_bytes())
            self.assertEqual(intent["record_digest"], digest(record))
            raise RuntimeError("authored verifier failure after dispatch")

        with self.assertRaisesRegex(RuntimeError, "authored verifier failure"):
            self.run_graph(verify=verify)
        failure = self.failure()
        self.assertEqual(failure["progress"]["model_outputs_retained"], 2)
        self.assertEqual(failure["progress"]["verifier_calls_attempted"], 1)
        self.assertEqual(failure["verifier_outcomes_unknown"], 1)
        self.assertFalse((self.out / "VERIFICATION.json").exists())

    def test_success_keeps_the_original_result_schema_and_final_slot_semantics(self):
        result = self.run_graph()
        expected = {
            "nodes": [
                {
                    "slot": slot,
                    "cell_id": key,
                    "request": request,
                    "output": self.output(key),
                }
                for slot, (key, request) in enumerate(self.calls)
            ],
            "success": True,
            "outcome": {"success": True},
            "cost": {
                "model_calls": 2,
                "input_tokens": 2,
                "output_tokens": 2,
                "provider_seconds": 0.002,
                "verifier_calls": 1,
            },
        }
        self.assertEqual(result, expected)
        self.assertEqual(json.loads((self.out / "RESULT.json").read_bytes()), expected)
        self.assertEqual(
            json.loads((self.out / "VERIFICATION.json").read_bytes()), {"success": True}
        )
        self.assertFalse((self.out / "FAILED.json").exists())

    def test_failed_intent_persistence_prevents_dispatch(self):
        write_new = coding_sft.write_new

        def fail_intent(path, value):
            if Path(path).name == "INTENT.json":
                raise OSError("authored intent write failure")
            return write_new(path, value)

        with patch.object(coding_sft, "write_new", side_effect=fail_intent):
            with self.assertRaisesRegex(OSError, "authored intent write failure"):
                self.run_graph()
        self.assertEqual(self.calls, [])
        self.assertEqual(self.failure()["progress"]["model_calls_attempted"], 0)

    def test_failure_archive_error_never_replaces_the_original_exception(self):
        write_new = coding_sft.write_new
        original = RuntimeError("authored original callback failure")

        def fail_archive(path, value):
            if Path(path).name == "FAILED.json":
                raise OSError("authored archive write failure")
            return write_new(path, value)

        def fail_model(cell, request):
            raise original

        with patch.object(coding_sft, "write_new", side_effect=fail_archive):
            with self.assertRaises(RuntimeError) as caught:
                self.run_graph(generate=fail_model)
        self.assertIs(caught.exception, original)
        self.assertIn(
            "authored archive write failure", original.hepta_evidence_write_error
        )

    def test_archive_failure_preserves_exception_without_add_note(self):
        class WithoutNotes(RuntimeError):
            add_note = None

        write_new = coding_sft.write_new
        original = WithoutNotes("authored callback without exception notes")

        def fail_archive(path, value):
            if Path(path).name == "FAILED.json":
                raise OSError("authored archive write failure")
            return write_new(path, value)

        def fail_model(cell, request):
            raise original

        with patch.object(coding_sft, "write_new", side_effect=fail_archive):
            with self.assertRaises(WithoutNotes) as caught:
                self.run_graph(generate=fail_model)
        self.assertIs(caught.exception, original)
        self.assertIn(
            "authored archive write failure", original.hepta_evidence_write_error
        )


class AppendFailureTests(unittest.TestCase):
    def test_failed_append_keeps_parent_state_and_refuses_automatic_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            models, graphs, budget = fixture_materials(root / "materials")
            plan = circuit_router.RouterPlan(circuit.execution_binding(), 8)
            with scripted_provider(models, root / "materials"):
                circuit.fit_bundle(
                    [training_task(1101, "train")],
                    models,
                    graphs,
                    budget,
                    root / "materials",
                    root / "first",
                    router_plan=plan,
                    router_update="append",
                )
                resume = json.loads((root / "first/RESUME.json").read_bytes())
                state = root / "first/ROUTER_STATE.json"
                original = state.read_bytes()
                arguments = dict(
                    router_plan=plan,
                    router_update="append",
                    previous_state_path=state,
                    expected_state_digest=resume["state_digest"],
                )
                generated = circuit.LocalCells.generate
                calls = []

                def fail_second(backend, cell, request):
                    calls.append(cell)
                    if len(calls) == 2:
                        raise RuntimeError("authored append Cell failure")
                    return generated(backend, cell, request)

                with patch.object(circuit.LocalCells, "generate", fail_second):
                    with self.assertRaisesRegex(
                        RuntimeError, "authored append Cell failure"
                    ):
                        circuit.fit_bundle(
                            [training_task(1102, "keep")],
                            models,
                            graphs,
                            budget,
                            root / "materials",
                            root / "second",
                            **arguments,
                        )
                    with self.assertRaisesRegex(ValueError, "output already exists"):
                        circuit.fit_bundle(
                            [training_task(1102, "keep")],
                            models,
                            graphs,
                            budget,
                            root / "materials",
                            root / "second",
                            **arguments,
                        )
                self.assertEqual(len(calls), 2)
                self.assertEqual(state.read_bytes(), original)
                failed = root / "second/batch/task-0000/connected/FAILED.json"
                self.assertEqual(
                    json.loads(failed.read_bytes())["model_outcomes_unknown"], 1
                )
                for name in ("BUNDLE.json", "ROUTER_STATE.json", "RESUME.json"):
                    self.assertFalse((root / "second" / name).exists())


if __name__ == "__main__":
    unittest.main()
