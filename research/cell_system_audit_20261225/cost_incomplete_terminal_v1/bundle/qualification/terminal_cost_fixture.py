"""Finite real incomplete-terminal qualification; no science, models or children."""
import argparse
import os
import pathlib
import sys
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).absolute().parent))
from fixture_support import ROOT, LIMIT_NS, MAX_OUTPUT, argument, checked, read_pin
from fixture_support import require, write, source_guard, process_identity, time_gate

ROSTER = ["complete_metadata", "failed_metadata", "incomplete_terminal"]


class DeliberateMetadataFailure(RuntimeError):
    pass


def boot():
    parser = argparse.ArgumentParser()
    for name in ("manifest", "manifest-sha256", "runtime-contract", "runtime-contract-sha256",
                 "go", "go-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode
            and sys.pycache_prefix == "/dev/null", "actual isolated original entry")
    manifest, manifest_pin = argument(args.manifest, args.manifest_sha256)
    go, go_pin = argument(args.go, args.go_sha256)
    _, contract_pin = argument(args.runtime_contract, args.runtime_contract_sha256)
    require(go["schema"] == "hepta.cost-prefix.terminal-go.v1" and go["decision"] == "GO_ONCE"
            and go["operation"] == "TERMINAL_METADATA_ONLY"
            and go["source_manifest"] == manifest_pin and go["runtime_contract"] == contract_pin
            and go["output_directory"] == args.output and go["case_roster"] == ROSTER
            and go["maximum_metadata_phases"] == 2 and go["expected_terminal_return_code"] == 1
            and go["native_reader_model_calls"] == 0 and go["formal_payload_reads"] == 0
            and go["automatic_retries"] == 0 and go["internal_limit_ns"] == LIMIT_NS,
            "exact separately scoped incomplete-terminal GO")
    read_pin(go["interpreter"], 128 * 1048576)
    require(os.path.samefile(sys.executable, go["interpreter"]["path"]), "actual original interpreter")
    source_guard(manifest)
    output = checked(args.output)
    require(not output.exists() and output.parent.is_dir(), "create-only qualification output")
    output.mkdir(mode=0o700)
    sys.path.insert(0, str(ROOT / "source"))
    import runtime_owner
    import runtime_measure as measure
    write(output / "BOOT_INTENT.json", {"source_manifest": manifest_pin, "root_go": go_pin,
          "runtime_contract": contract_pin, "status": "OWNER_ADMISSION_PENDING",
          "startup_cpu_or_physical_IO_bytes": None, "external_runtime_receipt_required": True})
    try:
        runtime_owner.configure(contract_pin)
        begin = measure.snapshot(output, exclusive=True)
        write(output / "BEGIN.json", {"source_manifest": manifest_pin, "root_go": go_pin,
              "runtime_contract": contract_pin, "actual_before": begin,
              "process": process_identity(), "native_reader_model_calls": 0,
              "formal_payload_reads": 0, "automatic_retries": 0})
    except BaseException:
        write(output / "BOOT_FAILURE.json", {"error": traceback.format_exc(),
              "runtime_qualification_established": False, "unobserved_cost_is_not_zero": True,
              "external_runtime_receipt_required": True, "automatic_retries": 0})
        raise
    return output, manifest, manifest_pin, go_pin, begin


