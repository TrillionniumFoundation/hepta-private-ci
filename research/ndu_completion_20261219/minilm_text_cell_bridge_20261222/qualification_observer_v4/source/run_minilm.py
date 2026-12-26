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



OBSERVER_ROOT = Path("/home/qian-qi/.cache/ndu-minilm-runtime-observation-282018167c22-v4")
OBSERVER_OUTPUT = OBSERVER_ROOT / "run_v1"
OBSERVER_SOURCE = OBSERVER_ROOT / "source_v1"
OBSERVER_FREEZE = {"bytes": 2539, "sha256": "8eb6d07f1d1726bcfca75ceb92dd14295065ea1cdb68841baae6dca424fa80c0"}
OBSERVER_AUTH = {"bytes": 12526, "sha256": "b8c56f5b3b79856cb57d29c62a80c8fb4de23d61ec2c85305c435ca1945933fa"}
INSTALL_RESULT = {"bytes": 854505, "sha256": "4ba4e7988b323ec2be11fc69403e570dd4dddf29ef791554222f51d6b823d344"}
INSTALL_MANIFEST = {"bytes": 3277, "sha256": "f22c5b80e10ba498f9552d0a36e482b98e37c23bbba42579b488b06f4eff5034"}
INSTALL_REVIEW = {"bytes": 5373, "sha256": "32b8dde8ae54f69548a88b6847ba027642ea694d3ab671b28df733aecf65cf6f"}
OBSERVER_NAME = "observe_real_minilm_runtime"
OBSERVER_FILES = {
    "RESULT.json", "PARENT_LOADED_EPOCH.json",
    "numeric/RESULT.json", "numeric/OUTPUT_MANIFEST.json", "numeric/LOADED_EPOCH.json",
    "numeric/NUMERIC_BINDING.candidate.json",
} | {"commands/" + OBSERVER_NAME + suffix for suffix in
     (".argv.json", ".stdin.bin", ".stdout.bin", ".stderr.bin", ".receipt.json")}


