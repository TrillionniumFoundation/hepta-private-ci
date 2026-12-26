"""Fresh-process cost verification only; never resume an old runtime owner."""
import pathlib
import sys
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).absolute().parent))
from fixture_support import ROSTER, MAX_OUTPUT, argument, boot, decode, read_pin, require, source_guard, write, process_identity, time_gate


def verify_case(case):
    import cost_ledger
    import ledger_schema
    from incremental_cost import VerifiedCostPrefix
    from phase_finalize import check_original_phases

    original_begin = decode(read_pin(case["original_begin"]))
    original_result = decode(read_pin(case["original_result"], 4 * 1048576))
    rows = decode(read_pin(case["read_back_rows"]))
    binding = decode(read_pin(case["binding"]))
    if case["expected_cold_status"] == "REFUSE_MISSING_COST":
        require(case["case"] == "missing_cost" and rows == [] and case["cost"] is None,
                "original missing-cost case, never invented rows")
        try:
            check_original_phases(case["unit_root"], rows, case["unit"])
        except (ValueError, OSError) as error:
            return {"case": case["case"], "status": "REFUSED_ORIGINAL_MISSING_COST",
                    "error": {"type": type(error).__name__, "message": str(error)},
                    "zero_cost_inference": False, "runtime_resume_authority": False}
        raise ValueError("cold empty cache erased an admitted original phase")
    projection = decode(read_pin(case["cost"], 8 * 1048576))
    require(rows == [projection["cost_record"]] and rows[0]["status"] == case["expected_cold_row_status"],
            "same original COST, status and exact row order")
    require(projection["original_phase_pin"] == case["original_result"]
            and rows[0]["receipt_sha256"] == case["original_result"]["sha256"]
            and original_result["original_before"] == original_begin["actual_before"]
            and original_result["original_resume_deadline_ns"] == original_begin["original_resume_deadline_ns"]
            and original_result["status"] == rows[0]["status"], "original terminal, admission and COST agree")
    check_original_phases(case["unit_root"], rows, case["unit"])
    prefix = VerifiedCostPrefix.from_originals(rows, ledger_schema, cost_ledger, binding, replay_only=True)
    require(prefix.final_compare_with_reference() == cost_ledger.audit(rows), "cold full-reference equality")
    if case["case"] in ("complete", "failed"):
        require(prefix.diagnostic_state()["prefix_identity"] == case["original_hot_state"]["prefix_identity"],
                "same ordered hot/cold prefix identity")
    try:
        prefix.require_binding(binding)
    except ValueError:
        pass
    else:
        raise ValueError("cold verification object gained live authority")
    try:
        check_original_phases(case["unit_root"], [], case["unit"])
    except (ValueError, OSError):
        pass
    else:
        raise ValueError("cold omitted retained original was accepted")
    return {"case": case["case"], "status": "ORIGINAL_COST_VERIFIED_ONLY",
            "original_row_status": rows[0]["status"], "prefix": prefix.diagnostic_state(),
            "all_fields_equal": True, "omitted_row_refused": True, "runtime_resume_authority": False}


def main():
    args, output, manifest, manifest_pin, go_pin, begin = boot("COLD_COST_METADATA_ONLY")
    import runtime_measure as measure
    results = []
    try:
        hot, hot_pin = argument(args.hot_result, args.hot_result_sha256)
        require(hot["schema"] == "hepta.cost-prefix.live-result.v1"
                and hot["status"] == "METADATA_SETTLEMENT_QUALIFIED_ONLY"
                and hot["source_manifest"] == manifest_pin
                and hot["process"] != process_identity(), "fresh process and same frozen live source")
        go = decode(read_pin(go_pin))
        require(go["original_hot_result"] == hot_pin, "fresh root GO binds exact hot result")
        cases = decode(read_pin(hot["cases"], 1024 * 1024))
        require([case["case"] for case in cases] == list(ROSTER), "entire fixed original hot roster")
        for case in cases:
            time_gate(begin)
            results.append(verify_case(case))
        source_guard(manifest)
        write(output / "CASES.json", results, 1024 * 1024)
        read_pin(hot_pin)
        read_pin(hot["cases"], 1024 * 1024)
        after = measure.snapshot(output, exclusive=True)
        require(after["retained_unit_output_bytes"] < MAX_OUTPUT - 65536, "finite metadata output")
        time_gate(begin)
        result = {"schema": "hepta.cost-prefix.cold-result.v1", "status": "COLD_COST_VERIFIED_ONLY",
                  "original_hot_result": hot_pin, "root_go": go_pin, "source_manifest": manifest_pin,
                  "cases": results, "process": process_identity(), "actual_before": begin, "actual_after": after,
                  "whole_observed_wall_ns": after["clock"]["monotonic_ns"] - begin["clock"]["monotonic_ns"],
                  "whole_observed_cost": measure.difference(begin, after),
                  "native_reader_model_calls": 0, "formal_payload_reads": 0, "automatic_retries": 0,
                  "cold_runtime_resume_authority": False, "scientific_completion_established": False,
                  "power_loss_directory_durability_established": False,
                  "startup_and_final_result_write_exit_require_original_external_runtime_receipt": True}
        selected = write(output / "RESULT.json", result)
        time_gate(begin)
        print(selected)
        return 0
    except BaseException:
        write(output / "FAILURE.json", {"schema": "hepta.cost-prefix.cold-failure.v1",
              "error": traceback.format_exc(), "completed_cases": results,
              "automatic_retries": 0, "scientific_completion_established": False}, 1024 * 1024)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
