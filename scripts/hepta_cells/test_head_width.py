"""Exercise independent head widths and real legacy checkpoint interoperability."""

import base64
import copy
from dataclasses import asdict
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from hepta_pred1.models import Model
from .bundle import Bundle, OPTIONAL, REQUIRED
from .cfc import CfCModel
from .component_types import CellError, digest
from .stem_contract import TimeContract, TimedTemporalComponent, restore_run
from .temporal import (
    TemporalConfig,
    TemporalHeadConfig,
    TemporalKernel,
    TrainingAttemptError,
    temporal_config_from_dict,
)
from .temporal_component import TemporalComponent


COLD_RESTORE = """
from dataclasses import asdict
import json,sys
from hepta_cells.stem_contract import restore_run
component,state,learning,receipt=restore_run(sys.argv[1],expected_sha256=sys.argv[2],expected_identity=sys.argv[3])
kernel=component.inner.kernel
print(json.dumps(dict(config=asdict(kernel.config),config_type=type(kernel.config).__name__,state=state,
    identity=component.identity.digest,weights=kernel.weights_sha256,optimizer=kernel.optimizer_sha256,
    prediction=kernel.predict(state['temporal'],[.25,-.25],episode_id='new').tolist(),status=receipt['status'])))
"""


class HeadWidthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        evidence = os.environ.get("HEPTA_HEAD_WIDTH_EVIDENCE_ROOT")
        if evidence:
            cls.work = Path(evidence) / "head-width-tests"
            cls.work.mkdir(parents=True, exist_ok=False)
        else:
            storage = tempfile.TemporaryDirectory()
            cls.addClassCleanup(storage.cleanup)
            cls.work = Path(storage.name)
        fixture = (
            Path(__file__).with_name("fixtures") / "head_width_legacy_3ade.json.gz"
        )
        compressed = fixture.read_bytes()
        if (
            hashlib.sha256(compressed).hexdigest()
            != "0873a938bb89bf00c805da7aa3eee908bbaa97e11d422251ca815c2ba61ad20e"
        ):
            raise AssertionError("pinned legacy fixture bytes changed")
        payload = json.loads(gzip.decompress(compressed))
        if payload["source_commit"] != "3ade4c445f1994baae54ef4988320e32a5e3a98a":
            raise AssertionError("legacy source identity changed")
        source = cls.work / "legacy-source"
        for name, item in payload["files"].items():
            path = Path(name)
            if path.is_absolute() or ".." in path.parts:
                raise AssertionError("invalid legacy fixture path")
            data = base64.b64decode(item["base64"], validate=True)
            blob = hashlib.sha1(
                b"blob " + str(len(data)).encode() + b"\0" + data
            ).hexdigest()
            if (
                len(data) != item["bytes"]
                or hashlib.sha256(data).hexdigest() != item["sha256"]
                or blob != item["git_blob"]
            ):
                raise AssertionError("legacy source bytes changed")
            destination = source / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        cls.legacy = cls.work / "legacy-checkpoints"
        emitted = subprocess.run(
            [
                sys.executable,
                "-B",
                str(Path(__file__).with_name("head_width_legacy_fixture.py")),
                str(source),
                str(cls.legacy),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        (cls.work / "legacy.stdout.log").write_text(emitted.stdout)
        (cls.work / "legacy.stderr.log").write_text(emitted.stderr)
        if emitted.returncode:
            raise AssertionError(emitted.stderr)
        cls.records = json.loads((cls.legacy / "records.json").read_text())
        for name, expected in json.loads(
            (cls.legacy / "FILES.json").read_text()
        ).items():
            if hashlib.sha256((cls.legacy / name).read_bytes()).hexdigest() != expected:
                raise AssertionError("legacy checkpoint emission bytes changed")

    def assert_bits(self, actual, expected):
        self.assertEqual(
            (actual.dtype.str, actual.shape, actual.tobytes()),
            (expected.dtype.str, expected.shape, expected.tobytes()),
        )

    def assert_snapshot(self, model, path):
        with np.load(path, allow_pickle=False) as saved:
            self.assertEqual(model.config, json.loads(str(saved["config"])))
            self.assertEqual(model.steps, int(saved["steps"]))
            for prefix, group in (
                ("p_", model.params),
                ("m_", model.m),
                ("v_", model.v),
            ):
                self.assertEqual(
                    set(group),
                    {
                        key[len(prefix) :]
                        for key in saved.files
                        if key.startswith(prefix)
                    },
                )
                for key, value in group.items():
                    self.assert_bits(value, saved[prefix + key])

    def data(self):
        return (
            np.asarray(
                [[[0.25, 1, 0.5], [-0.25, 1, 1]], [[0.5, 1, 0.25], [0.125, 1, 0.75]]]
            ),
            np.asarray([[0.25, -0.25], [-0.125, 0.5]]),
            np.eye(3, dtype=bool)[[0, 2]],
        )

    def component(self, kernel, episode="new"):
        fields = {name: digest(name) for name in REQUIRED}
        fields.update({name: None for name in OPTIONAL})
        fields.update(
            base=kernel.kernel_sha256,
            heads=kernel.heads_sha256,
            composition=kernel.config.sha256,
        )
        return TimedTemporalComponent(
            kernel,
            Bundle("head-width-" + kernel.config.kind, 1, fields),
            episode,
            TimeContract(1, "owner", "clock", "boot"),
            0,
        )

    def test_default_constructors_match_original_bytes(self):
        for kind, item in self.records["models"].items():
            factory = CfCModel if kind == "cfc" else Model
            with self.subTest(kind=kind):
                for optional in ({}, {"head_hidden_dim": None}):
                    model = factory(kind, 3, 2, 3, 4, 41, **optional)
                    self.assertEqual(list(model.config), item["config_keys"])
                    self.assert_snapshot(model, self.legacy / item["constructor"])

    def test_original_model_checkpoints_load_and_roundtrip_bitwise(self):
        self.assertEqual(self.records["legacy_model_adam_steps"], 5)
        for kind, item in self.records["models"].items():
            factory = CfCModel if kind == "cfc" else Model
            with self.subTest(kind=kind):
                model = factory.load(self.legacy / item["trained"])
                self.assert_snapshot(model, self.legacy / item["trained"])
                path = self.work / ("legacy-roundtrip-" + kind + ".npz")
                model.save(path)
                with (
                    np.load(path, allow_pickle=False) as current,
                    np.load(self.legacy / item["trained"], allow_pickle=False) as old,
                ):
                    self.assertEqual(current.files, old.files)
                    for key in old.files:
                        self.assert_bits(current[key], old[key])

    def test_original_temporal_state_and_config_restore(self):
        for kind, item in self.records["temporal"].items():
            with self.subTest(kind=kind):
                config = TemporalConfig(**item["config"])
                self.assertEqual(
                    (asdict(config), config.sha256),
                    (item["config"], item["config_sha256"]),
                )
                kernel, state = TemporalKernel.restore_checkpoint(
                    self.legacy / item["path"],
                    expected_sha256=item["sha256"],
                    cell_id=item["cell_id"],
                    config=config,
                )
                self.assertEqual(
                    (state, kernel.weights_sha256, kernel.optimizer_sha256),
                    (item["state"], item["weights_sha256"], item["optimizer_sha256"]),
                )
                self.assert_snapshot(kernel._model, self.legacy / item["path"])
                self.assertEqual(
                    kernel.predict(state, [0.25, -0.25], episode_id="legacy").tolist(),
                    item["prediction"],
                )

    def test_original_timed_checkpoint_uses_real_restore(self):
        for kind, item in self.records["timed"].items():
            with self.subTest(kind=kind):
                component, state, learning, receipt = restore_run(
                    self.legacy / item["directory"],
                    expected_sha256=item["manifest_sha256"],
                    expected_identity=item["identity"],
                )
                self.assertEqual(
                    (component.identity.digest, state, learning, receipt["status"]),
                    (item["identity"], item["state"], None, "completed"),
                )
                self.assertIs(type(component.inner.kernel.config), TemporalConfig)
                self.assert_snapshot(
                    component.inner.kernel._model,
                    self.legacy / self.records["models"][kind]["trained"],
                )

    def test_unequal_head_preserves_recurrent_width_and_initialization(self):
        for kind in self.records["models"]:
            factory = CfCModel if kind == "cfc" else Model
            with self.subTest(kind=kind):
                old, new = (
                    factory(kind, 3, 2, 3, 2, 23),
                    factory(kind, 3, 2, 3, 2, 23, head_hidden_dim=5),
                )
                width = 4 if kind == "dual_timescale" else 2
                self.assertEqual(
                    (
                        new.params["Wh"].shape,
                        new.params["bh"].shape,
                        new.params["Wy"].shape,
                    ),
                    ((width + 2, 5), (5,), (5, 3)),
                )
                self.assertEqual(
                    (new.h, new.initial_state()["fast"].shape), (2, (1, 2))
                )
                self.assertEqual(
                    new.parameter_count - old.parameter_count, 3 * (width + 2 + 3 + 1)
                )
                for key in old.params.keys() - {"Wh", "bh", "Wy", "by"}:
                    self.assert_bits(new.params[key], old.params[key])
                self.assertEqual(new.forward(*self.data()[:2]).shape, (2, 3))

    def test_unequal_head_full_bptt_finite_difference_and_adam(self):
        x, action, allowed = self.data()
        for kind in ("gru", "diag_ssm", "cfc"):
            with self.subTest(kind=kind):
                factory = CfCModel if kind == "cfc" else Model
                model = factory(kind, 3, 2, 3, 2, 23, head_hidden_dim=5)
                loss, analytic = model.loss_and_grads(x, action, allowed)
                for key, parameter in model.params.items():
                    numeric = np.empty_like(parameter)
                    for index in np.ndindex(parameter.shape):
                        original = float(parameter[index])
                        values = []
                        try:
                            for sign in (1, -1):
                                parameter[index] = original + sign * 1e-6
                                values.append(
                                    Model._coarsened_loss_and_gradient(
                                        model.forward(x, action), allowed
                                    )[0]
                                )
                        finally:
                            parameter[index] = original
                        numeric[index] = (values[0] - values[1]) / 2e-6
                    np.testing.assert_allclose(
                        analytic[key],
                        numeric,
                        atol=3e-7,
                        rtol=3e-4,
                        err_msg=kind + ":" + key,
                    )
                before = {key: value.copy() for key, value in model.params.items()}
                self.assertEqual(model.fit_step(x, action, allowed), loss)
                self.assertEqual(model.steps, 1)
                self.assertTrue(
                    any(
                        not np.array_equal(value, before[key])
                        for key, value in model.params.items()
                    )
                )
                self.assertTrue(
                    all(
                        np.isfinite(value).all()
                        for group in (model.params, model.m, model.v)
                        for value in group.values()
                    )
                )
                path = self.work / ("unequal-trained-" + kind + ".npz")
                model.save(path)
                self.assert_snapshot(factory.load(path), path)

    def test_single_and_dual_timescale_unequal_head_roundtrip(self):
        for kind in ("single_step", "dual_timescale"):
            with self.subTest(kind=kind):
                model = Model(kind, 3, 2, 3, 2, 23, head_hidden_dim=5)
                path = self.work / ("unequal-" + kind + ".npz")
                model.save(path)
                restored = Model.load(path)
                self.assert_snapshot(restored, path)
                self.assert_bits(
                    restored.forward(*self.data()[:2]), model.forward(*self.data()[:2])
                )

    def test_explicit_config_trains_and_cold_restores_through_stem(self):
        for kind in ("gru", "diag_ssm", "cfc"):
            with self.subTest(kind=kind):
                config = TemporalHeadConfig(
                    3, 2, 3, hidden_dim=2, seed=23, kind=kind, head_hidden_dim=5
                )
                parent = TemporalKernel("head-width-new-" + kind, config)
                kernel, cost = parent.train_candidate(*self.data(), updates=1)
                self.assertEqual(
                    (
                        cost["validated_updates"],
                        parent._model.steps,
                        kernel._model.steps,
                    ),
                    (1, 0, 1),
                )
                component = self.component(kernel)
                state, path = (
                    component.initial_state(),
                    self.work / ("new-timed-" + kind),
                )
                saved = component.checkpoint(path, state)
                child = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-c",
                        COLD_RESTORE,
                        str(path),
                        saved["manifest_sha256"],
                        component.identity.digest,
                    ],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                (self.work / (kind + "-cold.stdout.log")).write_text(child.stdout)
                (self.work / (kind + "-cold.stderr.log")).write_text(child.stderr)
                self.assertEqual(child.returncode, 0, child.stderr)
                actual = json.loads(child.stdout)
                self.assertEqual(
                    actual,
                    dict(
                        config=asdict(config),
                        config_type="TemporalHeadConfig",
                        state=state,
                        identity=component.identity.digest,
                        weights=kernel.weights_sha256,
                        optimizer=kernel.optimizer_sha256,
                        prediction=kernel.predict(
                            state["temporal"], [0.25, -0.25], episode_id="new"
                        ).tolist(),
                        status="completed",
                    ),
                )

    def test_explicit_identity_never_rebinds_legacy_state_or_bundle(self):
        old = TemporalKernel("identity", TemporalConfig(3, 2, 3, 4, 41))
        state = old.initial_state("identity")
        unchanged = copy.deepcopy(state)
        bundle = self.component(old, "identity").inner.bundle
        for width in (4, 7):
            with self.subTest(width=width):
                new = TemporalKernel(
                    "identity",
                    TemporalHeadConfig(3, 2, 3, 4, 41, head_hidden_dim=width),
                )
                self.assertEqual(new.kernel_sha256, old.kernel_sha256)
                self.assertNotEqual(new.config.sha256, old.config.sha256)
                with self.assertRaises(ValueError):
                    new.predict(state, [0.25, -0.25], episode_id="identity")
                with self.assertRaises(CellError):
                    TemporalComponent(new, bundle, "identity")
                self.assertEqual(state, unchanged)

    def test_config_decoder_preserves_defaults_and_rejects_unknown_fields(self):
        legacy = dict(input_dim=3, action_dim=2, output_dim=3)
        self.assertIs(type(temporal_config_from_dict(legacy)), TemporalConfig)
        for value in (None, True, 0, -1, 257, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                temporal_config_from_dict(dict(legacy, head_hidden_dim=value))
        for extra in (
            {"schema": "unknown"},
            {"head_dim": 5},
            {"head_hidden_dim": 5, "schema": "unknown"},
        ):
            with self.subTest(extra=extra), self.assertRaises(TypeError):
                temporal_config_from_dict(dict(legacy, **extra))
        for factory, kind in ((Model, "gru"), (CfCModel, "cfc")):
            with self.assertRaises(TypeError):
                factory(kind, 3, 2, 3, 4, 41, 5)

    def test_stem_restore_rejects_unknown_manifest_or_config_schema(self):
        kernel = TemporalKernel(
            "schema", TemporalHeadConfig(3, 2, 3, 2, 23, head_hidden_dim=5)
        )
        component = self.component(kernel)
        original = self.work / "schema-original"
        component.checkpoint(original, component.initial_state())
        for field in ("manifest", "config"):
            path = self.work / ("schema-invalid-" + field)
            shutil.copytree(original, path)
            manifest = json.loads((path / "manifest.json").read_text())
            target = manifest if field == "manifest" else manifest["config"]
            target["schema"] = "unrecognized.schema.v99"
            raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
            (path / "manifest.json").write_bytes(raw)
            with self.assertRaises(TrainingAttemptError):
                restore_run(
                    path,
                    expected_sha256=hashlib.sha256(raw).hexdigest(),
                    expected_identity=component.identity.digest,
                )

    def test_explicit_head_does_not_bypass_parameter_budget(self):
        config = TemporalHeadConfig(
            1024, 1024, 1024, hidden_dim=256, head_hidden_dim=256
        )
        with self.assertRaisesRegex(ValueError, "parameter budget exceeded"):
            TemporalKernel("oversized", config)


if __name__ == "__main__":
    unittest.main()