def observer_snapshot(auth, deadline, observed):
    """Read one accepted zero-forward observation; never bless this process's imports."""
    selected = auth["accepted_observation"]
    require(type(selected) is dict and selected["accepted_by_Root"] is True
        and selected["schema"] == "hepta.minilm.accepted-zero-forward-observation.v4"
        and selected["root"] == str(OBSERVER_ROOT)
        and selected["source_publication"] == "5197d81f35d2e8c68a3683b350eac77702c4a541"
        and selected["source_freeze"] == OBSERVER_FREEZE
        and selected["authority"] == OBSERVER_AUTH, "accepted_fixed_observer_source")
    completed_H(selected["H"])
    require(type(selected["publication"]) is str and len(selected["publication"]) == 40
        and all(c in "0123456789abcdef" for c in selected["publication"])
        and selected["publication"] != "0" * 40, "actual_observer_publication")
    observed.update(complete=False, inputs={}, files={}, selected=selected)
    freeze, row = read_json(OBSERVER_SOURCE/"SOURCE_FREEZE.json", deadline, OBSERVER_FREEZE, 65536)
    observed["inputs"]["source_freeze"] = row
    authority, row = read_json(OBSERVER_ROOT/"transport_v1/AUTH.observe.json",
                              deadline, OBSERVER_AUTH, 65536)
    observed["inputs"]["authority"] = row
    require(authority["approved"] is True and authority["source_freeze"] == OBSERVER_FREEZE
        and authority["source"] == str(OBSERVER_SOURCE)
        and authority["output"] == str(OBSERVER_OUTPUT), "original_observer_authority")
    manifest, row = read_json(OBSERVER_OUTPUT/"OUTPUT_MANIFEST.json",
                             deadline, selected["manifest"], 65536)
    observed["inputs"]["manifest"] = row
    require(manifest["schema"] == "hepta.minilm.runtime-observation-output-manifest.v1"
        and manifest["complete_inventory"] is True and set(manifest["files"]) == OBSERVER_FILES,
        "eleven_complete_original_observer_outputs")
    total = 0
    for relative, pin in manifest["files"].items():
        require(type(pin) is dict and set(pin) == {"bytes", "sha256"}
            and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 32 << 20
            and type(pin["sha256"]) is str and len(pin["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in pin["sha256"]),
            "ordinary_bounded_observer_pin")
        total += pin["bytes"]
    require(total == manifest["total_bytes"] and total <= 64 << 20,
            "full_observer_evidence_read_budget")
    raw, values = {}, {}
    for relative, pin in sorted(manifest["files"].items()):
        actual, payload, metadata = bio.read_file(OBSERVER_OUTPUT/relative, deadline,
                                                  32 << 20, keep=True)
        observed["files"][relative] = {"pin": actual, "metadata": metadata}
        require(actual == pin, "full_original_observer_member:" + relative)
        raw[relative] = payload
        if relative.endswith(".json"):
            values[relative] = decode(payload)
    role_names = {
        "result": "RESULT.json", "candidate": "numeric/NUMERIC_BINDING.candidate.json",
        "numeric_result": "numeric/RESULT.json", "numeric_manifest": "numeric/OUTPUT_MANIFEST.json",
        "parent_epoch": "PARENT_LOADED_EPOCH.json", "numeric_epoch": "numeric/LOADED_EPOCH.json",
        "owner_receipt": "commands/" + OBSERVER_NAME + ".receipt.json",
    }
    for role, relative in role_names.items():
        require(selected[role] == manifest["files"][relative],
                "Root_selected_observation_role:" + role)
    result, child = values["RESULT.json"], values["numeric/RESULT.json"]
    require(result["schema"] == "hepta.minilm.current-runtime-observation-result.v4"
        and result["passed"] is True and result["observation_complete"] is True
        and result["numeric_epoch_admitted"] is False and result["first_error"] is None
        and not result["cleanup_errors"] and not result["python_cleanup"]
        and result["future_scientific_13_completed"] is False
        and result["forward_calls"] == result["network_requests"] == result["install_calls"] == 0
        and result["auth_pin"] == OBSERVER_AUTH and result["source_freeze"] == OBSERVER_FREEZE,
        "closed_observation_is_not_scientific_qualification")
    for stem in ("source", "Owner_runtime", "deployment", "installed", "model"):
        require(result[stem+"_before"] is not None
            and result[stem+"_before"] == result[stem+"_after"],
            "complete_observer_before_after:" + stem)
    require(result["deployment_before"]["result"]["pin"] == INSTALL_RESULT
        and result["deployment_before"]["manifest"]["pin"] == INSTALL_MANIFEST
        and result["deployment_before"]["root_review"]["pin"] == INSTALL_REVIEW,
        "same_actual_v4_install_and_original_review")
    source_pins = dict(freeze["files"], **{"SOURCE_FREEZE.json": OBSERVER_FREEZE})
    require(len(source_pins) == 17 and set(result["source_before"]) == set(source_pins)
        and all(result["source_before"][name]["pin"] == pin for name, pin in source_pins.items()),
        "all_seventeen_observer_sources")
    child_manifest = values["numeric/OUTPUT_MANIFEST.json"]
    require(child_manifest["schema"] == "hepta.minilm.runtime-observation-child-manifest.v1"
        and set(child_manifest["files"]) == {"RESULT.json", "LOADED_EPOCH.json",
                                           "NUMERIC_BINDING.candidate.json"}
        and all(pin == manifest["files"]["numeric/"+name]
                for name, pin in child_manifest["files"].items())
        and result["numeric"] == {"result_pin": selected["numeric_result"],
            "manifest_pin": selected["numeric_manifest"], "outputs": child_manifest["files"],
            "observation_complete": True}, "exact_nested_observer_manifest")
    require(child["schema"] == "hepta.minilm.zero-forward-runtime-observation.v1"
        and child["observation_complete"] is True and child["numeric_epoch_admitted"] is False
        and child["first_error"] is None and not child["cleanup_errors"] and not child["python_cleanup"]
        and child["constructor_attempts"] == child["constructor_returns"] == 1
        and child["tokenizer_load_attempt_bounds"] == child["session_load_attempt_bounds"] == [1, 1]
        and child["forward_attempts"] == child["forward_returns"] == child["tokenizer_encode_calls"] == 0,
        "one_observed_load_zero_forward")
    for stem in ("source", "deployment", "model"):
        require(child[stem+"_before"] == child[stem+"_after"] == result[stem+"_before"],
                "same_parent_child_observation_inputs:" + stem)
    require(child["cpu_before"]["capabilities"] == child["cpu_after"]["capabilities"],
            "stable_observed_CPU_capabilities")
    for role, relative in (("parent_epoch", "PARENT_LOADED_EPOCH.json"),
                           ("numeric_epoch", "numeric/LOADED_EPOCH.json")):
        epoch = values[relative]
        require(epoch["historical_epoch_reused"] is False and not epoch["cleanup_errors"]
            and all(not row["cleanup_errors"] for row in epoch["readers"])
            and set(epoch["snapshots"]) == {"before", "after"}, "closed_observed_epoch:" + role)
        before, after = epoch["snapshots"]["before"], epoch["snapshots"]["after"]
        require(before["complete"] is True and after["complete"] is True
            and before["error"] is None and after["error"] is None
            and before["files"] == after["files"] and before["modules"] == after["modules"]
            and before["maps"]["files"] == after["maps"]["files"]
            and before["maps"]["kernel_executable"] == after["maps"]["kernel_executable"],
            "same_whole_observed_loaded_epoch:" + role)
        for snap in (before, after):
            require(snap["maps_after"]["files"] == snap["maps"]["files"]
                and snap["maps_after"]["kernel_executable"] == snap["maps"]["kernel_executable"]
                and all(row["before"] == row["after"] for row in snap["files"].values()),
                "stable_each_observed_snapshot:" + role)
    require(result["parent_epoch"] == {"pin": selected["parent_epoch"], "complete": True}
        and child["epoch"] == {"pin": selected["numeric_epoch"], "complete": True,
                               "historical_epoch_reused": False}
        and child["candidate_binding"] == {"pin": selected["candidate"], "actual": False},
        "full_epoch_and_candidate_pins")
    candidate = values["numeric/NUMERIC_BINDING.candidate.json"]
    runtime = candidate["runtime"]
    deployment = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2")
    venv, site = deployment/"venv_v1", deployment/"venv_v1/lib/python3.14/site-packages"
    origins = child["module_origins"]
    files = {name: row["pin"] for name, row in
             values["numeric/LOADED_EPOCH.json"]["snapshots"]["before"]["files"].items()
             if OBSERVER_SOURCE not in Path(name).parents and Path(name) != OBSERVER_SOURCE}
    require(candidate["schema"] == "hepta.minilm.inputs-and-current-epoch.v1"
        and candidate["actual"] is False and candidate["observation_H"] is None
        and candidate["observation_record_pin"] is None
        and candidate["model_directory"] == str(deployment/"model_v2")
        and candidate["model_files"] == {name: row["pin"]
            for name, row in result["model_before"].items()}
        and len(candidate["model_files"]) == 7
        and candidate["cpu_capabilities"] == child["cpu_before"]["capabilities"],
        "unchanged_observed_English_input_projection")
    require(runtime["schema"] == "hepta.minilm.current-runtime-binding.v1"
        and runtime["actual"] is False and runtime["python"]["executable"] == str(venv/"bin/python")
        and runtime["python"]["prefix"] == runtime["python"]["exec_prefix"] == str(venv)
        and type(runtime["python"]["version"]) is str and runtime["python"]["version"]
        and runtime["site"] == str(site)
        and runtime["allowed_roots"] == [str(venv), "/usr/lib", "/usr/bin", str(SOURCE), str(TREE)]
        and runtime["files"] == files and 1 <= len(files) and len(files)+26 <= 2048
        and runtime["aliases"] == {}
        and runtime["versions"] == {"numpy": "2.3.5", "onnxruntime": "1.24.1", "tokenizers": "0.22.1"}
        and runtime["available_providers"] == child["available_providers"]
        and runtime["module_origins"] == origins and set(origins) == {"numpy", "onnxruntime", "tokenizers"}
        and all(site in Path(name).parents for name in origins.values())
        and runtime["critical"] == sorted(set([str(venv/"bin/python")]+list(origins.values())))
        and all(name in files for name in runtime["critical"]),
        "exact_current_observed_runtime_catalog_not_new_epoch_pass")
    encoder = child["encoder"]
    require(encoder["identity"] == {"source_sha256":
        "ab195e4569a99b0c8b0c6764e09f8abbe657acd0516159055b8e15fad0cdace9",
        "dimension": 384, "pooling": "masked-mean-l2", "native_batch": 1, "max_tokens": 128}
        and encoder["digest"] == "8c9ab4a8c2402315d9720099f7e72559da6af12ea1440b030029ef3cd9ab75d2"
        and encoder["native_batch"] == encoder["intra_op_num_threads"] == encoder["inter_op_num_threads"] == 1,
        "original_observed_constructor_profile")
    prefix = "commands/" + OBSERVER_NAME
    receipt = values[prefix+".receipt.json"]
    argv = [str(venv/"bin/python"), "-I", "-S", "-B", "-X",
            "pycache_prefix="+str(OBSERVER_OUTPUT/"numeric/pycache"),
            str(OBSERVER_SOURCE/"observe_start.py"), "--stage", "numeric",
            "--auth-sha256", OBSERVER_AUTH["sha256"]]
    require(result["commands"] == [{"name": OBSERVER_NAME, "attempted": True, "argv": argv,
        "receipt": receipt, "receipt_pin": selected["owner_receipt"]}]
        and values[prefix+".argv.json"] == {"argv": argv, "cwd": str(OBSERVER_SOURCE),
            "stdin_bytes": 0, "stdin_sha256": sha256(b"").hexdigest(),
            "environment_values_not_published": True}
        and raw[prefix+".stdin.bin"] == b"", "exact_original_observer_Owner_invocation")
    require(receipt["schema"] == "ndu.owner.cargo-build-command.v3" and receipt["argv"] == argv
        and receipt["started"] is True and receipt["passed"] is True and receipt["returncode"] == 0
        and receipt["wait_returned"] is True and receipt["waitpid_ECHILD"] is True
        and receipt["process_group_absent"] is True
        and receipt["eof"] == {"stdout": True, "stderr": True}
        and receipt["first_error"] is None and receipt["cleanup_error"] is None
        and receipt["stdout_is_materialized_blob_stream"] is False
        and receipt["linux_subreaper"]["restored"] is True
        and receipt["linux_subreaper"]["phases"]["natural"]["complete"] is True,
        "actual_original_observer_Owner_fully_closed")
    for stream, cap in (("stdout", 65536), ("stderr", 4 << 20)):
        pin = manifest["files"][prefix+"."+stream+".bin"]
        require(pin["bytes"] <= cap and receipt["observed_bytes"][stream] ==
            receipt["retained_log_bytes"][stream] == pin["bytes"]
            and receipt["observed_sha256"][stream] == pin["sha256"],
            "full_observer_Owner_stream:" + stream)
    summary = decode(raw[prefix+".stdout.bin"])
    require(summary["observation_complete"] is True and summary["numeric_epoch_admitted"] is False
        and summary["first_error"] is None and summary["late_output_error"] is None
        and not summary["cleanup_errors"] and not summary["python_cleanup"]
        and summary["constructor_attempts"] == summary["constructor_returns"] == 1
        and summary["forward_attempts"] == summary["forward_returns"] == 0,
        "actual_observer_child_terminal_summary")
    binding, row = read_json(ROOT/"NUMERIC_BINDING.actual.json", deadline,
                             auth["numeric_binding"], 4 << 20)
    observed["inputs"]["numeric_binding"] = row
    expected = decode(raw["numeric/NUMERIC_BINDING.candidate.json"])
    expected["actual"] = expected["runtime"]["actual"] = True
    expected["observation_H"] = selected["H"]
    expected["observation_record_pin"] = selected["result"]
    require(binding == expected, "only_four_Root_accepted_candidate_field_fills")
    observed["complete"] = True
    return binding


def integration_stage(auth, freeze, freeze_pin, auth_sha, record, output, env, deadline, meter):
    artifact = accepted_build(auth, deadline, record)
    binding = observer_snapshot(auth, deadline, record["observer_before"])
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
        "compiler_before": None, "compiler_after": None, "artifact": None,
        "observer_before": {}, "observer_after": {}}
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
            ("observer", lambda: observer_snapshot(auth, final, record["observer_after"])
                if mode == "integration" and record["observer_before"] else None),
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
            if mode == "integration":
                require(record["observer_before"].get("complete") is True
                    and record["observer_before"] == record["observer_after"],
                    "complete_observer_evidence_and_selected_binding_before_after")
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
