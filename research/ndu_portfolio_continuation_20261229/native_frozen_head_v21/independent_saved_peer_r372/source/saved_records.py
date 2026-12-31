"""Saved record identities, input extraction and normal-provider joins; no provider calls."""
import base64
import hashlib
import io
import json
from pathlib import PurePosixPath
import stat
import struct
import zipfile

from saved_math import lift, f32_lift


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def safe_zip(raw, expected, log, label):
    out = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        log.eq(label + "/member-set", sorted(i.filename for i in infos), sorted(expected))
        if len(infos) != len(expected) or len({i.filename for i in infos}) != len(infos):
            raise ValueError("archive duplicate/extra member")
        total = 0
        for item in infos:
            path = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            if (path.is_absolute() or str(path) != item.filename or ".." in path.parts
                    or "\\" in item.filename or item.is_dir() or stat.S_ISLNK(mode)
                    or item.file_size > 4 << 20):
                raise ValueError("unsafe bounded archive member")
            total += item.file_size
            if total > 16 << 20:
                raise ValueError("archive expanded cap")
            content = archive.read(item)
            log.eq(label + "/" + item.filename, pin(content), expected[item.filename])
            out[item.filename] = content
    return out


def source_and_transport(data, log):
    transfer = json.loads(data["actual/ORIGINAL_TRANSFER_BUNDLE.json"])
    outer = json.loads(data["actual/transport/HEAD_OUTER_RECEIPT.json"])
    collected = json.loads(data["actual/transport/CLI_collect.original.json"])
    log.eq("transport/cli-ok", collected["ok"], True)
    collected = collected["result"]
    log.eq("transport/original-file-count", len(transfer["files"]), 15)
    log.eq("transport/scientific-submissions", transfer["scientific_submissions"], 1)
    log.eq("transport/read-retries-preserved", transfer["read_only_transport_retries"], 6)
    log.eq("transport/original-read-errors", len(transfer["original_tool_records"]["r372_native_head_v3_transfer_first_errors"]), 6)
    for record in transfer["files"]:
        raw = base64.b64decode(record["data_base64"], validate=True)
        key = "actual/transport/" + record["name"]
        log.eq("transport/full-bytes/" + record["name"], raw, data[key])
        log.eq("transport/pin/" + record["name"], pin(raw), {k: record[k] for k in ("bytes", "sha256")})
        cursor = 0
        for index, chunk in enumerate(record["chunks"]):
            log.eq(f"transport/{record['name']}/chunk{index}/offset", chunk["offset"], cursor)
            end = chunk["next_offset"]
            log.eq(f"transport/{record['name']}/chunk{index}/range", cursor <= end <= len(raw), True)
            log.eq(f"transport/{record['name']}/chunk{index}/sha", hashlib.sha256(raw[cursor:end]).hexdigest(), chunk["chunk_sha256"])
            log.eq(f"transport/{record['name']}/chunk{index}/eof", chunk["eof"], end == len(raw))
            cursor = end
        log.eq("transport/chunks-complete/" + record["name"], cursor, len(raw))
    for name, original in transfer["normal_cli_original_stdout"].items():
        log.eq("transport/cli-original/" + name, original.encode(), data["actual/transport/CLI_" + name + ".original.json"])
    log.eq("outer/completion", [outer["passed"], outer["candidate_returncode"], outer["candidate_started"],
           outer["candidate_timed_out"], outer["errors"]], [True, 0, True, False, []])
    log.eq("outer/cleanup", [outer["cleanup_poll_completed"], outer["cleanup_poll_returncode"],
           outer["cleanup_wait_completed"], outer["group_quiescence_not_inferred_from_pid_poll"]], [True, 0, True, True])
    log.eq("outer/file-limit", outer["inherited_file_hard_limit_bytes"], 4 << 20)
    log.eq("outer/slots", len(outer["artifact_slots"]), 7)
    parts = []
    for slot in outer["artifact_slots"]:
        raw = data["actual/transport/" + slot["name"]]
        log.eq("outer/slot/" + slot["name"], pin(raw), {k: slot[k] for k in ("bytes", "sha256")})
        log.eq("outer/slot-cap/" + slot["name"], len(raw) <= 2 << 20, True)
        parts.append(raw)
    zip_bytes = b"".join(parts)
    log.eq("outer/whole-output-archive", pin(zip_bytes), outer["artifact_archive_pin"])
    science_raw = safe_zip(zip_bytes, outer["artifact_members"], log, "science-archive")
    log.eq("science/member-count", len(science_raw), 14)
    for name, raw in science_raw.items():
        log.eq("science/materialized/" + name, raw, data["actual/science/" + name])
    frozen = json.loads(data["actual/FROZEN_INPUT_ARCHIVE.json"])
    input_bytes = base64.b64decode(frozen["content"], validate=True)
    log.eq("input/archive-pin", pin(input_bytes), {k: frozen[k] for k in ("bytes", "sha256")})
    log.eq("input/outer-before", pin(input_bytes), outer["input_archive_pin"])
    log.eq("input/outer-after", pin(input_bytes), outer["archive_after"])
    log.eq("input/unchanged", outer["input_unchanged"], True)
    log.eq("input/source-before-after", outer["input_before"], outer["input_after"])
    inputs = safe_zip(input_bytes, outer["input_before"], log, "input-archive")
    log.eq("input/member-count", len(inputs), 21)
    for name, raw in inputs.items():
        if name.startswith(("source/", "fixtures/")):
            log.eq("input/local/" + name, raw, data[name])
    source_manifest = json.loads(inputs["source/SOURCE_PINS.json"])
    for name, expected in source_manifest["files"].items():
        log.eq("input/source-manifest/" + name, pin(inputs["source/" + name]), expected)
    result = json.loads(science_raw["RESULT.json"])
    log.eq("science/sources", result["source_before"], source_manifest["files"])
    log.eq("science/source-after", result["source_after"], result["source_before"])
    log.eq("science/source-unchanged", result["source_unchanged"], True)
    log.eq("science/no-primary", [result["failure"], result["integrity_failure"]], [None, None])
    for item in result["identity_checks"]:
        label, expected = item["label"], item["expected"]
        log.eq("science/identity-flag/" + label, item["identity_ok"], True)
        log.eq("science/identity-before/" + label, item["before"], {"state": "READ", **expected})
        log.eq("science/identity-after/" + label, item["after"], {"state": "READ", **expected})
        if label.startswith("source:"):
            actual = inputs["source/" + label[7:]]
        elif label.startswith("fixture:"):
            actual = inputs["fixtures/" + label[8:]]
        elif label == "binary":
            actual = inputs["head_capture"]
        elif label == "build_receipt":
            actual = inputs["BUILD_RECEIPT.json"]
        elif label == "source_manifest":
            actual = inputs["source/SOURCE_PINS.json"]
        elif label.startswith(("output:", "capture:")):
            actual = science_raw[label.split(":", 1)[1]]
        else:
            raise ValueError("unexpected identity label")
        log.eq("science/identity-original/" + label, pin(actual), expected)
    log.eq("science/artifact-index-set", sorted(result["artifacts"]), sorted(set(science_raw) - {"RESULT.json"}))
    for name, expected in result["artifacts"].items():
        log.eq("science/artifact-index/" + name, pin(science_raw[name]), expected)
    for job in result["jobs"]:
        log.eq("science/native-job/" + job["stage"], [job["returncode"], job["timeout"]], [0, False])
        for name, expected in job["logs"].items():
            log.eq("science/native-log/" + name, pin(science_raw[name]), expected)
    log.eq("science/job-count", len(result["jobs"]), 2)
    child_stdout = json.loads(data["actual/transport/HEAD_CHILD.stdout"])
    provider_stdout = json.loads(data["actual/transport/provider_stdout.log"])
    log.eq("stdout/science-pin", child_stdout["result_pin"], pin(science_raw["RESULT.json"]))
    log.eq("stdout/outer-pin", provider_stdout["receipt_pin"], pin(data["actual/transport/HEAD_OUTER_RECEIPT.json"]))
    log.eq("stdout/statuses", [child_stdout["status"], provider_stdout["status"], provider_stdout["candidate_returncode"]],
           ["CERTIFIED_POSITIVE_FIXED_HEAD", "COMPLETE_NATIVE_FIXED_HEAD", 0])
    for name in ("HEAD_CHILD.stderr", "provider_stderr.log"):
        log.eq("stderr/" + name, data["actual/transport/" + name], b"")
    for key in ("stdout_pin", "stderr_pin"):
        log.eq("outer/" + key, outer[key], pin(data["actual/transport/HEAD_CHILD." + key.split("_")[0]]))
    log.eq("provider/state", collected["state"], "COLLECTED")
    log.eq("provider/account", collected["account"], "tomas")
    log.eq("provider/outcome", [collected["outcome"]["compute_succeeded"], collected["outcome"]["provider_terminal_state"]], [True, "succeeded"])
    log.eq("provider/release", [collected["effects"]["release"]["status"], collected["receipts"]["release"]["phase"]], ["confirmed", "released"])
    for stage in ("run", "observation"):
        record = collected["receipts"][stage]
        log.eq("provider/" + stage, [record["cloud_execution_stopped"], record["local_only_cancel"],
               record["state"], record["submit_attempts"], record["error_code"]], [True, False, "succeeded", 1, None])
    release = collected["receipts"]["release"]
    binding = collected["private_input_execution"]
    for key in ("endpoint", "kernel_id"):
        log.eq("provider/release-identity/" + key, release[key], binding[key])
    log.eq("provider/release-key", release["key"], collected["provider_request_id"])
    for name, expected in collected["artifact_manifest"].items():
        local = {"stdout": "provider_stdout.log", "stderr": "provider_stderr.log"}.get(name, name)
        log.eq("provider/artifact/" + name, pin(data["actual/transport/" + local]),
               {"bytes": expected["size"], "sha256": expected["sha256"]})
    attestation = json.loads(data["actual/transport/hepta-input-attestation.json"])
    resources = json.loads(data["actual/transport/hepta-process-resources.json"])
    for key in ("endpoint", "kernel_id", "job_id", "session_id", "payload_sha256"):
        log.eq("provider/attestation-binding/" + key, attestation[key], binding[key])
        log.eq("provider/resource-binding/" + key, resources["identity"][key], binding[key])
    log.eq("provider/private-input-before-after", [attestation["all_file_bytes_verified_before_child"], attestation["all_file_bytes_unchanged_after_child"]], [True, True])
    log.eq("provider/private-input-file", attestation["files"], [{"name": frozen["filename"], **pin(input_bytes)}])
    log.eq("provider/source-code", resources["code_sha256"], pin(data["NORMAL_CPU600_WRAPPER_V3.py"])["sha256"])
    log.eq("provider/intent-source", collected["intent"]["source_sha256"], resources["code_sha256"])
    log.eq("provider/resources", resources["actual_rlimits"],
           {"AS": [17179869184, 17179869184], "CORE": [0, 0], "CPU": [550, 560], "FSIZE": [4194304, 4194304], "NOFILE": [64, 64]})
    log.eq("provider/resource-scope", [resources["cgroup_enforced"], resources["profile"]["aggregate_memory_or_CPU_quota_claimed"], len(resources["affinity"])], [False, False, 1])
    for key in ("request_id", "digest", "account", "intent"):
        for phase in ("plan", "inspect_before", "execute"):
            prior = json.loads(data["actual/transport/CLI_" + phase + ".original.json"])["result"]
            log.eq("provider/immutable/" + phase + "/" + key, prior[key], collected[key])
    return science_raw, inputs, {"state": collected["state"], "release_phase": release["phase"],
           "request_id": collected["request_id"], "adapter_job_id": collected["adapter_job_id"],
           "account": collected["account"], "saved_read_retries": transfer["read_only_transport_retries"],
           "scientific_submissions": transfer["scientific_submissions"], "python": resources["python"],
           "outer_elapsed_seconds": outer["elapsed_seconds"], "science_elapsed_seconds": result["elapsed_seconds"]}


