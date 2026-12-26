"""Two fixed qualification stages over the original Owner7 and real worker-host crate."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import sys
import time
import byte_inputs as bio
import build_profile
import worker_checks as checks
from minilm_guards import (ROOT, SOURCE, TREE, CACHE, BUILD, INTEGRATION, TARGET, TOOLCHAIN,
    read_json, put_json, record_error, source_snapshot, tree_snapshot, cache_snapshot,
    command_environment, completed_H, retain_lib, artifact_after, output_inventory, decode)
from minilm_disk import WorkerDisk
from byte_inputs import require

PURE = (
 "minilm_text_sequence_v1::tests::minilm_q24_exact_ties_signed_zero_and_subnormal",
 "minilm_text_sequence_v1::tests::minilm_q24_nonfinite_range_and_noncanonical_words_reject",
 "minilm_text_sequence_v1::tests::minilm_packet_preserves_full384_shared_allocation_and_raw_identity",
 "minilm_text_sequence_v1::tests::minilm_packet_scope_epoch_request_and_runtime_cannot_be_rebound",
 "minilm_text_sequence_v1::tests::minilm_packet_last_word_mismatch_and_dimension_truncation_reject",
 "minilm_text_sequence_v1::tests::minilm_packet_token_masks_profile_and_unreturned_forward_reject",
 "minilm_text_sequence_v1::tests::minilm_packet_external_pin_and_extra_field_reject",
 "minilm_text_sequence_v1::tests::minilm_packet_raw_text_and_source_selection_are_independent_exact_inputs",
)
REAL = ("sequence_reader_provider_v1::tests::host_tests::integration::async_host::"
        "cell_bridge::generation::minilm_real::"
        "minilm_two_real_packets_use_original_cell_and_single_completion")


def runtime_snapshot(deadline, result):
    expected, _ = read_json(SOURCE/"OWNER_RUNTIME.json", deadline)
    require(len(expected["files"]) == 15, "original_owner7_critical_count")
    for path, pin in expected["files"].items():
        actual, _, metadata = bio.read_file(path, deadline, 32 << 20)
        result[path] = {"pin": actual, "metadata": metadata}
        require(actual == pin, "original_owner7_current_critical:" + path)


def names(raw):
    text = raw.decode("utf-8")
    values = [line[:-6] for line in text.splitlines() if line.endswith(": test")]
    require(0 < len(values) <= 8192 and len(set(values)) == len(values),
            "complete_unique_registered_test_names")
    return values


def one_test(raw, name):
    text = raw.decode("utf-8")
    summary = re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                         r"(\d+) measured; (\d+) filtered out;", text)
    require(len(summary) == 1 and summary[0][:4] == ("1", "0", "0", "0")
            and text.count("test "+name+" ... ") == 1, "one_actual_exact_test_not_empty_filter")
    return {"name": name, "tests_run": 1, "passed": 1, "ignored": 0}


def build_stage(record, output, env, deadline, meter):
    argv = [str(TOOLCHAIN/"bin/cargo"), "test", "-p", "codex-hepta-infer-worker-host",
        "--lib", "--locked", "--offline", "--no-run", "--profile", "ci-test",
        "--target", "x86_64-unknown-linux-gnu", "-j1", "--message-format=json"]
    streams, _ = checks.command(argv, TREE/"codex-rs", env, output/"commands",
        "cargo_worker_host_lib", deadline, 1500, 16 << 20, meter)
    record["artifact"] = {}
    retain_lib(streams["stdout"], deadline, record["artifact"])
    exe = record["artifact"]["retained"]["path"]
    streams, _ = checks.command([exe, "--list", "--format", "terse"], TREE/"codex-rs",
        env, output/"commands", "list_all", deadline, 10, 1 << 20, meter)
    all_names = names(streams["stdout"])
    streams, _ = checks.command([exe, "--list", "--ignored", "--format", "terse"],
        TREE/"codex-rs", env, output/"commands", "list_ignored", deadline, 10, 1 << 20, meter)
    ignored = names(streams["stdout"])
    require(set(PURE) <= set(all_names) and not (set(PURE) & set(ignored))
            and REAL in all_names and REAL in ignored, "eight_normal_plus_one_ignored_registered")
    record["listing"] = {"all": all_names, "ignored": ignored}
    for index, name in enumerate(PURE):
        streams, _ = checks.command([exe, name, "--exact", "--nocapture", "--test-threads=1"],
            TREE/"codex-rs", env, output/"commands", "pure_%02d"%(index+1),
            deadline, 20, 1 << 20, meter)
        record["tests"].append(one_test(streams["stdout"], name))
    require(len(record["tests"]) == 8 and len(checks.OBSERVED) == 11,
            "exact_build_stage_work")


def accepted_build(auth, deadline, record):
    selected = auth["accepted_build"]
    completed_H(selected["H"])
    saved, row = read_json(BUILD/"RESULT.json", deadline, selected["result"], 16 << 20)
    manifest, _ = read_json(BUILD/"MANIFEST.json", deadline, selected["manifest"], 1 << 20)
    require(saved["schema"] == "hepta.minilm.qualification-result.v1"
            and saved["stage"] == "build" and saved["passed"] is True
            and saved["first_error"] is None and not saved["cleanup_errors"]
            and saved["source_freeze"] == auth["source_freeze"]
            and manifest["RESULT.json"]["pin"] == row["pin"]
            and [r["name"] for r in saved["tests"]] == list(PURE)
            and len(saved["commands"]) == 11 and all(r["complete"] for r in saved["commands"]),
            "accepted_real_build_and_eight_cases")
    artifact = saved["artifact"]["retained"]
    require(artifact["path"] == str(BUILD/"execution_artifacts/worker_host_lib_test")
            and artifact == selected["artifact"], "Root_accepted_preserved_binary")
    actual, _, metadata = bio.read_file(artifact["path"], deadline, 512 << 20)
    require(actual == artifact["pin"] and metadata == artifact["metadata"],
            "actual_preserved_binary_before_integration")
    record["accepted_build"] = selected
    record["retained_artifact"] = artifact
    return artifact


def integration_stage(auth, freeze, freeze_pin, auth_sha, record, output, env, deadline, meter):
    artifact = accepted_build(auth, deadline, record)
    binding, binding_row = read_json(ROOT/"NUMERIC_BINDING.actual.json", deadline,
                                     auth["numeric_binding"], 4 << 20)
    require(binding["actual"] is True, "actual_numeric_binding")
    interpreter = binding["runtime"]["python"]["executable"]
    require(Path(interpreter).is_absolute(), "explicit_observed_numeric_interpreter")
    # The numerical child owns the unchanged ReaderBook's 2 GiB reservation;
    # Its local byte reader, constructor, proc input, bootstrap and original Rust
    # image/packet readers have separate finite upper reservations.
    extra_reads = (2 << 30)+(256 << 20)+(24 << 20)+(1 << 20)+1+(2 << 30)+393220+(16 << 20)
    require(bio.IO["read_bytes"]+extra_reads <= bio.READ_CAP, "nested_read_budget_reserved")
    bio.READ_CAP -= extra_reads
    record["nested_read_upper_reservation"] = extra_reads
    require(bio.IO["write_bytes"]+(32 << 20) <= bio.WRITE_CAP,
            "nested_write_budget_reserved")
    bio.WRITE_CAP -= 32 << 20
    record["nested_write_upper_reservation"] = 32 << 20
    numeric_env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
        "TMPDIR": str(output/"tmp"), "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}
    argv = [interpreter, "-I", "-S", "-B", "-X", "pycache_prefix="+str(output/"numeric/pycache"),
            str(SOURCE/"minilm_start.py"), "numeric", freeze_pin["sha256"], auth_sha]
    streams, _ = checks.command(argv, SOURCE, numeric_env, output/"commands",
        "real_ort4", deadline, 180, 1 << 20, meter)
    actual, actual_row = read_json(output/"numeric/RESULT.json", deadline, cap=16 << 20)
    manifest, _ = read_json(output/"numeric/MANIFEST.json", deadline, cap=65536)
    require(actual["schema"] == "hepta.minilm.numeric-qualification.v1"
        and actual["passed"] is True and actual["first_error"] is None
        and not actual["cleanup_errors"] and actual["checks"]["passed"] is True
        and actual["checks"]["actual_forward_attempts"] == actual["checks"]["actual_forward_returns"] == 4
        and manifest["RESULT.json"] == actual_row["pin"]
        and actual["runtime"]["snapshots"]["before"]["complete"] is True
        and actual["runtime"]["snapshots"]["after"]["complete"] is True,
        "closed_once_real_ORT_and_actual_epoch")
    require(set(manifest) == {"RESULT.json", "REAL_CHECKS.json", "PACKET_0.json",
        "PACKET_1.json", "INVOCATION_0.json", "INVOCATION_1.json"}, "all_numeric_outputs")
    record["numeric_result"] = actual_row["pin"]
    record["numeric_manifest"] = manifest
    case_env = dict(env)
    record["selected_packets"] = {}
    for index in range(2):
        for kind, cap in (("PACKET", 131072), ("INVOCATION", 65536)):
            name = kind+"_"+str(index)+".json"
            path = output/"numeric"/name
            pin, _, metadata = bio.read_file(path, deadline, cap)
            require(pin == manifest[name] == actual["outputs"][name]["pin"],
                    "whole_original_packet_before_real_Cell")
            case_env["HEPTA_MINILM_"+kind+"_"+str(index)] = str(path)
            case_env["HEPTA_MINILM_"+kind+"_SHA256_"+str(index)] = pin["sha256"]
            record["selected_packets"][name] = {"pin": pin, "metadata": metadata}
    streams, _ = checks.command([artifact["path"], REAL, "--ignored", "--exact", "--nocapture",
        "--test-threads=1"], TREE/"codex-rs", case_env, output/"commands",
        "real_cell_exact", deadline, 120, 1 << 20, meter)
    record["tests"].append(one_test(streams["stdout"], REAL))
    cases = []
    for line in streams["stdout"].decode().splitlines():
        if "MINILM_REAL_CELL " in line:
            prefix, payload = line.split("MINILM_REAL_CELL ", 1)
            require(prefix in ("", "test "+REAL+" ... "), "only_original_test_record_prefix")
            cases.append(decode(payload))
    require(len(cases) == 2 and [r["index"] for r in cases] == [0, 1], "two_real_Cell_records")
    for index, case in enumerate(cases):
        require(case["schema"] == "hepta.minilm-text.real-cell-check.v1" and case["passed"] is True
            and case["first_error"] is None and case["cleanup_error"] is None
            and case["trained_head"] is False and case["semantic_decoder"] is False
            and case["reader_attempts"] == case["reader_returns"] == case["completion_attempts"] == 1
            and case["source"]["shape"] == [1, 384]
            and case["source"]["scope_request"] == "text-emit-"+str(index)
            and case["wrong_head_rejected"] is True and case["duplicate_rejected"] is True
            and case["reset_cell_rejected"] is True and case["pre_dispatch_rejections"] == 4
            and case["fixture_driver_loads"] == case["fixture_driver_calls"] ==
                case["fixture_driver_unloads"] == case["validator_calls"] == 1
            and case["source"]["packet_sha256"] == manifest["PACKET_"+str(index)+".json"]["sha256"],
            "actual_protocol_case_counters_and_source")
    record["real_Cell_cases"] = cases
    require(len(checks.OBSERVED) == 2, "one_numeric_and_one_real_Cell_Owner")


def main(mode, freeze, freeze_pin, auth_sha, bootstrap):
    started = time.monotonic()
    work_seconds, final_seconds = (1680, 1760) if mode == "build" else (540, 580)
    work, final = started+work_seconds, started+final_seconds
    output = BUILD if mode == "build" else INTEGRATION
    record = {"schema": "hepta.minilm.qualification-result.v1", "stage": mode, "passed": False,
        "first_error": None, "cleanup_errors": [], "tests": [], "commands": checks.OBSERVED,
        "source_freeze": freeze_pin, "bootstrap": bootstrap, "source_before": {}, "source_after": {},
        "tree_before": {}, "tree_after": {}, "cache_before": {}, "cache_after": {},
        "owner_runtime_before": {}, "owner_runtime_after": {},
        "compiler_before": None, "compiler_after": None, "artifact": None}
    auth = tree = cache = None
    auth_pin = None
    meter = None
    created = False
    try:
        require(mode in ("build", "integration") and sys.executable == "/usr/bin/python3.14"
            and not os.path.lexists(output), "fresh_fixed_qualification_stage")
        auth, auth_row = read_json(ROOT/("AUTH_"+mode+"_v1.json"), work)
        auth_pin = auth_row["pin"]
        require(auth_pin["sha256"] == auth_sha and auth["schema"] == "hepta.minilm.qualification-AUTH.v1"
            and auth["approved"] is True and auth["source_review_complete"] is True
            and auth["materialization_complete"] is True and auth["stage"] == mode
            and auth["source_freeze"] == freeze_pin and auth["source_root"] == str(SOURCE)
            and auth["output_root"] == str(output) and auth["workspace"] == str(TREE)
            and auth["cargo_home"] == str(CACHE) and auth["target"] == str(TARGET),
            "Root_approved_exact_stage")
        source_snapshot(freeze, freeze_pin, work, record["source_before"])
        output.mkdir(mode=0o700)
        created = True
        (output/"commands").mkdir(mode=0o700)
        (output/"tmp").mkdir(mode=0o700)
        runtime_snapshot(work, record["owner_runtime_before"])
        expected_profile, _ = read_json(ROOT/"COMPILER_PROFILE.actual.json", work,
                                        auth["compiler_profile"], 1 << 20)
        record["compiler_before"] = build_profile.snapshot(work)
        require(record["compiler_before"] == expected_profile, "current_complete_compiler_profile")
        tree, _ = read_json(SOURCE/"TREE.json", work)
        tree_snapshot(tree, work, record["tree_before"])
        if mode == "build":
            cache, _ = read_json(SOURCE/"CACHE_PLAN.json", work)
            cache_snapshot(cache, work, record["cache_before"], initial=True)
            require(not os.path.lexists(TARGET), "new_isolated_Cargo_target")
        meter = WorkerDisk(final)
        meter.check_free(work, "initial", force=True)
        meter.sample(ROOT, work, strict=True)
        env = command_environment(output)
        if mode == "build":
            build_stage(record, output, env, work, meter)
        else:
            integration_stage(auth, freeze, freeze_pin, auth_sha, record, output, env, work, meter)
    except BaseException as exc:
        record_error(record, exc)
    finally:
        for label, action in (
            ("artifact", lambda: artifact_after(record["artifact"], final)
                if record["artifact"] and record["artifact"].get("retained") else None),
            ("owner_runtime", lambda: runtime_snapshot(final, record["owner_runtime_after"])),
            ("compiler", lambda: record.update(compiler_after=build_profile.snapshot(final))
                if record["compiler_before"] is not None else None),
            ("tree", lambda: tree_snapshot(tree, final, record["tree_after"]) if tree else None),
            ("cache", lambda: cache_snapshot(cache, final, record["cache_after"]) if cache else None),
            ("source", lambda: source_snapshot(freeze, freeze_pin, final, record["source_after"])),
            ("disk", lambda: meter.sample(ROOT, final, strict=True) if meter else None)):
            try:
                action()
            except BaseException as exc:
                record_error(record, exc)
        try:
            require(record["source_before"] == record["source_after"]
                and record["owner_runtime_before"] == record["owner_runtime_after"]
                and record["compiler_before"] == record["compiler_after"]
                and record["tree_before"] == record["tree_after"], "all_fixed_boundary_identities")
            if cache is not None:
                pairs, _ = read_json(SOURCE/"CACHE_LINK_PAIRS.json", final)
                exception = {r["primary"] for r in pairs["pairs"]}
                require(set(record["cache_before"]) == set(record["cache_after"]), "whole_cache_boundary")
                for rel, before in record["cache_before"].items():
                    after = record["cache_after"][rel]
                    require(before["pin"] == after["pin"] and (rel in exception
                        or before["metadata"] == after["metadata"]), "original_ten_pair_cache_rule")
            if record.get("retained_artifact"):
                item = record["retained_artifact"]
                pin, _, metadata = bio.read_file(item["path"], final, 512 << 20)
                require(pin == item["pin"] and metadata == item["metadata"], "retained_binary_after")
            for name, row in record.get("selected_packets", {}).items():
                pin, _, metadata = bio.read_file(output/"numeric"/name, final, 131072)
                require(pin == row["pin"] and metadata == row["metadata"], "selected_packet_after")
            require(not any((output/"tmp").iterdir()), "original_test_TMPDIR_closed_empty")
            if auth_pin is not None:
                pin, _, _ = bio.read_file(ROOT/("AUTH_"+mode+"_v1.json"), final, 65536)
                require(pin == auth_pin, "AUTH_after")
        except BaseException as exc:
            record_error(record, exc)
        record["disk"] = None if meter is None else meter.report()
        record["command_read_reservations"] = checks.RESERVATIONS
        record["io_before_final_outputs"] = dict(bio.IO)
        record["cleanup_errors"].extend(bio.CLEANUP)
        record["elapsed_before_final_outputs"] = time.monotonic()-started
        record["passed"] = (record["first_error"] is None and not record["cleanup_errors"]
            and len(record["tests"]) == (8 if mode == "build" else 1))
        if created:
            try:
                members = output_inventory(output, final)
                saved = put_json(output/"RESULT.json", record, final, 16 << 20)
                members["RESULT.json"] = saved
                put_json(output/"MANIFEST.json", members, final, 1 << 20)
            except BaseException as exc:
                record_error(record, exc)
                record["passed"] = False
                try:
                    put_json(output/"FINALIZATION_FAILED.json", {"first_error": record["first_error"],
                        "cleanup_errors": record["cleanup_errors"], "passed": False},
                        final, 65536)
                except BaseException:
                    pass
        print(json.dumps({"stage": mode, "passed": record["passed"],
            "first_error": record["first_error"], "output": str(output)}, sort_keys=True), flush=True)
    return 0 if record["passed"] else 1
