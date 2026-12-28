"""Four real metadata settlements. Fault injection never supplies measurements."""
import pathlib
import sys
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).absolute().parent))
from fixture_support import ROOT, ROSTER, MAX_OUTPUT, boot, require, write, source_guard, process_identity, time_gate


class DeliberateMetadataFailure(RuntimeError):
    pass


def blocked_query(prefix):
    try:
        prefix.report()
    except ValueError:
        return True
    return False


def run_case(output, name, manifest_pin, go_pin):
    import bindings as io
    import cost_ledger
    import ledger_schema
    import runtime_measure as measure
    from incremental_cost import VerifiedCostPrefix, binding_for
    from session_runtime import UnitSession
    from phase import WorkFailure
    from phase_finalize import check_original_phases

    case = output / name
    case.mkdir()
    units, transport = case / "units", case / "transport"
    units.mkdir()
    transport.mkdir()
    unit_root = units / "fixture"
    unit_root.mkdir()
    config = {"source_manifest": manifest_pin, "metadata_qualification_only": True}
    config_pin = io.put_json(case / "CONFIG.json", config, 65536)
    before = measure.snapshot(unit_root, exclusive=True)
    identity = io.unit(io.ARMS[0], io.SEEDS[0])
    envelope = {"unit": identity, "original_used_ns": 0, "before": before,
                "deadline_ns": before["clock"]["monotonic_ns"] + io.MAX_ACTIVE_NS}
    binding = binding_for(case, config_pin, go_pin, manifest_pin, before)
    prefix = VerifiedCostPrefix.from_originals([], ledger_schema, cost_ledger, binding)
    session = UnitSession(arm=io.ARMS[0], seed=io.SEEDS[0], unit_root=unit_root,
                          transport_root=transport, source_root=ROOT, config_pin=config_pin,
                          go_pin=go_pin, config=config, references={"ledger_schema": ledger_schema},
                          records=prefix, envelope=envelope)
    original_commit = prefix.commit_after_cost_retained
    fault_observations = []

    def interrupt_after_retention(ticket, witness):
        witness.verify()
        require(witness.kind == "NEW_COST_AFTER_FILE_FSYNC", "real file-fsync witness before fault")
        io.pinned(witness.pin())
        fault_observations.append({"kind": witness.kind, "cost": witness.pin()})
        raise DeliberateMetadataFailure("injected interruption before in-memory commit")

    def metadata(phase):
        phase.receipts.append(io.put_json(phase.root / "PAYLOAD.json", {
            "schema": "hepta.cost-prefix.metadata-payload.v1", "case": name,
            "native_reader_model_calls": 0, "formal_payload_reads": 0}, 65536))
        if name == "failed":
            raise DeliberateMetadataFailure("retained original metadata failure")
        if name == "missing_cost":
            # Actual create-only write must fail; retain the obstructing directory.
            (phase.root / "COST_PROJECTION.json").mkdir()
        return name

    if name == "retained_uncommitted":
        prefix.commit_after_cost_retained = interrupt_after_retention
    caught = None
    try:
        session.host("cost_fixture." + name, 0, "retention", metadata)
    except (WorkFailure, DeliberateMetadataFailure, OSError) as error:
        caught = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        prefix.commit_after_cost_retained = original_commit
    phase_root = unit_root / ("phase.a4.a0.s0.cost_fixture." + name)
    original_begin = io.pin(phase_root / "PHASE_BEGIN.json", 65536)
    original_result = io.pin(phase_root / "ORIGINAL_PHASE_RESULT.json", 4 * 1048576)
    rows, cost_pin = [], None
    if name != "missing_cost":
        cost_pin = io.pin(phase_root / "COST_PROJECTION.json", 8 * 1048576)
        rows = [io.decode(io.pinned(cost_pin))["cost_record"]]
        require(all(row["counts"][key] == {"reserved": 0, "lower": 0, "upper": 0, "exact": 0}
                    for row in rows for key in ("reader_calls", "native_calls")), "no numerical calls")
    if name in ("complete", "failed"):
        require((caught is None) == (name == "complete"), "actual expected host outcome")
        require(prefix.snapshot() == rows and len(prefix) == 1, "actual retained append committed")
        require(rows[0]["status"] == ("COMPLETE" if name == "complete" else "FAILED"),
                "original failure remains FAILED")
        require(prefix.final_compare_with_reference() == cost_ledger.audit(rows), "whole reference equality")
        check_original_phases(unit_root, prefix, identity)
        require(session.stopped == (name == "failed"), "original stopped state")
    else:
        require(caught is not None and len(prefix) == 0 and session.stopped and session.inflight,
                "failed settlement retains inflight admission")
        require(prefix.diagnostic_state()["uncommitted_append"] and blocked_query(prefix),
                "pending original cannot become a zero-cost usable cache")
        if name == "retained_uncommitted":
            require(fault_observations and rows[0]["status"] == "COMPLETE", "complete cost precedes commit fault")
            check_original_phases(unit_root, rows, identity)
        else:
            try:
                check_original_phases(unit_root, [], identity)
            except (ValueError, OSError):
                pass
            else:
                raise ValueError("missing original COST unexpectedly accepted")
    record_pin = io.put_json(case / "READ_BACK_ROWS.json", rows, 65536)
    state = prefix.diagnostic_state()
    binding_pin = io.put_json(case / "BINDING.json", binding, 65536)
    # This sample includes actual COST writes, readbacks, commit and evidence writes.
    after = measure.snapshot(unit_root, exclusive=True)
    return {"case": name, "unit_root": str(unit_root), "unit": identity,
            "original_begin": original_begin, "original_result": original_result, "cost": cost_pin,
            "read_back_rows": record_pin, "binding": binding_pin, "original_hot_state": state,
            "actual_error": caught, "injected_fault_observations": fault_observations,
            "actual_before": before, "actual_after_cost_and_commit": after,
            "whole_case_wall_ns": after["clock"]["monotonic_ns"] - before["clock"]["monotonic_ns"],
            "whole_case_measurement": measure.difference(before, after),
            "expected_cold_status": "REFUSE_MISSING_COST" if name == "missing_cost" else "VERIFY_ORIGINALS",
            "expected_cold_row_status": None if not rows else rows[0]["status"],
            "cold_runtime_resume_authority": False}


