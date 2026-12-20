"""Exercise actual timed kernels, population adoption and cold request recovery."""

from dataclasses import asdict, replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from .bundle import Bundle, OPTIONAL, REQUIRED
from .component_types import Budget, CellError, Partition, Qualification, digest
from .deterministic import NumericAlgorithm
from .lifecycle import CellOwner
from .population import CellSpec, LINEAGES, PopulationPlan
from .population_session import PopulationSessions
from .population_timed import PopulationTimedComponent
from .stem_contract import TimeContract
from .temporal import TemporalConfig, TemporalKernel
from .temporal_component import TemporalComponent


BUDGET = Budget(max_elapsed_ms=60000)
TOTAL = 1000000
PROFILE, RULE = digest("timed-population-fixture"), digest("timed-adam-fixture")


def part(run="train"):
    return Partition("timed:principal", "timed:agent", "pred", run)


def clock(boot="boot:one"):
    return TimeContract(1, "clock:owner", "monotonic", boot)


def event(component, cursor, at_us, value):
    return dict(
        operation="observe",
        event=dict(
            cursor=cursor,
            available_us=at_us,
            clock_identity=[
                component.execution_binding["contract"][k]
                for k in ("owner_id", "clock_domain", "boot_id")
            ],
            values=[value],
        ),
    )


def fixture(root, kind="gru"):
    kernel = TemporalKernel("pred", TemporalConfig(3, 1, 2, 2, kind=kind, seed=7))
    fields = {name: digest(["timed", name]) for name in REQUIRED}
    fields.update({name: None for name in OPTIONAL})
    fields.update(
        base=kernel.kernel_sha256,
        heads=kernel.heads_sha256,
        composition=kernel.config.sha256,
    )
    source = PopulationTimedComponent(
        kernel, Bundle("timed:source", 1, fields), "train", clock(), 0
    )
    trained, receipt = kernel.train_candidate(
        np.array([[[1.0, 1.0, 0.0001], [0.0, 0.0, 0.0002]]]),
        np.zeros((1, 1)),
        np.array([[False, True]]),
        updates=2,
        lr=0.01,
    )
    bundle = source.bundle.successor(
        "timed:candidate",
        dict(fields, base=trained.kernel_sha256, heads=trained.heads_sha256),
        receipt["data_sha256"],
        RULE,
        PROFILE,
    )
    candidate = PopulationTimedComponent(trained, bundle, "train", clock(), 0)
    loaded = {name.lower(): NumericAlgorithm("dot", digest(name)) for name in LINEAGES}
    loaded["pred"] = source
    specs = []
    for lineage in LINEAGES:
        name, plastic = lineage.lower(), lineage == "PRED"
        specs.append(
            CellSpec(
                name, lineage, "stateful_temporal" if plastic else "deterministic",
                kind if plastic else "numerical", loaded[name].identity.digest,
                "objective:" + name,
                trainable="kernel_and_heads" if plastic else "frozen",
                update_rule=RULE if plastic else None,
                evaluation_profile=PROFILE if plastic else None,
                budget=BUDGET, total_work_units=TOTAL,
            )
        )
    owner = CellOwner(
        root / "owner.sqlite",
        population=PopulationPlan("timed:principal", "timed:agent", tuple(specs)),
    )
    for name, component in loaded.items():
        owner.create(replace(part(), cell_id=name), component,
                     budget=BUDGET, total_work_units=TOTAL)
    owner.step(part(), source, "training-observation", event(source, 0, 100, 1.0))
    return owner, source, candidate


class ClockArtifacts:
    def __init__(self, root, models=None, origin=None):
        self.root, self.origin = root, origin
        if models is not None:
            root.mkdir()
            index = {}
            for i, model in enumerate(models):
                name = f"model-{i}.npz"
                checkpoint = model.kernel.checkpoint(
                    root / name, model.kernel.initial_state("artifact")
                )
                index[model.identity.digest] = dict(
                    file=name, sha256=checkpoint, config=asdict(model.kernel.config),
                    bundle=model.bundle.record(),
                )
            (root / "index.json").write_text(json.dumps(index))
        self.index = json.loads((root / "index.json").read_text())

    def __call__(self, partition, binding):
        if partition.cell_id != "pred":
            return NumericAlgorithm("dot", binding["identity"]["bundle_digest"])
        entry = self.index[binding["identity_digest"]]
        kernel, _ = TemporalKernel.restore_checkpoint(
            self.root / entry["file"], expected_sha256=entry["sha256"],
            cell_id="pred", config=TemporalConfig(**entry["config"]),
        )
        run = binding.get("execution_binding", self.origin)
        if run is None:
            raise CellError("a new timed run requires its declared clock origin")
        return PopulationTimedComponent(
            kernel, Bundle(**entry["bundle"]), partition.run_id,
            TimeContract(**run["contract"]), run["start_us"],
        )


def cold(root):
    root = Path(root)
    owner = CellOwner(root / "owner.sqlite")
    try:
        sessions = PopulationSessions(owner, ClockArtifacts(root / "artifacts"))
        result = {}
        for request in ("old", "new"):
            session = sessions.resume(request)
            component = sessions._component(session.snapshot["bindings"]["pred"])
            start = component.execution_binding["start_us"]
            first = session.step("pred", "observe:0", event(component, 0, start + 100, 1.0))
            session.step("pred", "observe:1", event(component, 1, start + 300, None))
            predicted = session.step("pred", "predict", dict(operation="predict", action=[0.0]))
            result[request] = dict(first=first, prediction=predicted)
        return result
    finally:
        owner.close()


