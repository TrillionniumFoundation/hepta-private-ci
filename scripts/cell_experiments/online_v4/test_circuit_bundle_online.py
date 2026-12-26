"""Exercise the existing bundle entry and Predictor with an explicit scripted provider.

The immutable tiny-model files are retained originals. New records, answers and
provider timings in these controls are authored engineering fixtures, not neural
forwards, historical score replay, user examples or scientific qualification.
"""

from contextlib import closing, contextmanager
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

import numpy as np

from .. import chat_protocol, coding_sft, data
from . import circuit_bundle as circuit, circuit_bundle_online, circuit_router
from .test_circuit_bundle import training_task


ARCHIVE = (
    "qualification/paired-consumer-circuit-20261123/CONSUMER_CIRCUIT_ORIGINALS.zip"
)
ARCHIVE_SHA256 = "08640f268030dbb74b97cc63f1631e510848c99b8522231314b1f2a9b5c83099"
SCOPE = "scripted_control_no_neural_forward"


def fixture_materials(root):
    """Copy only pinned original model bytes; never rewrite archived records."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    archive_path = Path(__file__).resolve().parents[3] / ARCHIVE
    if hashlib.sha256(archive_path.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("retained model fixture archive changed")
    prefix = "original/materials/"
    with zipfile.ZipFile(archive_path) as archive:
        original = json.loads(archive.read(prefix + "after-router/BUNDLE.json"))
        for name in archive.namelist():
            if not name.startswith(prefix) or name.endswith("/"):
                continue
            relative = Path(name.removeprefix(prefix))
            if relative.parts[0] not in ("base", "source", "reader"):
                continue
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("fixture material escapes its root")
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))
    models = original["models"]
    for model in models.values():
        coding_sft.verify_model(model, root)
    return (
        models,
        [circuit._graph(row) for row in original["router"]["graphs"]],
        circuit.Budget(**original["budget"]),
    )


class FixtureTokenizer:
    """The pinned fixture's WordLevel/Whitespace vocabulary, for scripted checks."""

    def __init__(self, root):
        value = json.loads((Path(root) / "base/tokenizer.json").read_bytes())
        if value["model"]["type"] != "WordLevel" or value["pre_tokenizer"] != {
            "type": "Whitespace"
        }:
            raise ValueError("unsupported scripted tokenizer fixture")
        self.vocab = value["model"]["vocab"]
        self.words = {value: key for key, value in self.vocab.items()}
        self.eos_token_id = self.vocab["[EOS]"]

    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
        if tokenize or not add_generation_prompt:
            raise ValueError("unsupported scripted template request")
        return " ".join(message["content"] for message in messages)

    def encode(self, text, *, add_special_tokens):
        if add_special_tokens:
            raise ValueError("unexpected scripted special tokens")
        return [
            self.vocab.get(word, self.vocab["[UNK]"])
            for word in re.findall(r"\w+|[^\w\s]+", text)
        ]

    def decode(self, ids, *, skip_special_tokens):
        if not skip_special_tokens:
            raise ValueError("unexpected scripted decode mode")
        return " ".join(self.words[index] for index in ids if index not in (0, 1, 2))


class ScriptedProvider:
    def __init__(self, models, materials):
        self.models, self.materials = models, materials
        self.tokenizer = FixtureTokenizer(materials)
        self.calls, self.loads = [], []

    def load(self, model, materials):
        coding_sft.verify_model(model, materials)
        cell = next(key for key, value in self.models.items() if value == model)
        self.loads.append(cell)
        owner = self

        class Predictor:
            tokenizer = owner.tokenizer

            def predict(self, record, *, retain_encoding):
                if not retain_encoding:
                    raise ValueError("scripted control requires retained encoding")
                started = time.perf_counter()
                request = record["task"]
                prompt = request["input"]
                relayed = request["messages"][-1]["role"] == "tool"
                answer = (
                    "1"
                    if cell == "source"
                    or (prompt == "train" and relayed)
                    or (prompt == "keep" and not relayed)
                    else "0"
                )
                rendered = coding_sft.prompt_text(
                    prompt, self.tokenizer, chat_protocol.NATIVE, request["messages"]
                )
                inputs = self.tokenizer.encode(rendered, add_special_tokens=False)
                outputs = self.tokenizer.encode(answer, add_special_tokens=False)
                owner.calls.append(
                    {"cell": cell, "request": deepcopy(request), "scope": SCOPE}
                )
                return {
                    "answer": answer,
                    "loaded_model_digest": data.digest(model),
                    "input_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                    "rendered_input": rendered,
                    "rendered_input_sha256": hashlib.sha256(
                        rendered.encode()
                    ).hexdigest(),
                    "input_ids": inputs,
                    "input_ids_sha256": data.digest(inputs),
                    "output_ids": outputs,
                    "eos_token_id": self.tokenizer.eos_token_id,
                    "message_protocol": chat_protocol.NATIVE,
                    "input_tokens": len(inputs),
                    "output_tokens": len(outputs),
                    "elapsed_seconds": time.perf_counter() - started,
                    "time_scope": "scripted engineering callback; no model generation",
                    "pid": os.getpid(),
                    "external_effect_executed": False,
                    "evidence_scope": SCOPE,
                    **chat_protocol.generation_termination(
                        outputs,
                        self.tokenizer.eos_token_id,
                        model["runtime"]["max_new_tokens"],
                    ),
                }

            def close(self):
                pass

        return Predictor()


