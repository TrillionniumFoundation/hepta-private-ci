"""Real owner observations and typed native parameter registry checks.

Requires the separately pinned HIA library. No test supplies an accepting
qualification callback or claims EVAL/adoption. The other six lineages are
placeholders. Complete adopt/HOLD/cold evidence needs a separate frozen protocol.
"""

import hashlib
import json
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from .component_types import Budget, CellError, Partition, digest
from .deterministic import NumericAlgorithm
from .lifecycle import CellOwner
from .native_parameter_observations import (
    NativeObservationManifest,
    NativeParameterCandidate,
    capture_native_observations,
    validate_native_observations,
)
from .native_temporal_parameters import KERNEL, NativeTemporalParameters
from .native_temporal_runtime import NativeTemporalRuntime
from .parameterized_native_temporal import ParameterizedNativeTemporalComponent
from .population import LINEAGES, CellSpec, PopulationPlan
from .population_session import PopulationSessions
from .stem_contract import TimeContract

BUDGET = Budget(max_work_units=4, max_elapsed_ms=60000)
RULE = digest("native-parameter-functional-candidate-input-v1")
EVALUATION = digest("native-parameter-separate-evaluation-required-v1")


class TestNativeParameterPopulation(unittest.TestCase):
    def setUp(self):
        self.library = os.environ.get("HEPTA_TEMPORAL_NATIVE_LIBRARY")
        self.library_sha = os.environ.get("HEPTA_TEMPORAL_NATIVE_SHA256")
        if self.library is None or self.library_sha is None:
            raise RuntimeError("an actual separately pinned HIA build is required")
        self.native = NativeTemporalRuntime(self.library, self.library_sha)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "owner.sqlite"
        self.parameters = NativeTemporalParameters(
            "parameters:source", 1, self.library_sha, 64, 0, 2_000_000
        )
        self.contract = TimeContract(
            2, "clock:native-parameters", "available", "boot", 2_000_000
        )
        self.partitions = {
            name.lower(): Partition("principal", "agent", name.lower(), "train")
            for name in LINEAGES
        }
        self.models = {
            name: self.load(part, None) for name, part in self.partitions.items()
        }
        cells = tuple(
            CellSpec(
                name,
                name.upper(),
                "stateful_temporal" if name == "pred" else "deterministic",
                KERNEL if name == "pred" else "numerical",
                model.identity.digest,
                "objective:functional-parameter-registry",
                trainable="coefficients_q8" if name == "pred" else "frozen",
                update_rule=RULE if name == "pred" else None,
                evaluation_profile=EVALUATION if name == "pred" else None,
                min_observations=2,
                budget=BUDGET,
                total_work_units=1000,
            )
            for name, model in self.models.items()
        )
        self.plan = PopulationPlan("principal", "agent", cells, max_plastic_cells=1)
        self.owner = CellOwner(self.path, population=self.plan)
        self.addCleanup(self.owner.close)
        for name, model in self.models.items():
            self.owner.create(
                self.partitions[name], model, budget=BUDGET, total_work_units=1000
            )

    def load(self, part, binding):
        if part.cell_id != "pred":
            return NumericAlgorithm("dot", digest(["frozen-placeholder", part.cell_id]))
        parameters = (
            self.parameters
            if binding is None
            else NativeTemporalParameters.from_record(binding["bundle"])
        )
        saved = binding.get("execution_binding") if binding is not None else None
        contract = self.contract if saved is None else TimeContract(**saved["contract"])
        return ParameterizedNativeTemporalComponent(
            self.native,
            "pred",
            parameters,
            part.run_id,
            contract,
            1000 if saved is None else saved["start_us"],
        )

    def payload(self, cursor):
        return {
            "operation": "observe",
            "event": {
                "cursor": cursor,
                "available_us": 1000 + (cursor + 1) * 250_000,
                "clock_identity": self.contract.clock_identity,
                "values": [0.5, -0.25],
            },
        }

    def observe(self, cursor):
        return self.owner.step(
            self.partitions["pred"],
            self.models["pred"],
            f"source:{cursor}",
            self.payload(cursor),
        )

    def capture(self):
        self.observe(0)
        self.observe(1)
        return capture_native_observations(
            self.owner,
            self.partitions["pred"],
            digest("dataset-reference-no-labels-loaded"),
        )

    def candidate(self, manifest):
        parameters = self.parameters.successor(
            "parameters:candidate",
            128,
            128,
            dataset=manifest.dataset,
            observations=manifest.digest(),
            update_rule=RULE,
            evaluation_profile=EVALUATION,
        )
        return NativeParameterCandidate(
            self.native,
            "pred",
            parameters,
            "train",
            self.contract,
            1000,
            observation_manifest=manifest,
        )

    def validate(self, manifest):
        proposal = self.candidate(manifest)
        return validate_native_observations(
            self.owner._population,
            self.plan.spec(self.partitions["pred"]),
            self.parameters.component_identity,
            0,
            self.parameters,
            proposal.parameters,
            proposal.observation_manifest,
        )

    def unused(self):
        return self.owner._population.observations(
            "pred", self.parameters.component_identity, 0
        )

    def test_capture_real_commits_without_consumption(self):
        manifest = self.capture()
        self.assertEqual(
            NativeObservationManifest.from_record(manifest.record()), manifest
        )
        self.assertEqual(len(manifest.rows), 2)
        for reference in manifest.rows:
            row = self.owner.db.execute(
                "SELECT payload,receipt FROM intents WHERE partition=? AND request=?",
                (reference.partition, reference.request),
            ).fetchone()
            self.assertEqual(
                reference.payload_sha256,
                hashlib.sha256(row["payload"].encode()).hexdigest(),
            )
            self.assertEqual(
                reference.receipt_sha256,
                hashlib.sha256(row["receipt"].encode()).hexdigest(),
            )
        self.assertEqual(len(self.unused()), 2)
        self.assertEqual(self.native.calls, 2)
        self.assertEqual(
            self.owner.db.execute(
                "SELECT count(*) FROM population_consumed"
            ).fetchone()[0],
            0,
        )

    def test_validation_requires_same_transaction_and_does_not_consume(self):
        manifest = self.capture()
        with self.assertRaises(CellError):
            self.validate(manifest)
        self.owner._begin()
        try:
            validated = self.validate(manifest)
            self.assertEqual(validated, sorted(self.unused()))
        finally:
            self.owner.db.rollback()
        self.assertEqual(len(self.unused()), 2)
        self.assertEqual(self.native.calls, 2)

    def test_new_committed_observation_rejects_old_frontier(self):
        manifest = self.capture()
        self.observe(2)
        self.owner._begin()
        try:
            with self.assertRaises(CellError):
                self.validate(manifest)
        finally:
            self.owner.db.rollback()
        self.assertEqual(len(self.unused()), 3)
        self.assertEqual(self.native.calls, 3)

    def test_subset_and_changed_receipt_reject_without_consuming(self):
        manifest = self.capture()
        altered = replace(manifest.rows[0], receipt_sha256=digest("different-receipt"))
        for wrong in (
            replace(manifest, rows=manifest.rows[:1]),
            replace(manifest, rows=(altered, manifest.rows[1])),
            replace(manifest, logical_epoch=1),
            replace(manifest, population_digest=digest("different-population")),
        ):
            self.owner._begin()
            try:
                with self.assertRaises(CellError):
                    self.validate(wrong)
            finally:
                self.owner.db.rollback()
        self.assertEqual(len(self.unused()), 2)
        self.assertEqual(self.native.calls, 2)

    def test_original_frozen_and_other_kernel_rules_remain_closed(self):
        spec = self.plan.spec(self.partitions["pred"])
        for changes in (
            {"kernel": "hia_rot2_be"},
            {"kernel": "hia_rot2_be", "trainable": "kernel_and_heads"},
            {"kernel": "gru"},
            {"kernel": "diag_ssm"},
            {"lineage": "ACT"},
            {"trainable": "kernel_and_heads"},
        ):
            with self.subTest(changes=changes), self.assertRaises(CellError):
                replace(spec, **changes)
        old = replace(
            spec,
            kernel="hia_rot2_be",
            trainable="frozen",
            update_rule=None,
            evaluation_profile=None,
        )
        self.assertFalse(old.plastic)
        self.assertEqual(self.native.calls, 0)

    def test_retained_parameter_session_reopens_without_training_manifest(self):
        session = PopulationSessions(self.owner, self.load).open("request:source", {})
        first = session.step("pred", "step:0", self.payload(0))
        saved = session.snapshot
        self.owner.close()
        self.previous_native = self.native
        self.native = NativeTemporalRuntime(self.library, self.library_sha)
        self.owner = CellOwner(self.path)
        self.addCleanup(self.owner.close)
        recovered = PopulationSessions(self.owner, self.load).resume("request:source")
        self.assertEqual(recovered.snapshot, saved)
        self.assertEqual(recovered.step("pred", "step:0", self.payload(0)), first)
        self.assertEqual(self.native.calls, 0)
        next_receipt = recovered.step("pred", "step:1", self.payload(1))
        self.assertEqual(next_receipt["status"], "committed")
        self.assertEqual(self.native.calls, 1)
        row = self.owner.db.execute(
            "SELECT bundle FROM population_current WHERE cell_id='pred'"
        ).fetchone()
        self.assertEqual(
            NativeTemporalParameters.from_record(json.loads(row["bundle"])),
            self.parameters,
        )


if __name__ == "__main__":
    unittest.main()
