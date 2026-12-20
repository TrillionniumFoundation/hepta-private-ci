"""Codec/update checks and real HIA forwards for the new parameter type.

Native tests require HEPTA_TEMPORAL_NATIVE_LIBRARY and its separately pinned
HEPTA_TEMPORAL_NATIVE_SHA256. They never substitute a host transition kernel.
These are functional fixtures, not training, independent EVAL, or adoption.
"""

import os
import unittest
from dataclasses import FrozenInstanceError, replace

from .component_types import Budget, CellError, Partition, StepContext, digest
from .native_temporal_component import NativeTemporalComponent
from .native_temporal_parameters import (
    MAX_ARTIFACT_BYTES,
    NativeTemporalLineage,
    NativeTemporalParameters,
    validate_parameter_update,
)
from .native_temporal_runtime import NativeTemporalRuntime
from .parameterized_native_temporal import ParameterizedNativeTemporalComponent
from .stem_contract import TimeContract


def source(library_sha256=None):
    return NativeTemporalParameters(
        "parameters:source",
        1,
        library_sha256 or digest("codec-only-library-pin-not-loaded"),
        64,
        0,
        2_000_000,
    )


def candidate(parameters):
    return parameters.successor(
        "parameters:candidate",
        128,
        128,
        dataset=digest("functional-dataset-manifest"),
        observations=digest("functional-owner-observation-manifest"),
        update_rule=digest("functional-parameter-proposal-rule"),
        evaluation_profile=digest("functional-evaluation-profile"),
    )


class TestNativeParameterCodec(unittest.TestCase):
    def test_canonical_roundtrip_and_owned_records(self):
        original = candidate(source())
        encoded = original.encode()
        recovered = NativeTemporalParameters.decode(encoded)
        self.assertEqual(recovered, original)
        self.assertEqual(recovered.component_identity, original.component_identity)
        mutable = recovered.record()
        mutable["lambda_q8"] = 256
        mutable["lineage"]["dataset"] = digest("different-dataset")
        self.assertEqual(recovered.encode(), encoded)
        with self.assertRaises(FrozenInstanceError):
            recovered.lambda_q8 = 256

    def test_successor_binds_source_without_mutating_it(self):
        initial = source()
        before = initial.encode()
        updated = candidate(initial)
        self.assertEqual(initial.encode(), before)
        self.assertEqual(updated.generation, initial.generation + 1)
        self.assertEqual(updated.lineage.source_artifact, initial.digest())
        self.assertEqual(
            updated.lineage.source_identity, initial.component_identity.digest
        )
        self.assertEqual(updated.configuration_record(), initial.configuration_record())
        self.assertNotEqual(updated.component_identity, initial.component_identity)
        self.assertEqual(
            validate_parameter_update(
                initial,
                updated,
                updated.lineage.update_rule,
                updated.lineage.evaluation_profile,
            ),
            updated.digest(),
        )

    def test_wrong_delta_dependencies_and_rules_are_rejected(self):
        initial = source()
        updated = candidate(initial)
        wrong = (
            replace(updated, generation=3),
            replace(updated, library_sha256=digest("another-native-library")),
            replace(updated, max_gap_us=1_000_000),
            replace(updated, lambda_q8=initial.lambda_q8, omega_q8=initial.omega_q8),
            replace(
                updated,
                lineage=replace(
                    updated.lineage, source_artifact=digest("another-source")
                ),
            ),
            replace(
                updated,
                lineage=replace(
                    updated.lineage, source_identity=digest("another-identity")
                ),
            ),
        )
        for value in wrong:
            with self.subTest(value=value), self.assertRaises(CellError):
                validate_parameter_update(
                    initial,
                    value,
                    updated.lineage.update_rule,
                    updated.lineage.evaluation_profile,
                )
        with self.assertRaises(CellError):
            validate_parameter_update(
                initial,
                updated,
                digest("other-rule"),
                updated.lineage.evaluation_profile,
            )
        with self.assertRaises(CellError):
            initial.successor(
                "parameters:noop",
                initial.lambda_q8,
                initial.omega_q8,
                dataset=updated.lineage.dataset,
                observations=updated.lineage.observations,
                update_rule=updated.lineage.update_rule,
                evaluation_profile=updated.lineage.evaluation_profile,
            )

    def test_schema_and_codec_reject_ambiguous_records(self):
        initial = source()
        for change in ({"unknown": 1}, {"value_dim": 2.0}, {"layout": "other"}):
            record = dict(initial.record(), **change)
            with self.subTest(change=change), self.assertRaises(CellError):
                NativeTemporalParameters.from_record(record)
        duplicate = initial.encode().replace(
            b'"schema":', b'"schema":"other","schema":'
        )
        for raw in (
            duplicate,
            initial.encode() + b"\n",
            b"[]",
            b" " * (MAX_ARTIFACT_BYTES + 1),
            initial.encode().decode(),
        ):
            with self.subTest(raw_type=type(raw)), self.assertRaises(CellError):
                NativeTemporalParameters.decode(raw)

    def test_integer_bounds_and_lineage_are_required(self):
        initial = source()
        for change in (
            {"lambda_q8": 63},
            {"lambda_q8": 513},
            {"lambda_q8": 64.0},
            {"omega_q8": -769},
            {"omega_q8": 769},
            {"omega_q8": False},
            {"time_unit_us": 0},
            {"max_gap_us": 2_000_001},
            {"generation": 2},
            {"library_sha256": "0" * 64},
        ):
            with self.subTest(change=change), self.assertRaises(CellError):
                replace(initial, **change)
        record = candidate(initial).lineage.record()
        record["dataset"] = 1
        with self.assertRaises(CellError):
            NativeTemporalLineage.from_record(record)


