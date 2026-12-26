"""Saved Rust receipts -> unchanged adapter -> actual HIA; no projection/oracle calls."""
from hashlib import sha256
import json
import re
from byte_inputs import require

ELF_PIN = {"bytes": 13728, "sha256": "2da032e886cf3b5a34dc0629cfd7bcbc2805a4278084bddab633fae59e038c7d"}
SAVED_PIN = {"bytes": 102607, "sha256": "c96f115863c12c724ba0d1e51ecb657835c3e48a6841a4e89b941220763cc32b"}
HEX64 = re.compile(r"[0-9a-f]{16}")
COUNTS = {"completed": 19, "expected_rejected": 5, "returned": 24, "started": 24,
          "wire_only_cases": 2, "wire_only_native_calls": 0}
FIELDS = ("limb_visits", "limb_limit", "additions", "negations", "comparisons",
          "shifts", "small_divisions", "hamilton_increments", "decode_returns")


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate_JSON_key")
            result[key] = value
        return result
    def constant(value):
        raise ValueError("nonfinite_JSON:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def gate(report, ok, name):
    report["checks_attempted"] += 1
    require(ok, name)
    report["checks_passed"] += 1


def render(rows):
    def seq(a):
        return "[" + ", ".join(a) + "]"
    def option(x, function):
        return "None" if x is None else "Some(" + function(x) + ")"
    def word(x):
        require(type(x) is str and HEX64.fullmatch(x), "saved_exact_u64_word")
        return "0x" + x + "u64"
    def limbs(a):
        require(type(a) is list and len(a) == 18, "saved_eighteen_limbs")
        return seq([word(x) for x in a])
    def order(a):
        require(type(a) is list and len(a) == 4 and sorted(a) == [0, 1, 2, 3],
                "saved_order")
        return seq([str(x) + "u8" for x in a])
    def dec(x):
        require(type(x) is str and re.fullmatch(r"0|[1-9][0-9]*", x)
                and int(x) <= (1 << 64)-1, "saved_u64_decimal")
        return x + "u64"
    def receipt(r):
        w, p = r["work"], r["prefix"]
        require(set(w) == set(FIELDS) and
                all(type(w[k]) is int and 0 <= w[k] <= 8192 for k in FIELDS),
                "saved_Rust_work")
        out = option(r["output"], lambda x: "Output { counts: " +
            seq([dec(v) for v in x["counts"]]) + ", rho: " + str(x["rho"]) +
            "u8, active_mask: " + str(x["active_mask"]) + "u8 }")
        return f"""Receipt {{
            input_words: {seq([word(x) for x in r["input_words"]])}, complete: {str(r["complete"]).lower()},
            first_error: {option(r["first_error"], lambda x: "Reject::" + x)}, phase: Phase::{r["phase"]},
            work: Work {{ {", ".join(k + ": " + str(w[k]) + "u32" for k in FIELDS)} }},
            prefix: Prefix {{
                decoded: {seq([option(x, limbs) for x in p["decoded"]])},
                order: {option(p["order"], order)},
                active_tests: {seq([option(x, lambda v: str(v).lower()) for x in p["active_tests"]])},
                rho: {p["rho"]}u8,
                numerators: {seq([option(x, limbs) for x in p["numerators"]])},
                floors: {seq([option(x, dec) for x in p["floors"]])},
                remainders: {seq([option(x, limbs) for x in p["remainders"]])},
                remainder_order: {option(p["remainder_order"], order)}
            }},
            output: {out}
        }}"""
    text = (
        "// Fixed projection receipts from accepted Rust24 stdout, no projection execution.\n"
        "// Source 89283f3f00a65eecc5d9627f77445ea53d43155d; 102607 B; "
        "c96f115863c12c724ba0d1e51ecb657835c3e48a6841a4e89b941220763cc32b.\n"
        "// Every integer/word/prefix field is retained. C24/C25 never had typed Rust receipts.\n"
        "const CASES: [Case; 24] = [\n")
    text += "\n".join('    Case { id: "' + row["id"] + '", source_case: ' +
        str(row["source_case"]) + "u8, projection: " + receipt(row["receipt"]) + " },"
        for row in rows)
    return (text + "\n];\n").encode()


def prepare(raw, result, manifest, owner, status, review, cases_source, report):
    report.update(schema="hepta.q52-connect.saved-admission.v1", complete=False,
        checks_attempted=0, checks_passed=0, first_error=None,
        saved_receipts=[], old_projection_replays=0, old_wire_replays=0)
    try:
        gate(report, pin(raw) == SAVED_PIN and raw.endswith(b"\n"), "whole_original_stdout")
        lines = [decode(line) for line in raw.splitlines()]
        gate(report, len(lines) == 50 and lines[0] ==
            {"schema": "hepta.q52-native.start.v1", "typed_cases": 24,
             "wire_only_cases": 2, "endianness": "little", "core_float_operations": 0,
             "core_source": "7731c5f071d09e0790e736f38504d6e1ee09573b"},
            "original_saved_start")
        gate(report, result["passed"] is True and result["first_error"] is None
             and result["cleanup_errors"] == [] and result["actual_native_calls"] == COUNTS
             and result["comparison"]["complete"] is True
             and result["comparison"]["parsed_lines"] == lines, "original_whole_result_join")
        gate(report, review["schema"] == "hepta.root.exact-f64-q52-native-actual-review.v1"
             and review["passed"] is review["root_review_complete"] is True
             and review["actual_calls"] == COUNTS and review["first_error"] is None
             and review["cleanup_errors"] == [], "original_Root_accepted_scope")
        gate(report, status["job_id"] == review["H"]["id"] == "1a2b401d5a0-d253-33bfc"
             and status["exit_code"] == 0 and all(status[k] is True for k in
             ("output_complete", "output_durable", "terminal_publication_confirmed"))
             and status["cancelled"] is status["timed_out"] is False,
             "original_H_closed_zero")
        gate(report, len(result["commands"]) == 2 and result["commands"][1]["name"] == "native24"
             and result["commands"][1]["receipt"] == owner
             and owner["observed_bytes"]["stdout"] == len(raw)
             and owner["observed_sha256"]["stdout"] == SAVED_PIN["sha256"]
             and owner["returncode"] == 0 and owner["first_error"] is None
             and owner["cleanup_error"] is None and owner["passed"] is True
             and all(owner[k] is True for k in
                 ("started", "wait_returned", "waitpid_ECHILD", "process_group_absent"))
             and owner["eof"] == {"stdout": True, "stderr": True}, "original_Owner_full_join")
        gate(report, manifest["result_passed_before_manifest"] is True
             and manifest["members"]["commands/native24.stdout.bin"]["pin"] == SAVED_PIN,
             "original_manifest_stdout_join")
        rows = []
        expected_ids = [f"C{i:02d}" for i in range(1, 24)] + ["C26"]
        for index in range(24):
            attempt, returned = lines[1+2*index:3+2*index]
            r = returned["receipt"]
            gate(report, attempt["schema"] == "hepta.q52-native.attempt.v1"
                 and returned["schema"] == "hepta.q52-native.return.v1"
                 and attempt["id"] == returned["id"]
                 and returned["id"].split("_", 1)[0] == expected_ids[index]
                 and attempt["source_case"] == returned["source_case"]
                 and r == result["comparison"]["cases"][index]["native"]
                 and r["input_words"] == attempt["input_words"], "one_exact_saved_receipt")
            gate(report, r["complete"] is (index < 19) and
                 (r["first_error"] is None) is (index < 19), "nineteen_complete_five_failed")
            rows.append(returned)
            report["saved_receipts"].append({"id": returned["id"],
                "source_case": returned["source_case"], "complete": r["complete"],
                "first_error": r["first_error"], "phase": r["phase"],
                "original_work": r["work"], "original_output": r["output"]})
        gate(report, lines[-1] == {"schema": "hepta.q52-native.terminal.v1",
            "complete": True, "first_error": None, "started": 24, "returned": 24,
            "completed": 19, "expected_rejected": 5, "adapter_only_native_calls": 0,
            "qualification_verified_by_outer": False}, "original_saved_terminal")
        gate(report, cases_source == render(rows), "full_typed_receipt_source_exact")
        report["complete"] = True
        return rows
    except BaseException as exc:
        report["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise


def expected_admission(r):
    complete = r["complete"]
    return {"started": True, "finished": True, "original_input_words": r["input_words"],
        "counts_q00_q10_q01_q11": r["output"]["counts"] if complete else None,
        "range_comparisons": 4 if complete else 0, "checked_adds": 3 if complete else 0,
        "total_equalities": 1 if complete else 0, "reference_accepts": True if complete else None,
        "callback_attempted": complete, "callback_returned": complete,
        "native_status": "1" if complete else None, "accepted": complete,
        "first_error": None if complete else "ProjectionNotComplete"}


def compare(raw, rows, report, ELF_path, retained_executable):
    report.update(schema="hepta.q52-connect.comparison.v1", complete=False, first_error=None,
        checks_attempted=0, checks_passed=0, cases=[], native_ledger=None,
        adapter_started=0, adapter_returned=0, FFI_started=0, FFI_returned=0)
    try:
        gate(report, len(raw) <= 1 << 20 and raw.endswith(b"\n"), "bounded_whole_connection_stdout")
        encoded = raw.splitlines()
        gate(report, len(encoded) == 89 and all(0 < len(line) <= 256 << 10 for line in encoded),
             "fixed_89_lines")
        all_rows = [decode(line) for line in encoded]
        gate(report, all_rows[0] == {"schema": "hepta.q52-connect.start.v1",
            "saved_projection_receipts": 24, "projection_reruns": 0,
            "old_wire_only_cases_replayed": 0, "adapter_limit": 24, "FFI_limit": 19,
            "endianness": "little", "core_float_operations": 0}, "connection_start_exact")
        cursor, ffi = 1, 0
        for old in rows:
            ident, r = old["id"], old["receipt"]
            attempt = all_rows[cursor]
            cursor += 1
            gate(report, attempt == {"schema": "hepta.q52-connect.adapter-intent.v1",
                 "id": ident, "source_case": old["source_case"], "projection_before": r},
                 "all_original_receipt_fields_before")
            report["adapter_started"] += 1
            if r["complete"]:
                ffi += 1
                gate(report, all_rows[cursor] == {"schema": "hepta.q52-connect.ffi-intent.v1",
                     "id": ident, "call": ffi, "arguments": r["output"]["counts"]},
                     "real_FFI_intent_exact_counts")
                report["FFI_started"] += 1
                gate(report, all_rows[cursor+1] == {"schema": "hepta.q52-connect.ffi-return.v1",
                     "id": ident, "call": ffi, "status": "1"}, "real_FFI_return_one")
                report["FFI_returned"] += 1
                cursor += 2
                counts = [int(x) for x in r["output"]["counts"]]
                output = {"counts": r["output"]["counts"],
                    "left_error_mass": str(counts[1] + counts[3]),
                    "right_error_mass": str(counts[2] + counts[3]),
                    "both_error_mass": str(counts[3])}
            else:
                output = None
            returned = all_rows[cursor]
            cursor += 1
            gate(report, returned == {"schema": "hepta.q52-connect.adapter-return.v1",
                "id": ident, "source_case": old["source_case"], "outcome": "returned",
                "projection_after": r, "projection_unchanged": True,
                "admission": expected_admission(r), "result": output,
                "error": None if r["complete"] else "ProjectionNotComplete"},
                "complete_adapter_and_original_prefix_after")
            report["adapter_returned"] += 1
            report["cases"].append({"id": ident, "verified": True,
                "original_complete": r["complete"], "original_first_error": r["first_error"],
                "original_phase": r["phase"], "admission": returned["admission"],
                "joint_counts": output})
        ledger = all_rows[cursor]
        report["native_ledger"] = ledger
        w = ledger["work"]
        gate(report, ledger["schema"] == "hepta.q52-connect.native-ledger.v1"
             and ledger["ELF"] == ELF_path and ledger["ELF_bytes"] == ELF_PIN["bytes"]
             and ledger["ELF_sha256"] == ELF_PIN["sha256"]
             and ledger["ABI"] == "SysV AMD64 (u64,u64,u64,u64)->u64"
             and ledger["first_error"] is None and ledger["cleanup_errors"] == []
             and ledger["no_dlclose"] is True and ledger["physical_price"] is None,
             "bound_native_ledger")
        gate(report, set(w) == {"open_attempts", "open_returned", "checkpoints", "read_calls",
             "requested_bytes", "returned_bytes", "compared_bytes", "loads_started", "loads_returned",
             "symbol_lookups", "intents", "ffi_started", "ffi_returned", "close_return",
             "maps_started", "maps_returned", "maps_read_calls", "maps_requested_bytes", "maps_returned_bytes"}
             and all(type(x) is int and x >= 0 for x in w.values()), "typed_native_work")
        gate(report, all(w[k] == 1 for k in ("open_attempts", "open_returned",
                "loads_started", "loads_returned", "symbol_lookups"))
             and all(w[k] == 19 for k in ("intents", "ffi_started", "ffi_returned"))
             and w["checkpoints"] == 3 and w["close_return"] == 0
             and w["returned_bytes"] == w["compared_bytes"] == 41184
             and 6 <= w["read_calls"] <= 32 and w["requested_bytes"] <= 41187
             and w["maps_started"] == w["maps_returned"] == 3
             and 3 <= w["maps_read_calls"] <= 96
             and w["maps_requested_bytes"] <= 393216
             and 0 < w["maps_returned_bytes"] <= 196608, "all_native_work_bounds")
        before, loaded, after = (ledger[k] for k in ("maps_before", "maps_loaded", "maps_after"))
        allowed = {ELF_path, retained_executable, "/usr/lib/x86_64-linux-gnu/libc.so.6",
            "/usr/lib/x86_64-linux-gnu/libm.so.6", "/usr/lib/x86_64-linux-gnu/libgcc_s.so.1",
            "/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2"}
        gate(report, all(type(x) is list and len(x) <= 256 for x in (before, loaded, after))
             and before and loaded == after
             and [x for x in loaded if x["path"] != ELF_path] == before
             and all(x["path"] in allowed for group in (before, loaded, after) for x in group),
             "whole_file_mapping_first_loaded_last")
        symbol = int(ledger["symbol_address"], 16)
        gate(report, any(x["path"] == ELF_path and x["perms"][2] == "x"
             and int(x["start"], 16) <= symbol < int(x["end"], 16) for x in loaded),
             "resolved_symbol_in_bound_ELF")
        gate(report, cursor+2 == len(all_rows) and all_rows[-1] ==
            {"schema": "hepta.q52-connect.terminal.v1", "complete": True, "first_error": None,
             "adapter_started": 24, "adapter_returned": 24, "accepted": 19, "expected_rejected": 5,
             "FFI_started": 19, "FFI_returned": 19, "projection_reruns": 0,
             "mock_callbacks": 0, "qualification_verified_by_outer": False},
             "new_harness_complete_no_old_replay")
        report["complete"] = True
    except BaseException as exc:
        report["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise


def hia_admission(build, verify, evaluation, measurements, binding, raw_files, report):
    """Consume the five exact published originals; never invoke an HIA service."""
    report.update(schema="hepta.q52-connect.HIA-input-review.v1", complete=False,
        first_error=None, checks_attempted=0, checks_passed=0,
        original_native_calls=32, original_VM_calls=32,
        new_native_calls=0, new_VM_calls=0,
        full_all_proof_artifacts_retention_claimed=False)
    try:
        gate(report, binding["schema"] == "hepta.ndu.q52-hia-native-output.v1"
             and binding["actual_new_HIA_chain"] is binding["whole_native_bytes_verified"] is True
             and binding["native_bytes"] == ELF_PIN["bytes"]
             and binding["native_sha256"] == ELF_PIN["sha256"]
             and binding["adapter_executed"] is False, "original_new_HIA_output_binding")
        artifact = binding["native"]
        gate(report, artifact["sha256"] == ELF_PIN["sha256"]
             and build["native_artifact"] == verify["subject"]["native_artifact"] ==
                 evaluation["candidate_artifact"] == evaluation["baseline_artifact"] == artifact,
             "one_exact_HIA_native_artifact")
        for name, descriptor in (
                ("HIA_BUILD_RECEIPT.json", binding["build_receipt"]),
                ("HIA_NATIVE_VERIFICATION.json", binding["native_verification"]),
                ("HIA_EVALUATION.json", binding["evaluation"]),
                ("HIA_MEASUREMENTS.json", evaluation["measurements"])):
            raw = raw_files[name]
            gate(report, raw.endswith(b"\n") and sha256(raw[:-1]).hexdigest() ==
                 descriptor["sha256"], "published_one_LF_vs_original_artifact:" + name)
        target = "7713a9bb956eb35d0b6f0863918f63687b331f475fa4e2e0917d83f52e609538"
        backend = "8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee"
        native = build["native_build"]
        gate(report, build["schema"] == "hepta.hia.agent.build.v1"
             and build["target_profile"]["sha256"] == target
             and build["backend_profile"]["sha256"] == backend
             and build["core_sha256"] == "3492e651f95f6f6d16003ae617db24571aa342a45707026fefcaef0f9302ba8f"
             and build["signatures"] == {"q52_four_mass_admit_v1":
                 {"params": ["u64"]*4, "returns": ["u64"]}}
             and native["ok"] is True and native["artifact_bytes"] == ELF_PIN["bytes"]
             and native["artifact_sha256"] == ELF_PIN["sha256"]
             and native["target"] == "x86_64-unknown-linux-gnu"
             and native["foreign_buffer_exports"] == []
             and native["machine_text_bytes"] == 858
             and native["function_frames"] == {"q52_four_mass_admit_v1": 288},
             "actual_build_ABI_and_target")
        inv = native["binary_inventory"]
        gate(report, inv["format"] == "ELF64" and inv["kind"] == "ET_DYN" and inv["machine"] == 62
             and inv["dynamic_exports"] == ["q52_four_mass_admit_v1"]
             and inv["unresolved_imports"] == ["abort"]
             and inv["source_exports_rechecked"] is True, "actual_native_inventory")
        gate(report, verify["schema"] == "hepta.hia.agent.verification.v1"
             and len(verify["checks"]) == 2 and
             [x["claim"] for x in verify["checks"]] == ["encoding_check", "lowering_refinement"],
             "two_distinct_proof_claims")
        for row in verify["checks"]:
            gate(report, row["status"] == "proved"
                 and row["execution_authority_granted"] is row["global_safety_proved"] is False
                 and row["subject"]["native_artifact"] == artifact
                 and row["subject"]["target_profile"]["sha256"] == target
                 and row["subject"]["backend_profile"]["sha256"] == backend
                 and row["subject"]["candidate_core_sha256"] == build["core_sha256"],
                 "proof_subject_and_limited_claim")
        refinement = verify["checks"][1]
        gate(report, refinement["checker"]["method"] == "independent_safe_core_machine_validation"
             and refinement["checker"]["name"] == "hepta.hia_safe_core.validate_safe_core_artifact"
             and refinement["domain"].startswith("hia.agent.safe-core.scalar-supplied-elf.x86_64.v1:")
             and {x["id"] for x in refinement["assumptions"]} >= {
                 "safe_core_assumption_0", "safe_core_assumption_2", "agent_scalar_projection"},
             "independent_SafeCore_with_caller_loader_assumptions")
        report["assumptions"] = refinement["assumptions"]
        report["unproved_obligations"] = refinement["unproved_obligations"]
        gate(report, evaluation["schema"] == "hepta.hia.agent.evaluation.v1"
             and evaluation["outcome"] == measurements["outcome"] == "unchanged"
             and evaluation["adopted"] is evaluation["net_optimization_benefit_proved"] is False
             and all(evaluation[k] is True for k in
                 ("planned_workload_complete", "report_complete", "termination_confirmed"))
             and measurements["planned_cases"] == len(measurements["observations"]) == 16,
             "original_finite_workload_no_optimization_claim")
        for arm in ("baseline", "candidate"):
            native_run = measurements["native_runs"][arm]["normal"]
            VM_run = measurements["reference_runs"][arm]
            for run in (native_run, VM_run):
                gate(report, run["started"] is run["termination_confirmed"] is True
                     and run["status"] == "returned" and run["returncode"] == 0
                     and run["report"]["complete"] is True
                     and run["report"]["planned_cases"] == run["report"]["completed_cases"] == 16,
                     "original_completed_workload:" + arm)
            values = [x["values"] for x in native_run["report"]["observations"]]
            gate(report, native_run["report"]["measured_calls"] == 16
                 and values == [x["values"] for x in VM_run["report"]["observations"]]
                 and values.count([1]) == values.count([0]) == 8
                 and all(x["mismatch"] is False and x["status"] == "returned"
                     for x in native_run["report"]["observations"]),
                 "original_16_native_VM_values:" + arm)
        report["complete"] = True
    except BaseException as exc:
        report["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
