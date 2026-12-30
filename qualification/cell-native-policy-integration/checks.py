"""Concrete original admission failures before the positive producer run."""

from dataclasses import asdict
from pathlib import Path
import sqlite3

import numpy as np

import producer
from producer import PolicyCellOwner, admit, components, part, protocol, require, write_json
from hepta_cells.component_types import PendingExecution


def admission_refusals(config, output):
    output = Path(output)
    parent = components(config, output)["mem"]
    identity, settings = parent.identity, protocol()
    with np.load(Path(config["artifact_root"]) / "TRAINING.npz", allow_pickle=False) as saved:
        data = {name: saved[name].copy() for name in ("cue", "goal")}
    cell, budget = parent._invocation_cell(), parent._cell.budget
    full = parent._invocation_cell()
    full._used_items = budget.max_total_items  # Isolated exhausted-cell fixture.
    cases = {
        "native_2048_update_proposal": lambda: admit(parent, data, {**settings, "epochs": 8, "maximum_parameter_updates": 2048}),
        "original_1025_step_admission": lambda: parent._pool._prepare(cell, list(data["cue"]), steps=1025),
        "original_batch_limit": lambda: parent._pool._prepare(cell, [data["cue"][0]] * (budget.max_items + 1)),
        "original_input_byte_limit": lambda: parent._pool._prepare(cell, [np.zeros(budget.max_input_bytes // 8 + 1)]),
        "original_cumulative_item_limit": lambda: parent._pool._prepare(full, [data["cue"][0]])}
    refusals = {}
    for name, attempt in cases.items():
        try:
            attempt()
        except ValueError as error:
            refusals[name] = str(error)
        else:
            raise ValueError("invalid admission accepted: " + name)
    negative = output / "negative_missing_observation"
    negative.mkdir()
    (negative / "TEACHER.json").write_bytes((output / "TEACHER.json").read_bytes())
    with sqlite3.connect(output / "owner.sqlite") as source, sqlite3.connect(negative / "owner.sqlite") as copy:
        source.backup(copy)
        copy.execute("DELETE FROM intents WHERE partition=? AND request='train:000'", (part("mem").digest,))
        copy.commit()
    # Instrument only this negative run's constructor boundary. Any attempt to
    # load/call native arithmetic fails the check, rather than executing it.
    reached, original = [], producer.NativeHead

    def forbidden_native(*args):
        reached.append(True)
        raise ValueError("missing-observation case reached native loading")

    owner = PolicyCellOwner(negative / "owner.sqlite")
    try:
        producer.NativeHead = forbidden_native
        learn = components(config, negative)["learn"]
        try:
            owner.step(part("learn"), learn, "negative:missing", {"cell": "mem"})
        except PendingExecution as error:
            require(error.__cause__ is not None and "observation" in str(error.__cause__), "negative invocation failed for another reason")
            missing = {"error": str(error), "cause": str(error.__cause__), "native_constructor_calls": len(reached),
                       "intent_status": owner.db.execute("SELECT status FROM intents WHERE request='negative:missing'").fetchone()[0]}
        else:
            raise ValueError("producer accepted a missing original observation")
        require(not reached and missing["intent_status"] == "pending", "failed producer executed native code or falsely settled")
    finally:
        producer.NativeHead = original
        owner.close()
    require(parent.identity == identity and not np.any(parent._cell.head.first) and not np.any(parent._cell.head.bias), "refusals mutated parent")
    write_json(output / "ADMISSION_REFUSALS.json", {"budget": asdict(budget), "refusals": refusals,
        "missing_observation": missing, "parent_unchanged": True, "negative_native_calls": 0,
        "negative_constructor_instrumentation_only": True, "isolated_negative_database": str(negative)})
