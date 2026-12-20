"""Real parameterized owner, retained external observations and pinned loaders."""

import hashlib
import json

from hepta_cells.component_types import Budget, Partition, digest
from hepta_cells.deterministic import NumericAlgorithm
from hepta_cells.native_parameter_observations import NativeObservationManifest
from hepta_cells.native_temporal_parameters import KERNEL, NativeTemporalParameters
from hepta_cells.native_temporal_runtime import NativeTemporalRuntime
from hepta_cells.parameterized_native_temporal import (
    ParameterizedNativeTemporalComponent,
)
from hepta_cells.population import LINEAGES, CellSpec, PopulationPlan
from hepta_cells.population_session import PopulationSessions
from hepta_cells.stem_contract import TimeContract
from loop_data import check_row, events, require

BUDGET = Budget(max_work_units=1, max_elapsed_ms=60000)


def partition(case, cell="pred"):
    return Partition("native-parameter-owner", case, cell, "management")


def rule_profile(protocol):
    return digest(protocol["native_fit"]), digest(protocol["evaluation"])


def runtime(root, protocol):
    return NativeTemporalRuntime(
        root / "libraries/temporal_forward.so", protocol["forward"]["library_sha256"]
    )


class Loader:
    def __init__(self, native, protocol, case):
        self.native, self.protocol, self.case = native, protocol, case

    def __call__(self, part, binding):
        if part.cell_id != "pred":
            return NumericAlgorithm("dot", digest(["frozen-placeholder", part.cell_id]))
        parameters = NativeTemporalParameters.from_record(binding["bundle"])
        saved = binding.get("execution_binding")
        if saved is None:
            contract = TimeContract(
                2,
                "clock:native-parameter-owner",
                "availability",
                "boot:" + self.case,
                self.protocol["forward"]["max_gap_us"],
            )
            start = 1_000_000 + int(
                hashlib.sha256(part.run_id.encode()).hexdigest()[:8], 16
            )
        else:
            contract, start = TimeContract(**saved["contract"]), saved["start_us"]
        return ParameterizedNativeTemporalComponent(
            self.native, "pred", parameters, part.run_id, contract, start
        )


def initial(protocol, case, native):
    spec = protocol["cases"][case]
    source = NativeTemporalParameters(
        "parameters:" + case + ":source",
        1,
        native.library_sha256,
        *spec["source"],
        protocol["forward"]["max_gap_us"],
        protocol["forward"]["time_unit_us"],
    )
    load = Loader(native, protocol, case)
    models = {
        name.lower(): load(partition(case, name.lower()), {"bundle": source.record()})
        for name in LINEAGES
    }
    rule, profile = rule_profile(protocol)
    cells = tuple(
        CellSpec(
            name,
            name.upper(),
            "stateful_temporal" if name == "pred" else "deterministic",
            KERNEL if name == "pred" else "numerical",
            model.identity.digest,
            "objective:native-parameter-forward-error",
            trainable="coefficients_q8" if name == "pred" else "frozen",
            update_rule=rule if name == "pred" else None,
            evaluation_profile=profile if name == "pred" else None,
            min_observations=64,
            budget=BUDGET,
            total_work_units=10000,
        )
        for name, model in models.items()
    )
    plan = PopulationPlan("native-parameter-owner", case, cells, max_plastic_cells=1)
    return source, models, plan, load


def image(owner):
    """Logical retained state, including attempts; SQLite file bytes may differ."""
    tables = (
        "cells",
        "intents",
        "attempts",
        "history",
        "checkpoints",
        "population_current",
        "population_partitions",
        "population_consumed",
        "population_sessions",
        "population_session_members",
    )
    return {
        table: [
            dict(row)
            for row in owner.db.execute(f"SELECT * FROM {table} ORDER BY rowid")
        ]
        for table in tables
    }