def main():
    args, output, manifest, manifest_pin, go_pin, begin = boot("LIVE_COST_METADATA_ONLY")
    import runtime_measure as measure
    cases = []
    try:
        for name in ROSTER:
            time_gate(begin)
            cases.append(run_case(output, name, manifest_pin, go_pin))
        source_guard(manifest)
        cases_pin = write(output / "CASES.json", cases, 1024 * 1024)
        write(output / "END_BEFORE_FINAL_SAMPLE.json", {"cases": cases_pin, "root_go": go_pin})
        after = measure.snapshot(output, exclusive=True)
        require(after["retained_unit_output_bytes"] < MAX_OUTPUT - 65536, "finite metadata retained output")
        time_gate(begin)
        result = {"schema": "hepta.cost-prefix.live-result.v1", "status": "METADATA_SETTLEMENT_QUALIFIED_ONLY",
                  "source_manifest": manifest_pin, "root_go": go_pin, "cases": cases_pin,
                  "process": process_identity(), "actual_before": begin, "actual_after": after,
                  "whole_observed_wall_ns": after["clock"]["monotonic_ns"] - begin["clock"]["monotonic_ns"],
                  "whole_observed_cost": measure.difference(begin, after),
                  "all_original_errors_retained": True, "native_reader_model_calls": 0,
                  "formal_payload_reads": 0, "automatic_retries": 0,
                  "actual_unknown_pid_boundary_exercised": False,
                  "fresh_process_cold_verification_established": False,
                  "cold_runtime_resume_authority": False, "scientific_completion_established": False,
                  "power_loss_directory_durability_established": False,
                  "startup_and_final_result_write_exit_require_original_external_runtime_receipt": True}
        selected = write(output / "RESULT.json", result)
        time_gate(begin)
        print(selected)
        return 0
    except BaseException:
        write(output / "FAILURE.json", {"schema": "hepta.cost-prefix.live-failure.v1",
              "error": traceback.format_exc(), "completed_cases": cases,
              "automatic_retries": 0, "scientific_completion_established": False}, 1024 * 1024)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
