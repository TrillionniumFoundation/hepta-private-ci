"""Readonly closed-bank recovery using the same original owner and run."""
from dataclasses import asdict

from .common import Meter, parse_canonical, digest
from .contract import (need, identifier, sha_field, SealedBank,
                       BANK_CAP, EDIT_CAP, MODEL_SNAPSHOT_CAP,
                       CONTROL_SNAPSHOT_CAP, EMISSION_CAP)
from .sources import sources
from .owner_query import transact
from .owner_validate import validate_view, decode_snapshot
from .evidence import checked_bindings, check_bank, make_receipt


def retain_owner_originals(observed, prefix, m):
    for row in observed["view"]["snapshots"]:
        cap = CONTROL_SNAPSHOT_CAP if row["process_id"] == "controller" else MODEL_SNAPSHOT_CAP
        m.record(prefix + "-snapshot-" + row["process_id"], row["payload"], cap)
    for row in observed["view"]["outbox"]:
        if row["emission"]:
            m.record(prefix + "-output-" + row["process_id"], row["emission"], EMISSION_CAP)


def readout_view(owner, registry, m):
    m.trace["owner_observation_tag"] = "preclose"
    def inspect(view):
        bindings = {k: asdict(v) for k, v in registry.bindings.items()}
        actual = validate_view(view, registry.request.run_id, registry.objective,
                               bindings, False, m)
        need(actual["control"]["source_generation"] == registry.request.expected_source_generation
             and actual["control"]["model_generation"] == registry.generation,
             "READOUT_SOURCE_GENERATION")
        retain_owner_originals(actual, "readout", m)
        return actual
    return transact(owner, registry.request.run_id, m, inspect)


def closed_view(owner, run, objective, generation, m):
    m.trace["owner_observation_tag"] = "postclose"
    def inspect(view):
        rows = [s for s in view["snapshots"] if s["process_id"] == "controller"]
        need(len(rows) == 1, "CLOSED_COORDINATOR_SNAPSHOT")
        control = decode_snapshot(rows[0], m)
        need(type(control) is dict and type(control.get("bank_json")) is str
             and type(control.get("edit_json")) is str
             and len(control["bank_json"]) <= BANK_CAP
             and len(control["edit_json"]) <= EDIT_CAP, "CLOSED_BANK_PAYLOAD")
        bank_raw, edit_raw = control["bank_json"].encode("ascii"), control["edit_json"].encode("ascii")
        m.trace["recovered_bank_raw"], m.trace["recovered_edit_raw"] = bank_raw, edit_raw
        bank = parse_canonical(bank_raw, BANK_CAP)
        bindings = checked_bindings(bank, objective, generation)
        actual = validate_view(view, run, objective, bindings, True, m, control)
        need(control["source_generation"] == generation
             and control["model_generation"] == bank["bank_generation"]
             and control["bank_sha256"] == digest(bank_raw), "CLOSED_BANK_SOURCE")
        validated = check_bank(bank_raw, edit_raw, run, objective, generation, actual, m)
        m.trace["validated_bank_document"] = validated
        m.trace["validated_bank_raw_identity"] = bank_raw
        m.trace["validated_edit_raw_identity"] = edit_raw
        retain_owner_originals(actual, "closed", m)
        receipt = make_receipt(bank_raw, edit_raw, actual, m)
        return SealedBank(bank_raw, edit_raw, receipt)
    return transact(owner, run, m, inspect)


def read_sealed_bank(owner, run_id, *, expected_objective, expected_source_generation,
                     owner_bytes_cap, work, trace):
    m = Meter(work, trace, (owner, run_id, expected_objective, expected_source_generation))
    try:
        def admit():
            need(type(owner_bytes_cap) is int and 1 <= owner_bytes_cap <= 2359296,
                 "PREDECLARED_OPTIMIZED_OWNER_BYTES")
            trace["owner_byte_limits"] = dict(postclose=owner_bytes_cap)
            identifier(run_id)
            sha_field(expected_objective)
            sha_field(expected_source_generation)
        m.step("request", 4096, admit)
        sources(expected_source_generation, m)
        value = closed_view(owner, run_id, expected_objective, expected_source_generation, m)
        sources(expected_source_generation, m)
        return m.finish(value)
    except BaseException as error:
        m.fail(error)
        raise