def settle_and_terminate(output, manifest_pin, go_pin, begin):
    import bindings as io
    import cost_ledger
    import ledger_schema
    import runtime_measure as measure
    import study_terminal
    from incremental_cost import VerifiedCostPrefix, binding_for
    from phase import WorkFailure
    from phase_finalize import check_original_phases
    from session_runtime import UnitSession
    from unit_envelope import EnvelopeBook

    study = output / "study"
    study.mkdir()
    (study / "units").mkdir()
    unit_root = study / "units" / "fixture"
    unit_root.mkdir()
    transport = study / "transport"
    transport.mkdir()
    config = {"source_manifest": manifest_pin, "metadata_qualification_only": True}
    config_pin = io.put_json(study / "CONFIG.json", config, 65536)
    book = EnvelopeBook(study)
    prior = {"schema": "hepta.cost-prefix.actual-terminal-setup.v1",
             "actual_before": begin, "actual_after": book.last,
             "active_ns": book.last["clock"]["monotonic_ns"] - begin["clock"]["monotonic_ns"],
             "measured": measure.difference(begin, book.last),
             "source_manifest": manifest_pin, "root_go": go_pin,
             "startup_before_first_sample_requires_external_runtime_receipt": True,
             "physical_bytes_written": None, "model_or_native_calls": 0}
    book.bind_prior(prior)
    prior_pin = io.put_json(study / "ACTUAL_SETUP.json", prior, 65536)
    envelope = book.begin(io.ARMS[0], io.SEEDS[0], unit_root, "metadata-only")
    prefix = VerifiedCostPrefix.from_originals([], ledger_schema, cost_ledger,
        binding_for(study, config_pin, go_pin, manifest_pin, envelope["before"]))
    session = UnitSession(arm=io.ARMS[0], seed=io.SEEDS[0], unit_root=unit_root,
        transport_root=transport, source_root=ROOT, config_pin=config_pin, go_pin=go_pin,
        config=config, references={"ledger_schema": ledger_schema}, records=prefix, envelope=envelope)

    def complete(phase):
        phase.receipts.append(io.put_json(phase.root / "PAYLOAD.json", {
            "schema": "hepta.cost-prefix.terminal-metadata.v1", "case": "complete_metadata",
            "native_reader_model_calls": 0, "formal_payload_reads": 0}, 65536))
        return "metadata completed"

    def fail(phase):
        phase.receipts.append(io.put_json(phase.root / "PAYLOAD.json", {
            "schema": "hepta.cost-prefix.terminal-metadata.v1", "case": "failed_metadata",
            "native_reader_model_calls": 0, "formal_payload_reads": 0}, 65536))
        raise DeliberateMetadataFailure("intentional retained qualification metadata failure")

    session.host("terminal_fixture.complete", 0, "retention", complete)
    time_gate(begin)
    caught = None
    try:
        session.host("terminal_fixture.failed", 0, "retention", fail)
    except WorkFailure as error:
        caught = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    require(caught is not None and session.stopped and session.inflight is None,
            "actual failed phase is retained and settled")
    rows = prefix.snapshot()
    require(len(rows) == 2 and [row["status"] for row in rows] == ["COMPLETE", "FAILED"],
            "exact original metadata phase order and failure")
    require(all(row["counts"][key] == {"reserved": 0, "lower": 0, "upper": 0, "exact": 0}
                for row in rows for key in ("reader_calls", "native_calls")), "zero numerical dispatch")
    require(prefix.final_compare_with_reference() == cost_ledger.audit(rows), "entire original cost equality")
    check_original_phases(unit_root, prefix, session.identity)
    envelope_receipt = book.close(session, "metadata-only", lambda: io.put_json(
        study / "ORIGINAL_EXPECTED_FAILURE.json", caught, 65536))
    require(len(book.used) == 1 and len(book.events) == 1 and book.active is None
            and not book.unresolved_owner_tail, "one actual settled unit envelope only")
    time_gate(begin)
    # Run the real terminal function with the actual partial study and its error.
    # Its INCOMPLETE documents and return code are never normalized to success.
    returned = study_terminal.retain(study, book=book, records=prefix, chain=None,
        modules={"ledger_schema": ledger_schema, "cost_ledger": cost_ledger},
        error="QUALIFICATION_ONLY_NO_SCIENTIFIC_STUDY\n" + caught["traceback"],
        config_pin=config_pin, go_pin=go_pin, source_manifest=manifest_pin)
    require(returned == 1, "original incomplete terminal return is preserved")
    terminal_pin = io.pin(study / "CONTROLLER_TERMINAL.json", 8192)
    terminal = io.decode(io.pinned(terminal_pin, 8192))
    scientific = io.decode(io.pinned(terminal["scientific_result"], 16 * 1048576))
    cost_rows = io.decode(io.pinned(scientific["cost_records"], 64 * 1048576))
    events = io.decode(io.pinned(scientific["chain_events"], 64 * 1048576))
    gross = io.decode(io.pinned(terminal["gross_cost"], 16 * 1048576))
    measured = io.decode(io.pinned(terminal["observed_measurement"], 65536))
    require(terminal["status"] == "RETURNED_INCOMPLETE"
            and terminal["gross_plus_shared_science_budget_within"] is False
            and terminal["outer_authoritative_exit_zero_required"] is True
            and scientific["status"] == "INCOMPLETE" and scientific["structural_report"] is None
            and cost_rows == rows and events == []
            and scientific["cost_report"] == prefix.final_compare_with_reference(),
            "original incomplete status, failure and complete cost survive terminal retention")
    require(len(gross["all_unit_budgets"]) == 1 and gross["unit_envelopes"] == [envelope_receipt]
            and gross["prior_shared_costs"] == prior and gross["cold_study_restart_supported"] is False
            and measured["counts"] == {"Reader": 0, "native": 0, "model": 0, "selection": 0}
            and measured["physical_write_bytes"] is None, "actual original gross and measurement scope")
    return {"original_terminal_return_code": returned, "original_controller_terminal": terminal_pin,
            "original_scientific_result": terminal["scientific_result"],
            "original_gross_cost": terminal["gross_cost"], "original_cost_records": scientific["cost_records"],
            "actual_setup": prior_pin, "original_expected_failure": caught,
            "actual_unit_envelopes": 1, "actual_metadata_phases": 2,
            "complete_scientific_terminal_qualified": False, "driver_qualified": False,
            "invocations_assemble_qualified": False, "cold_runtime_resume_authority": False}