class PopulationTimedTests(unittest.TestCase):
    def test_distinct_origins_share_model_and_use_actual_elapsed_missing_encoding(self):
        for kind in ("gru", "diag_ssm"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                owner, source, _ = fixture(root, kind)
                try:
                    outputs = []
                    for run, start in (("early", 1000), ("late", 9000000)):
                        component = PopulationTimedComponent(
                            source.kernel, source.bundle, run, clock("boot:" + run), start
                        )
                        self.assertEqual(component.identity, source.identity)
                        target = part(run)
                        owner.create(target, component, budget=BUDGET, total_work_units=TOTAL)
                        for cursor, delta, value in ((0, 100, 1.0), (1, 300, None)):
                            owner.step(target, component, str(cursor),
                                       event(component, cursor, start + delta, value))
                        output = owner.step(target, component, "prediction",
                                            dict(operation="predict", action=[0.0]))
                        outputs.append(output["output"]["logits"])
                        self.assertEqual(output["output"]["available_us"], start + 300)
                        expected = source.kernel._model.forward(
                            np.array([[[1.0, 1.0, 0.0001], [0.0, 0.0, 0.0002]]]),
                            np.zeros((1, 1)),
                        )[0].tolist()
                        self.assertEqual(output["output"]["logits"], expected)
                    self.assertEqual(outputs[0], outputs[1])
                finally:
                    owner.close()

    def test_cold_old_request_keeps_clock_and_model_after_adoption(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner, source, candidate = fixture(root)
            loader = ClockArtifacts(root / "artifacts", (source, candidate),
                                    dict(contract=asdict(clock("boot:old")), start_us=1000))
            sessions = PopulationSessions(owner, loader)
            old = sessions.open("old", {"task": "timed-prediction"})
            original_component = sessions._component(old.snapshot["bindings"]["pred"])
            original = old.step("pred", "observe:0", event(original_component, 0, 1100, 1.0))
            qualification = Qualification(source.identity.digest, candidate.identity.digest, PROFILE)
            owner.qualify = lambda q: q == qualification
            owner.adopt(part(), candidate, qualification)
            loader.origin = dict(contract=asdict(clock("boot:new")), start_us=9000)
            new = sessions.open("new", {"task": "timed-prediction"})
            self.assertEqual(old.snapshot["bindings"]["pred"]["execution_binding"]["start_us"], 1000)
            self.assertEqual(new.snapshot["bindings"]["pred"]["execution_binding"]["start_us"], 9000)
            owner.close()
            child = subprocess.run(
                [sys.executable, "-B", "-m", "hepta_cells.test_population_timed", str(root)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(child.returncode, 0, child.stderr)
            actual = json.loads(child.stdout)
            self.assertEqual(actual["old"]["first"], original)
            self.assertEqual(
                [actual[r]["prediction"]["identity_digest"] for r in ("old", "new")],
                [source.identity.digest, candidate.identity.digest],
            )
            self.assertEqual(
                [actual[r]["prediction"]["output"]["available_us"] for r in ("old", "new")],
                [1300, 9300],
            )
            self.assertNotEqual(actual["old"]["prediction"]["output"]["logits"],
                                actual["new"]["prediction"]["output"]["logits"])

    def test_adoption_preserves_run_binding_and_encoding(self):
        with tempfile.TemporaryDirectory() as directory:
            owner, source, candidate = fixture(Path(directory))
            try:
                before = owner.population_snapshot()
                altered = (
                    PopulationTimedComponent(candidate.kernel, candidate.bundle, "train", clock(), 1),
                    PopulationTimedComponent(candidate.kernel, candidate.bundle, "train",
                                             replace(clock(), max_gap_us=1000), 0),
                    TemporalComponent(candidate.kernel, candidate.bundle, "train"),
                )
                for component in altered:
                    qualified = Qualification(source.identity.digest, component.identity.digest, PROFILE)
                    owner.qualify = lambda q: q == qualified
                    with self.assertRaisesRegex(CellError, "encoding or run binding"):
                        owner.adopt(part(), component, qualified)
                    self.assertEqual(owner.population_snapshot(), before)
            finally:
                owner.close()

    def test_resume_refuses_loader_using_current_clock(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner, source, candidate = fixture(root)
            loader = ClockArtifacts(root / "artifacts", (source, candidate),
                                    dict(contract=asdict(clock()), start_us=1000))
            PopulationSessions(owner, loader).open("original", {})
            owner.close()
            owner = CellOwner(root / "owner.sqlite")
            try:
                def current_clock(partition, binding):
                    component = loader(partition, binding)
                    if partition.cell_id == "pred":
                        return PopulationTimedComponent(component.kernel, component.bundle,
                                                        partition.run_id, clock("boot:later"), 9000)
                    return component
                session = PopulationSessions(owner, current_clock).resume("original")
                before = owner.db.execute("SELECT count(*) FROM intents").fetchone()[0]
                with self.assertRaisesRegex(CellError, "different pinned component"):
                    session.step("pred", "predict", dict(operation="predict", action=[0.0]))
                self.assertEqual(owner.db.execute("SELECT count(*) FROM intents").fetchone()[0], before)
            finally:
                owner.close()


if __name__ == "__main__":
    print(json.dumps(cold(sys.argv[1]), allow_nan=False))
