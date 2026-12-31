"""Eight new binding/orchestration groups; all state handles are explicit mock objects."""
import argparse
import copy
import json
import os
from pathlib import Path
import resource
import sys
import time
from unittest.mock import patch

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import handle_actual_common as common
import handle_actual_bindings as bindings
import handle_actual_documents as documents
import handle_actual_engine as engine
import handle_actual_operations as operations
import handle_actual_process as process
import handle_actual_test_support as fixtures


def check(condition, text):
    if not condition:
        raise AssertionError(text)


def run_all(directory, source_sha):
    result = {"schema": "hepta.verified-handles.actual-adapter-controls.v1",
        "source_review_sha256": source_sha, "attempted": 0, "passed": 0,
        "cases": [], "mock_runs": [], "engine_failure_records": [], "cli_children": [],
        "expected_function_rejections": 0, "actual_private_JSON_parses": 0,
        "real_Arena_API_calls": 0, "NPZ_reads": 0, "model_forwards": 0, "optimizer_calls": 0,
        "old_qualification_suites_rerun": 0, "actual_runs": 0, "binary_codec_calls": 0}

    def reject(function):
        try:
            function()
        except common.BindingError:
            result["expected_function_rejections"] += 1
        else:
            raise AssertionError("expected BindingError was not raised")

    def profile_gates():
        good = fixtures.profile_fixture(directory)
        bindings.validate_profile(good)
        for key in ("pin", "capacity", "archive"):
            bad = copy.deepcopy(good)
            if key == "pin":
                bad["records"]["forward_input"]["sha256"] = "0" * 64
            elif key == "capacity":
                bad["arena_limits"]["max_states"] += 1
            else:
                bad["historical_archive_sha256"] = "0" * 64
            reject(lambda: bindings.validate_profile(bad))
        probe = directory / "bounded_probe.bin"
        probe.write_bytes(b"12345")
        reads = {}
        reject(lambda: common.read_bytes(probe, 4, reads, "synthetic_cap_probe"))
        check(reads["instrumented_file_bytes_returned"] == 5 and
              reads.get("file_reads_completed", 0) == 0, "cap-plus-one byte charged on rejection")
        result["bounded_read_probe"] = reads

    def metadata_gates():
        docs, profile, records, sha = fixtures.metadata_fixture(directory)
        with patch.object(bindings, "CONTEXT_SHA", sha):
            bindings.metadata_contract(docs, profile, records)
            for key in ("context", "seal", "qualification"):
                bad = copy.deepcopy(docs)
                if key == "context":
                    bad["context_metadata"]["domain"][1] = ["2", "1"]
                elif key == "seal":
                    bad["wire_seal"]["files"][0]["sha256"] = "0" * 64
                else:
                    bad["qualified_controls"]["passed"] = 11
                reject(lambda: bindings.metadata_contract(bad, profile, records))

    def private_plan_gates():
        docs, raw, context = fixtures.tiny_fixture()
        bundle = documents.document_contract(docs, raw, context)
        check(len(bundle["message_bytes"]) == 5, "tiny valid fixed plan")
        for key in ("repeat", "initial", "origin"):
            bad = copy.deepcopy(docs)
            if key == "repeat":
                bad["forward_input"]["operations"][4]["message"] = copy.deepcopy(
                    bad["forward_input"]["operations"][1]["message"])
            elif key == "initial":
                bad["forward_input"]["initial_state"]["additions"] = [copy.deepcopy(
                    bad["expected_full"]["additions"][0])]
            else:
                bad["forward_input"]["operations"][0]["message"]["payload"]["origin"] = "other"
            reject(lambda: documents.document_contract(bad, raw, context))

    def metadata_before_private():
        for kind in ("source", "metadata"):
            work = directory / ("gate_" + kind); work.mkdir()
            profile, unused = fixtures.write_engine_fixture(work)
            if kind == "source":
                Path(profile["records"]["wire_public"]["path"]).write_bytes(b"!")

            def fail_metadata(*unused):
                raise common.BindingError("synthetic public metadata failure")

            observed = engine.initial_result()
            unchanged_profile = copy.deepcopy(profile)
            with patch.object(bindings, "metadata_contract", fail_metadata):
                engine.execute_profile(profile, {}, work, observed)
            check(profile == unchanged_profile, "binding scans must not mutate file records")
            check(observed["status"] == "failed" and not observed["private_binding_reads_started"],
                  "metadata-first rejection")
            check(not observed["api_calls"] and
                  observed["JSON_parses"].get("private_input", {"attempted": 0})["attempted"] == 0,
                  "no private parse or Arena use")
            private_paths = {profile["records"][k]["path"] for k in
                             ("forward_input", "withdrawal_input", "expected_full", "expected_withdrawn")}
            check(all(x["path"] not in private_paths for x in observed["file_events"]),
                  "no private bytes read before gate")
            result["engine_failure_records"].append(observed)

    def mock_fixed_sequence():
        docs, raw, context = fixtures.tiny_fixture()
        bundle = documents.document_contract(docs, raw, context)
        work = directory / "mock_success"; work.mkdir()
        observed = engine.initial_result()
        operations.run_sequence(bundle, fixtures.MockRuntime(), work, observed)
        check(observed["api_counts"] == {k: {"attempted": n, "completed": n}
              for k, n in operations.EXPECTED_API.items()}, "mock fixed counts")
        check(len(observed["comparisons"]) == 13 and
              sum(x["method"] == "state_projection" for x in observed["comparisons"]) == 5,
              "five state projections, not binary decodes")
        check(observed["apply_cost_by_semantics"]["same_parent_duplicate"]["calls"] == 3 and
              observed["apply_cost_by_semantics"]["changed_original_assemble"]["calls"] == 9,
              "mock duplicate/changed paths")
        result["mock_runs"].append({"kind": "synthetic_mock_success", "result": observed})

    def late_partial_failure():
        docs, raw, context = fixtures.tiny_fixture()
        bundle = documents.document_contract(docs, raw, context)
        work = directory / "mock_failure"; work.mkdir()
        observed = engine.initial_result()
        try:
            operations.run_sequence(bundle, fixtures.MockRuntime(fail_apply=5), work, observed)
        except RuntimeError as error:
            check(str(error) == "synthetic late apply failure", "injected error identity")
        else:
            raise AssertionError("late callback must fail")
        check(observed["api_counts"]["apply"] == {"attempted": 5, "completed": 4},
              "partial apply counts preserved")
        check(observed["api_counts"]["close"] == {"attempted": 1, "completed": 1} and
              not observed["operation_sequence_completed"], "finally close without completion")
        failed = [x for x in observed["api_calls"] if x["family"] == "apply"][-1]
        check(failed["trace"]["legacy_calls"][0]["work"]["units_attempted"] == 7 and
              not failed["completed"] and failed["wall_seconds"] >= 0, "caller-owned failure trace")
        result["mock_runs"].append({"kind": "synthetic_mock_late_failure", "result": observed})

    def final_multi_error():
        work = directory / "after_mismatch"; work.mkdir()
        profile, unused = fixtures.write_engine_fixture(work)

        def mutate_and_fail(*unused):
            for key in ("wire_public", "wire_seal"):
                Path(profile["records"][key]["path"]).write_bytes(b"!")
            raise common.BindingError("synthetic metadata failure after file changes")

        observed = engine.initial_result()
        with patch.object(bindings, "metadata_contract", mutate_and_fail):
            engine.execute_profile(profile, {}, work, observed)
        check(set(observed["binding_errors_after"]) == {"wire_public", "wire_seal"} and
              not observed["all_bound_bytes_unchanged"] and observed["status"] == "failed",
              "both final identity failures retained")
        check(not observed["private_binding_reads_started"], "no private work in final-scan control")
        result["engine_failure_records"].append(observed)

    def isolated_cli_gates():
        invalid = directory / "INVALID_FREEZE.json"; invalid.write_bytes(b"{}\n")
        frozen_sha = common.digest(invalid.read_bytes())
        target = directory / "cli_out"
        cleanup = process.load_cleanup(result)
        command = [sys.executable, "-I", "-B", str(BASE / "run_handle_actual.py"),
                   "--freeze", str(invalid), "--freeze-sha256", frozen_sha, "--out", str(target)]
        first = {}; result["cli_children"].append(first)
        process.child_once(command, directory, "BAD_FREEZE", process.CLI_LIMITS, cleanup, first)
        check(first["child_terminal_received"] and first["child_exit_code"] == 1 and
              not first["wall_timed_out"], "normal invalid-freeze CLI terminal")
        public_raw = common.read_bytes(target / "HANDLE_PUBLIC_RESULTS.json",
                                       common.FILE_CAP, result, "synthetic_CLI_public")
        public = common.strict_json(public_raw)
        check(public["status"] == "failed" and public["experiment_attempts"] == 0 and
              not public["api_calls"] and not public["private_binding_reads_started"],
              "real CLI rejects before actual/private/API")
        before = common.identity(public_raw)
        second = {}; result["cli_children"].append(second)
        process.child_once(command, directory, "NO_CLOBBER", process.CLI_LIMITS, cleanup, second)
        check(second["child_terminal_received"] and second["child_exit_code"] == 1 and
              not second["wall_timed_out"], "normal existing-output CLI terminal")
        after = common.identity(common.read_bytes(target / "HANDLE_PUBLIC_RESULTS.json",
                                  common.FILE_CAP, result, "synthetic_CLI_after"))
        check(before == after, "existing output preserved")
        stdout = common.strict_json(common.read_bytes(directory / "NO_CLOBBER.stdout",
                                    common.FILE_CAP, result, "synthetic_no_clobber_stdout"))
        check(stdout["error_type"] == "FileExistsError" and stdout["experiment_attempts"] == 0,
              "exclusive-output failure is explicit")

    cases = (("pinned_profile_and_capacity", profile_gates),
             ("public_Context_seal_qualification", metadata_gates),
             ("fixed_private_document_plan", private_plan_gates),
             ("metadata_before_private_bytes", metadata_before_private),
             ("mock_fixed_12_13_10_sequence", mock_fixed_sequence),
             ("late_callback_partial_counts", late_partial_failure),
             ("multiple_final_identity_errors", final_multi_error),
             ("real_isolated_CLI_rejection_and_no_clobber", isolated_cli_gates))
    for name, function in cases:
        row = {"name": name, "attempted": True, "completed": False, "passed": False}
        result["cases"].append(row); result["attempted"] += 1
        started, cpu = time.monotonic(), time.process_time()
        try:
            function(); row.update(completed=True, passed=True); result["passed"] += 1
        except BaseException as error:
            row.update(error_type=type(error).__name__, error=str(error))
        finally:
            row.update(wall_seconds=time.monotonic() - started, cpu_seconds=time.process_time() - cpu)
    result["all_nested_children_terminal"] = (len(result["cli_children"]) == 2 and
        all(x.get("child_terminal_received") for x in result["cli_children"]))
    result["real_wrapper_modules_imported"] = [name for name in
        ("verified_handles", "legacy_bindings", "affine_exact", "ledger_model")
        if name in sys.modules]
    result["mock_API_counts"] = {field: sum(
        count[field] for run in result["mock_runs"] for count in run["result"]["api_counts"].values())
        for field in ("attempted", "completed")}
    result["mock_API_count_scope"] = "explicit Python test doubles; never real Arena/legacy APIs"
    check(not result["real_wrapper_modules_imported"], "synthetic qualifier imported real wrapper")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--source-review-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    work = args.out / "synthetic"; work.mkdir(mode=0o700, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    result = run_all(work, args.source_review_sha256)
    result["cost"] = {"wall_seconds": time.monotonic() - started,
                      "self_cpu_seconds": time.process_time() - cpu,
                      "self_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    result["resource_limits"] = {"cpu_affinity": sorted(os.sched_getaffinity(0)),
        "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
        "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "file_bytes": list(resource.getrlimit(resource.RLIMIT_FSIZE))}
    raw = json.dumps(result, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    common.write_artifact(args.out, "ADAPTER_CONTROLS.json", raw, {})
    print(json.dumps({"attempted": result["attempted"], "passed": result["passed"],
                      "all_nested_children_terminal": result["all_nested_children_terminal"]}))
    return 0 if result["attempted"] == result["passed"] == 8 and result["all_nested_children_terminal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