def main():
    output, manifest, manifest_pin, go_pin, begin = boot()
    import runtime_measure as measure
    try:
        evidence = settle_and_terminate(output, manifest_pin, go_pin, begin)
        source_guard(manifest)
        evidence_pin = write(output / "TERMINAL_PATH_EVIDENCE.json", evidence, 1048576)
        after = measure.snapshot(output, exclusive=True)
        require(after["retained_unit_output_bytes"] < MAX_OUTPUT - 65536, "bounded retained metadata")
        time_gate(begin)
        result = {"schema": "hepta.cost-prefix.terminal-qualification-result.v1",
                  "status": "INCOMPLETE_TERMINAL_PATH_QUALIFIED_ONLY", "evidence": evidence_pin,
                  "source_manifest": manifest_pin, "root_go": go_pin, "process": process_identity(),
                  "actual_before": begin, "actual_after": after,
                  "whole_observed_wall_ns": after["clock"]["monotonic_ns"] - begin["clock"]["monotonic_ns"],
                  "whole_observed_cost": measure.difference(begin, after),
                  "original_scientific_terminal_return_code": 1,
                  "original_scientific_status": "INCOMPLETE", "native_reader_model_calls": 0,
                  "formal_payload_reads": 0, "automatic_retries": 0,
                  "scientific_completion_established": False, "complete_terminal_path_qualified": False,
                  "invocations_assemble_qualified": False, "study_driver_qualified": False,
                  "startup_and_final_result_write_exit_require_original_external_runtime_receipt": True}
        selected = write(output / "RESULT.json", result)
        time_gate(begin)
        print(selected)
        return 0
    except BaseException:
        write(output / "FAILURE.json", {"schema": "hepta.cost-prefix.terminal-qualification-failure.v1",
              "error": traceback.format_exc(), "source_manifest": manifest_pin, "root_go": go_pin,
              "automatic_retries": 0, "scientific_completion_established": False,
              "original_error_and_unknown_cost_must_not_be_discarded": True}, 1048576)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