def check_capture(science, raw, inputs, log):
    ids = ["dev_0000_a", "dev_1494_a", "dev_0000_b", "dev_1494_b", "teacher_input_0", "teacher_input_1"]
    ticks = [80, 80, 80, 80, 16, 16]
    packed = raw["INPUTS.bin"]
    log.eq("inputs/packed-prefix", packed[:8], b"HEADIN01")
    log.eq("inputs/tick-header", list(struct.unpack(">6I", packed[8:32])), ticks)
    log.eq("inputs/packed-size", len(packed), 14112)
    dev, teacher = inputs["fixtures/development_inputs.bin"], inputs["fixtures/holdout16.golden"]
    log.eq("inputs/dev-header", dev[:20], b"HCSNI01\0" + struct.pack(">III", 1495, 8, 10))
    log.eq("inputs/teacher-header", teacher[:16], b"HCSNQT01" + struct.pack(">II", 2, 16))
    offset, cases = 32, []
    for c, length in enumerate(ticks):
        rows = []
        for t in range(length):
            row = []
            for j in range(5):
                word = format(int.from_bytes(packed[offset:offset + 8], "little"), "016x")
                offset += 8
                if c < 4:
                    index = (0, 1494, 0, 1494)[c]
                    position = 20 + 4 * ((index * 8 + t // 10) * 5 + j)
                    expected = f32_lift(dev[position:position + 4])
                    log.eq(f"inputs/{c}/{t}/{j}", lift(word), expected)
                    if expected == 0:
                        log.eq(f"inputs/{c}/{t}/{j}/zero-sign", int(word, 16) >> 63,
                               int.from_bytes(dev[position:position + 4], "little") >> 31)
                else:
                    position = 16 + (c - 4) * (16 * 5 + 16 * 448 + 26) * 8 + 8 * (5 * t + j)
                    expected = format(int.from_bytes(teacher[position:position + 8], "little"), "016x")
                    log.eq(f"inputs/{c}/{t}/{j}", word, expected)
                row.append(word)
            rows.append(row)
        cases.append(rows)
    log.eq("inputs/full-consumption", offset, len(packed))
    log.eq("inputs/duplicates-02", cases[0], cases[2])
    log.eq("inputs/duplicates-13", cases[1], cases[3])
    log.eq("inputs/unique", len({tuple(w for row in c for w in row) for c in cases}), 4)
    log.eq("model/baseline-fixture", raw["BEFORE.hcsnq"], inputs["fixtures/trained_raw.hcsnq"])
    log.eq("model/header-body806", raw["BEFORE.hcsnq"][:806], raw["AFTER.hcsnq"][:806])
    for stage in ("BEFORE", "AFTER"):
        model = raw[stage + ".hcsnq"]
        capture = science[stage + "_CAPTURE.json"]
        log.eq("model/" + stage + "/bytes-magic", [len(model), model[:8]], [1526, b"HCSNQ001"])
        words = [format(int.from_bytes(model[198 + 8 * k:206 + 8 * k], "little"), "016x") for k in range(166)]
        for k, word in enumerate(words):
            lift(word)
        log.eq("capture/" + stage + "/parameters", capture["parameters_bits"], words)
        log.eq("capture/" + stage + "/counts", [capture["native_forward_calls"], capture["successful_forward_calls"],
               capture["native_ticks"], capture["failed_partial_ticks_unknown"]], [6, 6, 352, False])
        log.eq("capture/" + stage + "/source", capture["native_source_sha256"], pin(inputs["source/hcsn_qvi.rs"])["sha256"])
        log.eq("capture/" + stage + "/case-count", len(capture["cases"]), 6)
        for i, record in enumerate(capture["cases"]):
            log.eq(f"capture/{stage}/{i}/identity", [record["case_id"], record["ticks"], record["status"]], [ids[i], ticks[i], "OK"])
            log.eq(f"capture/{stage}/{i}/input-words", record["input_bits"], cases[i])
            for key, count in (("features_bits", 8), ("logits_bits", 10)):
                log.eq(f"capture/{stage}/{i}/{key}-count", len(record[key]), count)
                for word in record[key]:
                    lift(word)
    changed = sum(raw["BEFORE.hcsnq"][806 + 8 * k:814 + 8 * k] != raw["AFTER.hcsnq"][806 + 8 * k:814 + 8 * k] for k in range(90))
    log.eq("model/changed-head-words", changed, 90)
    return {"changed_head_words": changed, "frozen_body_header_bytes": 806, "unique_inputs": 4,
            "empirical_case_weights": ["1/6"] * 6, "independent_sample_claim": False}


def check_build(inputs, data, result, log):
    binary = inputs["head_capture"]
    build = json.loads(inputs["BUILD_RECEIPT.json"])
    log.eq("build/receipt-transport", inputs["BUILD_RECEIPT.json"], data["actual/transport/HEAD_BUILD_RECEIPT.json"])
    log.eq("build/binary-pin", pin(binary), build["binary_pin"])
    log.eq("build/science-binary", result["native_binary_pin"], pin(binary))
    log.eq("build/science-receipt", result["build_receipt_pin"], pin(inputs["BUILD_RECEIPT.json"]))
    log.eq("build/parent-receipt", build["parent_build_receipt_pin"], pin(data["BUILD_RECEIPT.original.json"]))
    parent = json.loads(data["BUILD_RECEIPT.original.json"])
    log.eq("build/parent-success", [parent["passed"], parent["compiler_returncode"], parent["errors"]], [True, 0, []])
    log.eq("build/strip-success", [build["passed"], build["strip_returncode"], build["errors"],
           build["compiler_calls_this_postprocess"], build["model_forward_calls"]], [True, 0, [], 0, 0])
    log.eq("build/source-after", build["source_after"], build["source_before"])
    log.eq("build/source-unchanged", build["source_unchanged"], True)
    for name, expected in build["source_before"].items():
        log.eq("build/input/" + name, pin(inputs[name]), expected)
    log.eq("build/ELF64-le", binary[:6], b"\x7fELF\x02\x01")
    entry, phoff = struct.unpack_from("<QQ", binary, 24)
    size, count = struct.unpack_from("<HH", binary, 54)
    log.eq("build/phent", size, 56)
    if not 1 <= count <= 64:
        raise ValueError("bounded ELF program header count")
    load_rows, interpreters, entry_executable = [], 0, False
    for i in range(count):
        kind, flags, pos, va, pa, filesz, memsz, alignment = struct.unpack_from("<IIQQQQQQ", binary, phoff + i * size)
        interpreters += int(kind == 3)
        if kind != 1:
            continue
        if pos + filesz > len(binary):
            raise ValueError("ELF load range")
        saved = build["load_segment_comparisons"][len(load_rows)]
        current = {"offset": pos, "file_bytes": filesz, "virtual_address": va, "memory_bytes": memsz, "flags": flags}
        log.eq(f"build/load{len(load_rows)}/fields", current, {k: saved[k] for k in current})
        masked = bytearray(binary[pos:pos + filesz])
        for field in saved["section_metadata_fields"]:
            start = field["offset"]
            replacement = bytes.fromhex(field["after"])
            log.eq(f"build/load{len(load_rows)}/section{start}", binary[start:start + len(replacement)], replacement)
            if (start, start + len(replacement)) not in ((40, 48), (58, 64)):
                raise ValueError("only declared ELF section metadata mask")
            masked[start - pos:start - pos + len(replacement)] = bytes(len(replacement))
        log.eq(f"build/load{len(load_rows)}/masked-pin", hashlib.sha256(masked).hexdigest(), saved["masked_loaded_bytes_sha256"])
        entry_executable |= bool(flags & 1) and va <= entry < va + memsz
        load_rows.append(current)
    log.eq("build/static-no-interpreter", interpreters, 0)
    log.eq("build/entry-in-executable-load", entry_executable, True)
    log.eq("build/load-count", len(load_rows), 4)
    return {"binary": pin(binary), "stripped_loads_checked": 4,
            "original_unstripped_binary_recovered_by_this_audit": False,
            "compiler_executions_by_this_audit": 0,
            "build_provenance_from_saved_parent_receipt": True}


def check_result(science, raw, inputs, log):
    result, certificate = science["RESULT.json"], science["CERTIFICATE.json"]
    expected_work = {"analytic_gradient_laws": 6, "integer_root_brackets": 24, "joint_law_evaluations": 24}
    for key in ("analytic_work",):
        log.eq("result/" + key, result[key], expected_work)
        log.eq("certificate/" + key, certificate[key], expected_work)
    log.eq("result/counts", [result["native_forward_calls_observed"], result["successful_native_ticks_observed"],
           result["native_backward_calls"], result["head_gradient_ascent_updates_written"], result["full_body_optimizer_steps"],
           result["head_gradient_RNE_conversions_if_complete"], result["head_update_binary_operations_if_complete"]],
           [12, 704, 0, 1, 0, 90, 180])
    log.eq("result/complete-update", result["head_update_write_seal"], pin(raw["AFTER.hcsnq"]))
    log.eq("result/update-observation", result["head_update_file_observation"], {"state": "READ", **pin(raw["AFTER.hcsnq"])})
    log.eq("result/unknown-flags", [result["failed_partial_native_work_unknown"], result["head_update_unsealed_file_present"],
           result["head_update_partial_presence_unknown"]], [False, False, False])
    log.eq("result/status", [result["status"], certificate["status"]], ["CERTIFIED_POSITIVE_FIXED_HEAD"] * 2)
    log.eq("result/unique-inputs", result["unique_input_sequences"], 4)
    log.eq("result/duplicates", result["declared_duplicate_pairs"], [[0, 2], [1, 3]])
    menu = json.loads(inputs["source/HEAD_MENU.json"])
    log.eq("menu/weights", menu["weights"], ["1/6"] * 6)
    log.eq("menu/step", [menu["step"], menu["step_binary64_bits"]], ["1/128", "3f80000000000000"])
    log.eq("menu/fixed-payoff", menu["fixed_payoff"], ["0", "-1/2", "-1/2", "-1"])
    log.eq("menu/no-label-or-holdout", [menu["repository_oracle_labels_used"], menu["semantic_holdout_claim"]], [0, False])
    messages = [
        "native model shape", "header or first 76 native parameters changed", "nonfinite binary64",
        "capture model differs from the one shared native head", "six complete native cases",
        "complete input identity or native success", "case order or ticks", "case order or ticks",
        "nonfinite binary64", "nonfinite binary64", "complete input identity or native success",
        "native source identity", "complete native work counts", "features drifted under a head-only update",
        "contradictory successful/partial native status", "contradictory successful/partial native status"]
    names = ["header_changed", "body_changed", "nonfinite_parameter", "mixed_native_head", "missing_case",
             "input_changed", "case_order", "tick_count", "nonfinite_feature", "nonfinite_logit", "failed_native",
             "native_source", "native_work", "feature_drift", "successful_calls", "partial_unknown"]
    negatives = [json.loads(row) for row in raw["NEGATIVES.jsonl"].splitlines()]
    log.eq("negative/saved-count", len(negatives), 16)
    for i, (row, name, message) in enumerate(zip(negatives, names, messages), 1):
        log.eq(f"negative/N{i:02d}", row, {"id": f"N{i:02d}_{name}", "pass": True, "rejection": message})
    log.eq("budget/science-individual", max(map(len, raw.values())) <= 4 << 20, True)
    log.eq("budget/science-total", sum(map(len, raw.values())) <= 12 << 20, True)
    log.eq("budget/result-reserve", len(raw["RESULT.json"]) <= result["final_result_file_limit_bytes"], True)
    log.eq("budget/result-reserve-sum", result["final_result_file_limit_bytes"] + result["emergency_stdout_reserved_bytes"],
           result["final_receipt_reserved_bytes"])
    return {"saved_native_forwards": 12, "saved_native_ticks": 704, "saved_native_backward": 0,
            "saved_negative_rows": 16, "negative_candidate_replays": 0, "body_optimizer_steps": 0,
            "science_output_bytes": sum(map(len, raw.values()))}