class TestParameterizedNativeForward(unittest.TestCase):
    def setUp(self):
        library = os.environ.get("HEPTA_TEMPORAL_NATIVE_LIBRARY")
        library_sha = os.environ.get("HEPTA_TEMPORAL_NATIVE_SHA256")
        if library is None or library_sha is None:
            raise RuntimeError("an actual separately pinned HIA build is required")
        self.native = NativeTemporalRuntime(library, library_sha)
        self.parameters = source(library_sha)
        self.contract = TimeContract(
            2, "clock:parameters", "availability", "boot:parameters", 2_000_000
        )

    def component(self, parameters=None, run="episode", start=1000):
        return ParameterizedNativeTemporalComponent(
            self.native,
            "pred",
            self.parameters if parameters is None else parameters,
            run,
            self.contract,
            start,
        )

    def step(self, model):
        payload = {
            "operation": "observe",
            "event": {
                "cursor": 0,
                "available_us": 1_001_000,
                "clock_identity": model.contract.clock_identity,
                "values": [0.5, -0.25],
            },
        }
        context = StepContext(
            Partition("principal", "agent", "pred", "episode"),
            "step:first",
            model.identity,
            None,
            Budget(max_elapsed_ms=60000),
        )
        return model.step(payload, model.initial_state(), context)

    def test_real_forward_preserves_frozen_numeric_path(self):
        modeled = self.component()
        frozen = NativeTemporalComponent(
            self.native,
            "pred",
            self.parameters.coefficients_q8,
            "episode",
            self.contract,
            1000,
        )
        actual, reference = self.step(modeled), self.step(frozen)
        self.assertEqual(actual.output["state_q24"], reference.output["state_q24"])
        self.assertEqual(
            actual.output["observed_mask"], reference.output["observed_mask"]
        )
        self.assertEqual(
            actual.output["step_ticks_q8"], reference.output["step_ticks_q8"]
        )
        self.assertNotEqual(actual.state["identity"], reference.state["identity"])
        self.assertNotEqual(actual.state["schema"], reference.state["schema"])
        self.assertEqual(self.native.calls, 2)

    def test_candidate_coefficients_change_actual_forward(self):
        initial = self.step(self.component())
        updated = self.step(self.component(candidate(self.parameters)))
        self.assertNotEqual(initial.output["state_q24"], updated.output["state_q24"])
        self.assertEqual(self.native.calls, 2)

    def test_run_binding_is_separate_and_actual_coefficients_remain_bound(self):
        first, second = self.component(), self.component(run="other", start=2000)
        self.assertEqual(first.identity, second.identity)
        self.assertNotEqual(first.execution_binding, second.execution_binding)
        first.coefficients = ((256, 128),)
        with self.assertRaises(CellError):
            _ = first.identity
        self.assertEqual(self.native.calls, 0)

    def test_wrong_loaded_library_or_time_profile_rejects_before_forward(self):
        with self.assertRaises(CellError):
            self.component(
                replace(self.parameters, library_sha256=digest("other-library"))
            )
        with self.assertRaises(CellError):
            self.component(replace(self.parameters, max_gap_us=1_000_000))
        self.assertEqual(self.native.calls, 0)


if __name__ == "__main__":
    unittest.main()
