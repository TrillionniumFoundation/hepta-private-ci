"""Retained predictions obey each frozen Cell's caps inside a wider graph budget.

These controls use the existing pinned model files and scripted provider. They
exercise the real fitted-router/readback path without a neural forward or any
claim of new task quality. Mutations rebuild the aggregate prediction so a
hash/cost inconsistency cannot substitute for the missing per-Cell check.
"""

from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from .. import chat_protocol
from . import circuit_bundle as circuit
from .test_circuit_bundle import training_task
from .test_circuit_bundle_online import fixture_materials, scripted_provider


class CircuitCellLimitTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.materials = self.root / "materials"
        self.models, _, budget = fixture_materials(self.materials)
        self.budget = replace(budget, max_output_tokens_per_call=4)
        self.serial = 0

    def prediction(self, *, input_cap=24, output_cap=1, prompt="train", edges=()):
        self.serial += 1
        models = deepcopy(self.models)
        for model in models.values():
            model["runtime"].update(
                max_input_tokens=input_cap, max_new_tokens=output_cap
            )
        graph = circuit.Graph("selected", ("source", "reader"), edges)
        record = training_task(4000 + self.serial, prompt)
        with scripted_provider(models, self.materials) as provider:
            frozen = circuit.fit_bundle(
                [record],
                models,
                [graph],
                self.budget,
                self.materials,
                self.root / f"router-{self.serial}",
            )
            with closing(circuit.load_predictor(frozen, self.materials)) as model:
                prediction = model.predict(record)
        return frozen, prediction, record, provider

    @staticmethod
    def repack(frozen, prediction):
        trace = prediction["circuit_trace"]
        return circuit._prediction(
            circuit.digest(frozen),
            trace["route"],
            circuit._graph(trace["graph"]),
            trace["nodes"],
            prediction["elapsed_seconds"],
        )

    def test_exact_cell_caps_accept_without_more_provider_calls(self):
        frozen, prediction, record, provider = self.prediction(
            input_cap=5, edges=("answer",)
        )
        self.assertEqual(
            [
                row["output"]["input_tokens"]
                for row in prediction["circuit_trace"]["nodes"]
            ],
            [1, 5],
        )
        calls = deepcopy(provider.calls)
        circuit.check_prediction(frozen, prediction, record, provider.tokenizer)
        self.assertEqual(provider.calls, calls)

    def test_each_slot_rejects_input_beyond_its_cell_cap(self):
        for prompt, edges, maximum, slot in (
            ("train keep", (), 1, 0),
            ("train", ("answer",), 4, 1),
        ):
            with self.subTest(slot=slot):
                frozen, prediction, record, provider = self.prediction(
                    input_cap=maximum, prompt=prompt, edges=edges
                )
                observed = prediction["circuit_trace"]["nodes"][slot]["output"]
                self.assertGreater(observed["input_tokens"], maximum)
                self.assertLessEqual(
                    observed["input_tokens"], self.budget.max_input_tokens_per_call
                )
                with self.assertRaisesRegex(
                    ValueError, "retained Cell input token cap"
                ):
                    circuit.check_prediction(
                        frozen, prediction, record, provider.tokenizer
                    )

    def test_each_slot_rejects_repacked_output_beyond_its_cell_cap(self):
        frozen, prediction, record, provider = self.prediction()
        for slot in (0, 1):
            raw = deepcopy(prediction)
            output = raw["circuit_trace"]["nodes"][slot]["output"]
            output["output_ids"] *= 2
            output["output_tokens"] = len(output["output_ids"])
            output["answer"] = provider.tokenizer.decode(
                output["output_ids"], skip_special_tokens=True
            )
            output.update(
                chat_protocol.generation_termination(
                    output["output_ids"],
                    output["eos_token_id"],
                    output["max_new_tokens"],
                )
            )
            raw = self.repack(frozen, raw)
            with (
                self.subTest(slot=slot),
                self.assertRaisesRegex(ValueError, "retained Cell output token cap"),
            ):
                circuit.check_prediction(frozen, raw, record, provider.tokenizer)

    def test_declared_generation_cap_is_an_exact_integer(self):
        frozen, prediction, record, provider = self.prediction()
        for slot in (0, 1):
            for value in (True, 1.0):
                raw = deepcopy(prediction)
                raw["circuit_trace"]["nodes"][slot]["output"]["max_new_tokens"] = value
                raw = self.repack(frozen, raw)
                with (
                    self.subTest(slot=slot, value=value),
                    self.assertRaisesRegex(
                        ValueError, "retained encoded generation differs"
                    ),
                ):
                    circuit.check_prediction(frozen, raw, record, provider.tokenizer)

    def test_existing_empty_and_eos_termination_semantics_remain(self):
        frozen, prediction, record, provider = self.prediction(output_cap=4)
        token = provider.tokenizer.vocab["1"]
        eos = provider.tokenizer.eos_token_id
        for ids in ([], [eos], [token, eos], [token] * 4):
            raw = deepcopy(prediction)
            output = raw["circuit_trace"]["nodes"][1]["output"]
            output["output_ids"] = ids
            output["output_tokens"] = len(ids)
            output["answer"] = provider.tokenizer.decode(ids, skip_special_tokens=True)
            output.update(chat_protocol.generation_termination(ids, eos, 4))
            raw = self.repack(frozen, raw)
            with self.subTest(output_ids=ids):
                circuit.check_prediction(frozen, raw, record, provider.tokenizer)


if __name__ == "__main__":
    unittest.main()
