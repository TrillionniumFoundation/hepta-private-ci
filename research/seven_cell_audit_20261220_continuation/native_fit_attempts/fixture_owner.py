"""Real seven-role owner with one native PRED and the bounded LEARN port."""

import hashlib
import json
import sqlite3
from dataclasses import asdict

from fixture_artifacts import require
from hepta_cells.component_types import Budget, Partition, digest
from hepta_cells.deterministic import NumericAlgorithm
from hepta_cells.lifecycle import CellOwner
from hepta_cells.native_fit_attempts import NativeParameterLearningPort
from hepta_cells.native_temporal_parameters import KERNEL, NativeTemporalParameters
from hepta_cells.parameterized_native_temporal import (
    ParameterizedNativeTemporalComponent,
)
from hepta_cells.population import LINEAGES, CellSpec, PopulationPlan
from hepta_cells.population_session import PopulationSessions
from hepta_cells.stem_contract import TimeContract

BUDGET = Budget(max_work_units=1, max_elapsed_ms=60000)


def partition(case, cell="pred"):
    return Partition("native-fit-attempts", case, cell, "management")


def image(owner):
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
        "native_fit_requests",
    )
    return {
        table: [
            dict(row)
            for row in owner.db.execute(f"SELECT * FROM {table} ORDER BY rowid")
        ]
        for table in tables
    }


def backup(owner, path):
    require(not path.exists(), "immutable database snapshot already exists")
    target = sqlite3.connect(str(path))
    try:
        owner.db.backup(target)
    finally:
        target.close()


class Managed:
    def __init__(self, directory, protocol, case, forward, estimator, fresh):
        self.directory, self.protocol, self.case = directory, protocol, case
        self.forward = forward
        self.port = NativeParameterLearningPort(estimator, partition(case, "learn"))
        self.source = NativeTemporalParameters(
            "source:fit:" + case,
            1,
            forward.library_sha256,
            *protocol["cases"][case]["source"],
            512000,
            256000,
        )
        self.models = {
            name.lower(): self.load(
                partition(case, name.lower()), {"bundle": self.source.record()}
            )
            for name in LINEAGES
        }
        cells = []
        for name, model in self.models.items():
            pred, learn = name == "pred", name == "learn"
            cells.append(
                CellSpec(
                    name,
                    name.upper(),
                    "stateful_temporal" if pred else "deterministic",
                    KERNEL if pred else "tool_wrapper" if learn else "numerical",
                    model.identity.digest,
                    "objective:native-fit-attempts",
                    trainable="coefficients_q8" if pred else "frozen",
                    update_rule=self.port.method_digest if pred else None,
                    evaluation_profile=digest(protocol["evaluation"]) if pred else None,
                    min_observations=64,
                    budget=Budget(
                        max_work_units=512, max_input_bytes=16384, max_elapsed_ms=60000
                    )
                    if learn
                    else BUDGET,
                    total_work_units=100000,
                )
            )
        plan = PopulationPlan(
            "native-fit-attempts", case, tuple(cells), max_plastic_cells=1
        )
        self.owner = CellOwner(
            directory / "owner.sqlite", population=plan if fresh else None
        )
        require(
            self.owner.population_plan.record() == plan.record(),
            "cold owner population differs",
        )
        if fresh:
            for spec in plan.cells:
                self.owner.create(
                    partition(case, spec.cell_id),
                    self.models[spec.cell_id],
                    budget=spec.budget,
                    total_work_units=spec.total_work_units,
                )
        self.port.attach(self.owner)
        self.sessions = PopulationSessions(self.owner, self.load)

    def load(self, part, binding):
        if part.cell_id == "learn":
            return self.port.cell
        if part.cell_id != "pred":
            return NumericAlgorithm("dot", digest(["frozen-placeholder", part.cell_id]))
        parameters = NativeTemporalParameters.from_record(binding["bundle"])
        saved = binding.get("execution_binding")
        if saved is None:
            contract = TimeContract(
                2,
                "clock:native-fit-attempts",
                "availability",
                "boot:" + self.case,
                512000,
            )
            start = 1_000_000 + int(
                hashlib.sha256(part.run_id.encode()).hexdigest()[:8], 16
            )
        else:
            contract, start = TimeContract(**saved["contract"]), saved["start_us"]
        return ParameterizedNativeTemporalComponent(
            self.forward, "pred", parameters, part.run_id, contract, start
        )

    def observe(self, data, trajectory, request):
        payload = {
            "schema": "hepta.native-external-state-observations.v1",
            "case": self.case,
            "protocol_digest": digest(self.protocol),
            "external_observations": trajectory,
        }
        session = self.sessions.open(request, payload)
        binding = session.snapshot["bindings"]["pred"]["execution_binding"]
        receipts = [
            session.step("pred", f"observation:{index:03d}", event)
            for index, event in enumerate(data.events(trajectory, binding))
        ]
        return {
            "snapshot": session.snapshot,
            "receipts": receipts,
            "partition": asdict(session.partition("pred")),
        }

    def state(self):
        current = dict(
            self.owner.db.execute(
                "SELECT * FROM population_current WHERE cell_id='pred'"
            ).fetchone()
        )
        return {
            "pred": dict(self.owner._cell(partition(self.case))),
            "learn": dict(self.owner._cell(partition(self.case, "learn"))),
            "current": current,
            "consumed": [
                dict(row)
                for row in self.owner.db.execute(
                    "SELECT * FROM population_consumed ORDER BY rowid"
                )
            ],
            "jobs": [
                dict(row)
                for row in self.owner.db.execute(
                    "SELECT * FROM native_fit_requests ORDER BY rowid"
                )
            ],
        }

    def verify_no_adoption(self, expected_observations):
        state = self.state()
        require(
            state["pred"]["generation"] == state["current"]["epoch"] == 0
            and not state["consumed"],
            "fit or rejected admission changed deployed state",
        )
        require(
            json.loads(state["current"]["identity"])
            == asdict(self.source.component_identity),
            "source was replaced",
        )
        available = self.owner._population.observations(
            "pred", self.source.component_identity, 0
        )
        require(
            len(available) == expected_observations,
            "unused original observations changed",
        )
        return state


class ConnectionFault:
    """An explicit transport failure; the native estimator itself is unchanged."""

    def __init__(self, port, mode):
        self.port, self.mode, self.used = port, mode, False

    def invoke(self, invocation):
        if not self.used and self.mode == "before":
            self.used = True
            raise ConnectionError("fixture: before original native fitting port")
        reply = self.port.invoke(invocation)
        if not self.used and self.mode == "lost-ack":
            self.used = True
            raise ConnectionError(
                "fixture: original native reply retained; acknowledgement lost"
            )
        return reply

    def readback(self, invocation):
        return self.port.readback(invocation)