def retained_training(owner, load, source, case):
    """Read labels from the owner; join each row to its real source call receipt."""
    session = PopulationSessions(owner, load).resume("training-observations")
    saved, payload = session.snapshot, session.payload
    require(
        set(payload) == {"schema", "case", "protocol_digest", "external_observations"},
        "training request schema",
    )
    require(
        payload["schema"] == "hepta.native-external-state-observations.v1"
        and payload["case"] == case
        and payload["protocol_digest"] == digest(load.protocol),
        "training request provenance",
    )
    trajectory = payload["external_observations"]
    require(
        len(trajectory["rows"]) == 64 and trajectory["initial_state_q24"] == [0, 0],
        "complete fixed training trajectory",
    )
    require(
        trajectory["teacher_coefficients_q8"]
        == load.protocol["cases"][case]["training_teacher"]
        and trajectory["namespace"] == f"{load.protocol['namespace']}/{case}/train/0",
        "training teacher namespace",
    )
    binding = saved["bindings"]["pred"]
    require(
        binding["identity_digest"] == source.component_identity.digest
        and binding["logical_epoch"] == 0,
        "training request source identity",
    )
    expected_events = events(trajectory, binding["execution_binding"])
    part = session.partition("pred")
    references, previous = [], [0, 0]
    for index, (row, event) in enumerate(
        zip(trajectory["rows"], expected_events, strict=True)
    ):
        check_row(row)
        require(row["H"] == previous, "external state trajectory continuity")
        previous = row["Z"]
        request = f"observation:{index:03d}"
        raw = owner.db.execute(
            "SELECT * FROM intents WHERE partition=? AND request=?",
            (part.digest, request),
        ).fetchone()
        require(
            raw is not None
            and raw["status"] == "committed"
            and json.loads(raw["payload"]) == event,
            "training event was not actually committed",
        )
        receipt = json.loads(raw["receipt"])
        require(
            receipt["status"] == "committed"
            and receipt["state_applied"] is True
            and receipt["identity_digest"] == source.component_identity.digest
            and receipt["session"]
            == {
                "request_id": "training-observations",
                "session_digest": saved["session_digest"],
            },
            "training receipt lost its original request binding",
        )
        require(
            receipt["output"]["step_ticks_q8"] == row["T"]
            and receipt["output"]["available_us"] == event["event"]["available_us"],
            "source input time differs from observed transition",
        )
        references.append(
            {
                "partition": part.digest,
                "request": request,
                "payload_sha256": hashlib.sha256(raw["payload"].encode()).hexdigest(),
                "receipt_sha256": hashlib.sha256(raw["receipt"].encode()).hexdigest(),
            }
        )
    return {
        "schema": "hepta.native-owner-training-dataset.v1",
        "case": case,
        "session_digest": saved["session_digest"],
        "source_identity": source.component_identity.digest,
        "external_observations": trajectory,
        "committed_references": references,
    }


def check_manifest(dataset, manifest):
    require(
        type(manifest) is NativeObservationManifest
        and manifest.dataset == digest(dataset),
        "dataset is not the owner-retained observation payload",
    )
    rows = sorted(
        dataset["committed_references"],
        key=lambda row: (row["partition"], row["request"]),
    )
    require(
        [row.record() for row in manifest.rows] == rows,
        "candidate did not bind all owner-retained training rows",
    )


def version(owner, case):
    row = owner.db.execute(
        "SELECT * FROM population_current WHERE cell_id='pred'"
    ).fetchone()
    state = owner._cell(partition(case))
    return {
        "identity": digest(json.loads(row["identity"])),
        "logical_epoch": row["epoch"],
        "generation": state["generation"],
        "state": json.loads(state["state"]),
        "consumed": [
            list(row)
            for row in owner.db.execute(
                "SELECT partition,request FROM population_consumed ORDER BY partition,request"
            )
        ],
    }


def receipt_record(receipt, native, before):
    return {
        "receipt": receipt,
        "native_calls_before": before,
        "native_calls_after": native.calls,
        "native_calls_delta": native.calls - before,
    }