@contextmanager
def scripted_provider(models, materials):
    provider = ScriptedProvider(models, materials)
    with patch.object(coding_sft, "load_predictor", side_effect=provider.load):
        yield provider


class IncrementalBundleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.materials = self.root / "materials"
        self.models, self.graphs, self.budget = fixture_materials(self.materials)
        self.plan = circuit_router.RouterPlan(
            circuit.execution_binding(), 8, 0.375, 0.125, 0.25
        )
        self.records = [training_task(1101, "train"), training_task(1102, "keep")]
        self.provider = self.enterContext(
            scripted_provider(self.models, self.materials)
        )

    def fit(self, records, name, **kwargs):
        return circuit.fit_bundle(
            records,
            self.models,
            self.graphs,
            self.budget,
            self.materials,
            self.root / name,
            router_plan=self.plan,
            **kwargs,
        )

    def first(self):
        first = self.fit(self.records[:1], "first", router_update="append")
        resume = json.loads((self.root / "first/RESUME.json").read_bytes())
        return first, {
            "previous_state_path": self.root / "first" / resume["state_path"],
            "expected_state_digest": resume["state_digest"],
        }

    def test_existing_entry_resumes_and_predictor_uses_cumulative_router(self):
        first, retained = self.first()
        self.assertEqual(len(self.provider.calls), 4)
        prior_bytes = retained["previous_state_path"].read_bytes()
        calls_before = len(self.provider.calls)
        second = self.fit(
            self.records[1:], "second", router_update="append", **retained
        )
        self.assertEqual(retained["previous_state_path"].read_bytes(), prior_bytes)
        self.assertEqual(len(self.provider.calls) - calls_before, 4)
        self.assertTrue(
            all(
                row["request"]["input"] == "keep"
                for row in self.provider.calls[calls_before:]
            )
        )
        self.assertEqual(second["parent"], data.digest(first))
        self.assertEqual(
            second["router"]["training_record_digests"],
            [data.digest(row) for row in self.records],
        )
        self.assertEqual(
            second["router_training_inputs"][0], first["router_training_inputs"][0]
        )
        self.assertEqual(second["router"]["plan"], first["router"]["plan"])
        batch = self.fit(self.records, "full-prefix")
        np.testing.assert_allclose(
            second["router"]["weights"], batch["router"]["weights"], rtol=0, atol=1e-12
        )
        # Consume the persisted BUNDLE through the original blind Predictor.
        loaded = json.loads((self.root / "second/BUNDLE.json").read_bytes())
        newest = json.loads((self.root / "second/batch/ROUTER.json").read_bytes())
        newest_router = circuit_router.FrozenRouter(newest, data.digest(newest))
        self.assertEqual(
            newest_router.route(self.records[0])[0].graph_id, "disconnected"
        )
        with closing(circuit.load_predictor(loaded, self.materials)) as predictor:
            for record, graph in zip(
                self.records, ("connected", "disconnected"), strict=True
            ):
                prediction = predictor.predict(record)
                circuit.check_prediction(
                    loaded, prediction, record, self.provider.tokenizer
                )
                self.assertEqual(
                    prediction["circuit_trace"]["route"]["router_digest"],
                    loaded["router_sha256"],
                )
                self.assertEqual(
                    prediction["circuit_trace"]["route"]["graph_id"], graph
                )
                self.assertTrue(
                    data.verify_answer(record, prediction["answer"])["success"]
                )
        search = json.loads((self.root / "second/ONLINE_SEARCH.json").read_bytes())
        self.assertEqual(search["cumulative_search_cost"]["search_model_calls"], 8)
        self.assertEqual(search["prior_rows_regenerated"], 0)

    def test_pin_duplicate_epoch_and_state_disagreement_fail_before_model_load(self):
        _, retained = self.first()
        cases = [
            ("missing-pin", {"previous_state_path": retained["previous_state_path"]}),
            ("wrong-pin", {**retained, "expected_state_digest": "f" * 64}),
            ("wrong-parent", {**retained, "parent": "f" * 64}),
        ]
        for name, options in cases:
            before = len(self.provider.loads)
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.fit(self.records[1:], name, router_update="append", **options)
            self.assertEqual(len(self.provider.loads), before)
            self.assertFalse((self.root / name).exists())
        for name, records in (
            ("same-task", self.records[:1]),
            (
                "replaced-task",
                [dict(self.records[1], task_id=self.records[0]["task_id"])],
            ),
        ):
            before = len(self.provider.loads)
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "duplicate or replaced"),
            ):
                self.fit(records, name, router_update="append", **retained)
            self.assertEqual(len(self.provider.loads), before)
            self.assertFalse((self.root / name).exists())
        before = len(self.provider.loads)
        with (
            patch.object(circuit, "execution_binding", return_value="e" * 64),
            self.assertRaisesRegex(ValueError, "execution"),
        ):
            circuit.fit_bundle(
                self.records[1:],
                self.models,
                self.graphs,
                self.budget,
                self.materials,
                self.root / "epoch-changed",
                router_update="append",
                **retained,
            )
        self.assertEqual(len(self.provider.loads), before)
        altered = json.loads(retained["previous_state_path"].read_bytes())
        altered["bundle"]["router"]["weights"][0][0] += 1
        altered["bundle"]["router_sha256"] = data.digest(altered["bundle"]["router"])
        altered["bundle_digest"] = data.digest(altered["bundle"])
        path = self.root / "inconsistent-state.json"
        coding_sft.write_new(path, altered)
        with self.assertRaisesRegex(ValueError, "bundle and router state differ"):
            self.fit(
                self.records[1:],
                "inconsistent",
                router_update="append",
                previous_state_path=path,
                expected_state_digest=data.digest(altered),
            )
        self.assertEqual(len(self.provider.loads), before)

    def test_actual_artifact_and_stable_state_path_preflight(self):
        _, retained = self.first()
        for relative in (
            "source/adapter_model.safetensors",
            "base/tokenizer_config.json",
            "base/generation_config.json",
        ):
            path = self.materials / relative
            original = path.read_bytes()
            before = len(self.provider.loads)
            try:
                path.write_bytes(original + b"x")
                with (
                    self.subTest(relative=relative),
                    self.assertRaisesRegex(ValueError, "artifact identity mismatch"),
                ):
                    self.fit(
                        self.records[1:],
                        "artifact-changed",
                        router_update="append",
                        **retained,
                    )
                self.assertEqual(len(self.provider.loads), before)
                self.assertFalse((self.root / "artifact-changed").exists())
            finally:
                path.write_bytes(original)
        before = len(self.provider.loads)
        unbound = self.materials / "base/added_tokens.json"
        unbound.write_text("{}")
        try:
            with self.assertRaisesRegex(ValueError, "unbound loadable file"):
                self.fit(
                    self.records[1:],
                    "unbound-tokenizer",
                    router_update="append",
                    **retained,
                )
        finally:
            unbound.unlink()
        self.assertEqual(len(self.provider.loads), before)
        link = self.root / "state-link.json"
        link.symlink_to(retained["previous_state_path"])
        for path in (link, Path("relative-state.json"), self.root):
            with self.subTest(path=str(path)), self.assertRaises((ValueError, OSError)):
                self.fit(
                    self.records[1:],
                    "unsafe-state",
                    router_update="append",
                    previous_state_path=path,
                    expected_state_digest=retained["expected_state_digest"],
                )
            self.assertEqual(len(self.provider.loads), before)
        # A retry does not redispatch a retained or partially completed attempt.
        with self.assertRaisesRegex(ValueError, "output already exists"):
            self.fit(self.records[1:], "first", router_update="append", **retained)
        self.assertEqual(len(self.provider.loads), before)

    def test_default_batch_and_custom_plan_keep_explicit_state_boundaries(self):
        batch = self.fit(self.records, "default")
        self.assertNotIn("incremental_state_digest", batch["router"])
        self.assertTrue((self.root / "default/ROUTER.json").is_file())
        self.assertFalse(
            (self.root / "default" / circuit_bundle_online.STATE_NAME).exists()
        )
        self.assertEqual(batch["router"]["plan"]["ridge"], self.plan.ridge)
        _, retained = self.first()
        before = len(self.provider.loads)
        with self.assertRaisesRegex(ValueError, "explicit append"):
            self.fit(self.records[1:], "implicit-resume", **retained)
        with self.assertRaisesRegex(ValueError, "binding changed"):
            circuit.fit_bundle(
                self.records[1:],
                self.models,
                self.graphs,
                self.budget,
                self.materials,
                self.root / "changed-ridge",
                router_update="append",
                router_plan=replace(self.plan, ridge=0.5),
                **retained,
            )
        with self.assertRaisesRegex(ValueError, "router execution binding differs"):
            circuit.fit_bundle(
                self.records,
                self.models,
                self.graphs,
                self.budget,
                self.materials,
                self.root / "comparison-epoch",
                router_update="append",
                router_plan=replace(
                    self.plan, execution_binding_digest=data.digest(self.records)
                ),
            )
        with self.assertRaisesRegex(ValueError, "authorized A only"):
            self.fit(
                [dict(self.records[1], split="confirmation")],
                "evaluation-rows",
                router_update="append",
                **retained,
            )
        self.assertEqual(len(self.provider.loads), before)


if __name__ == "__main__":
    unittest.main()
